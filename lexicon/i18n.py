"""English interface copy shared with the browser. Lexical records keep their source language."""
import json
from pathlib import Path

from django.utils.translation import get_language

ENGLISH = json.loads(Path(__file__).with_name("english.json").read_text(encoding="utf-8"))


def text(message, **values):
    copy = ENGLISH.get(message, message) if get_language() == "en" else message
    return copy.format(**values) if values else copy
