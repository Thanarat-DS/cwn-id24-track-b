import math
import unittest

from ai.common.triage import (acc_intent, build_answer, category_token_logprobs,
                              conf_pct, json_valid_pct, macro_f1_category,
                              nonce_order, parse_model_text, status, text_len)


class TriageTests(unittest.TestCase):
    def test_prompt_and_message_shape(self):
        from ai.common.prompt import CATEGORIES, INTENTS, build_messages
        self.assertEqual(len(CATEGORIES), 11)
        self.assertEqual(sum(map(len, INTENTS.values())), 27)
        messages = build_messages("hello")
        self.assertEqual([m["role"] for m in messages], ["system", "user"])
        self.assertIn("Do not include confidence", messages[0]["content"])

    def test_rules_edges(self):
        def a(cat="ORDER", conf=90, n=120):
            return {"category": cat, "conf_pct": conf, "reply_len": n}
        self.assertEqual([status(a("REFUND", x), 13) for x in (74, 75, 76)], ["WARN", "ALERT", "ALERT"])
        self.assertEqual([status(a(conf=x), 11) for x in (59, 60, 61)], ["WARN", "OK", "OK"])
        self.assertEqual([status(a(n=x), 11) for x in (19, 20, 21)], ["WARN", "OK", "OK"])
        self.assertEqual([status(a(), x) for x in (4, 5, 6)], ["INVALID", "OK", "OK"])

    def test_priority_cases(self):
        self.assertEqual(status({"category": "PAYMENT", "conf_pct": 90, "reply_len": 10}, 13), "ALERT")
        self.assertEqual(status({"category": "REFUND", "conf_pct": 90, "reply_len": 120}, 2), "INVALID")

    def test_metrics_manual_example(self):
        gold = ["ORDER", "ORDER", "REFUND", "REFUND", "PAYMENT", "PAYMENT"]
        predcats = ["ORDER", "REFUND", "REFUND", "REFUND", "PAYMENT", "ORDER"]
        answers = [{"category": c, "intent": "i"} for c in predcats]
        self.assertEqual(macro_f1_category(gold, answers), 0.656)
        self.assertEqual(acc_intent(["i", "x", "i", "x", "i", "x"], answers), 50.0)
        self.assertEqual(json_valid_pct(answers), 100.0)

    def test_logprob_offsets_and_answer(self):
        text = '{"category":"REFUND", "intent":"get_refund", "reply":"hello"}'
        toks = [{"token": '{"category":"RE', "logprob": -0.1},
                 {"token": 'FUND", "intent":"get_refund", "reply":"hello"}', "logprob": -0.2}]
        selected = category_token_logprobs(toks, text)
        self.assertEqual(selected, toks)
        answer, raw = build_answer(text, toks)
        self.assertEqual(answer, {"category": "REFUND", "intent": "get_refund", "conf_pct": math.floor(math.exp(-.3)*100), "reply_len": 5})
        self.assertEqual(raw["logprobs"], toks)

    def test_invalid_json_and_mock_length(self):
        self.assertIsNone(parse_model_text("not json"))
        self.assertEqual(build_answer("{broken", []), (None, {"text": "{broken", "logprobs": [], "completion_tokens": 0}))
        self.assertEqual(text_len("[[REFUND:90:120]] refund please"), 13)

    def test_nonce_order(self):
        self.assertEqual(nonce_order(["b", "a"]), sorted(["b", "a"], key=lambda i: __import__("hashlib").sha256(f"hjtve19osqrc:{i}".encode()).hexdigest()))


if __name__ == "__main__":
    unittest.main()
