"""Load the shared SupportTriage model prompt."""
import json
from pathlib import Path

_PROMPT = json.loads(Path(__file__).with_name("prompt.json").read_text(encoding="utf-8"))
SYSTEM_PROMPT = _PROMPT["system_prompt"]
CATEGORIES = _PROMPT["categories"]
INTENTS = _PROMPT["intents"]


def build_messages(text):
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": _PROMPT["user_template"].format(text=text)},
    ]
