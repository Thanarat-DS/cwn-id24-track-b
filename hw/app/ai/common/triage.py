"""Shared response parsing, status rules, and evaluation metrics."""
import hashlib
import json
import math
import re
from decimal import Decimal, ROUND_HALF_UP

from .prompt import CATEGORIES, INTENTS

MONEY_CATEGORIES = {"CANCEL", "REFUND", "PAYMENT"}
_SIM_PREFIX = re.compile(r"^\[\[([^:\]]+):(\d+):(\d+)\]\] ")


def parse_model_text(text):
    """Parse the first JSON object embedded in model output, else None."""
    if not isinstance(text, str):
        return None
    decoder = json.JSONDecoder()
    for match in re.finditer(r"\{", text):
        try:
            value, _ = decoder.raw_decode(text[match.start():])
        except (json.JSONDecodeError, ValueError):
            continue
        if isinstance(value, dict):
            return value
    return None


def _token_pair(item):
    if isinstance(item, dict):
        return str(item.get("token", "")), float(item.get("logprob", 0.0))
    if isinstance(item, (tuple, list)) and len(item) >= 2:
        return str(item[0]), float(item[1])
    raise TypeError("tokens must be dicts or (token, logprob) pairs")


def category_token_logprobs(tokens_with_logprobs, text):
    """Return token/logprob entries overlapping the category value span."""
    obj = parse_model_text(text)
    if obj is None or not isinstance(obj.get("category"), str):
        return []
    # Locate the first category JSON string and its value interior.
    m = re.search(r'"category"\s*:\s*"((?:\\.|[^"\\])*)"', text)
    if not m:
        return []
    start, end = m.span(1)
    selected, offset = [], 0
    for item in tokens_with_logprobs or []:
        token, lp = _token_pair(item)
        next_offset = offset + len(token)
        if offset < end and next_offset > start:
            selected.append({"token": token, "logprob": lp})
        offset = next_offset
    return selected


def conf_pct(logprobs):
    if not logprobs:  # exp(0) would report 100% confidence for "no data"
        return 0
    try:
        confidence = math.exp(sum(float(x["logprob"] if isinstance(x, dict) else x[1]) for x in logprobs))
        return max(0, min(100, math.floor(confidence * 100)))
    except (OverflowError, ValueError, TypeError, IndexError, KeyError):
        return 0


def text_len(text):
    if not isinstance(text, str):
        return 0
    text = _SIM_PREFIX.sub("", text, count=1)
    return len(text.strip())


def build_answer(text, logprobs):
    """Return (answer, raw) using the shared inference response contract."""
    obj = parse_model_text(text)
    if obj is None or not all(isinstance(obj.get(k), str) for k in ("category", "intent", "reply")):
        return None, {"text": text, "logprobs": [], "completion_tokens": 0}
    category = obj["category"].strip().upper()
    intent = obj["intent"].strip().lower()
    reply = obj["reply"]
    selected = category_token_logprobs(logprobs, text)
    return ({"category": category, "intent": intent, "conf_pct": conf_pct(selected),
             "reply_len": len(reply.strip())},
            {"text": text, "logprobs": selected, "completion_tokens": len(logprobs or [])})


def status(answer, L):
    if not isinstance(answer, dict) or L < 5 or answer.get("category") not in CATEGORIES:
        return "INVALID"
    cat, conf, length = answer["category"], answer.get("conf_pct", 0), answer.get("reply_len", 0)
    if cat in MONEY_CATEGORIES:
        result = "ALERT" if conf >= 75 else "WARN"
    else:
        result = "WARN" if conf < 60 else "OK"
    if length < 20 and result == "OK":
        result = "WARN"
    return result


def _round(value, places):
    return float(Decimal(str(value)).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP))


def macro_f1_category(expected, answers):
    if len(expected) != len(answers):
        raise ValueError("expected and answers must have equal length")
    present = sorted(set(str(x).strip().upper() for x in expected))
    scores = []
    for cat in present:
        tp = fp = fn = 0
        for truth, answer in zip(expected, answers):
            truth = str(truth).strip().upper()
            pred = answer.get("category") if isinstance(answer, dict) else None
            pred = pred.strip().upper() if isinstance(pred, str) else None
            valid = pred in CATEGORIES
            if truth == cat and pred == cat:
                tp += 1
            elif truth == cat:
                fn += 1
            elif valid and pred == cat:
                fp += 1
        scores.append(2 * tp / (2 * tp + fp + fn) if (2 * tp + fp + fn) else 0.0)
    return _round(sum(scores) / len(scores), 3) if scores else 0.0


def acc_intent(expected, answers):
    if len(expected) != len(answers):
        raise ValueError("expected and answers must have equal length")
    if not expected:
        return 0.0
    correct = sum(isinstance(a, dict) and a.get("intent") == e for e, a in zip(expected, answers))
    return _round(correct * 100 / len(expected), 1)


def json_valid_pct(answers):
    return _round(sum(a is not None for a in answers) * 100 / len(answers), 1) if answers else 0.0


def nonce_order(ids, nonce="hjtve19osqrc"):
    return sorted(ids, key=lambda i: hashlib.sha256(f"{nonce}:{i}".encode()).hexdigest())
