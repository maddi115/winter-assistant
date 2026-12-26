"""W11 - what never leaves this PC: passwords, keys, card numbers. She learns nothing from those, and a leaked key costs you money.

Everything else in the notes you picked goes to MiniMax, because you said that's fine. Your private folder can't be picked at all.
Your private topics (config.json) are left out when the notes are read, unless you turn that off in Settings.
"""
import re

from picker.P1_choose import LOOKS_LIKE_A_KEY

VALUE = re.compile(r"\bsk-[\w-]{16,}|\bgh[pousr]_\w{20,}|\bAKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY|\b(?:\d[ -]?){13,16}\b(?![\d/])|\b[0-9a-fA-F]{32,}\b|\b\d{3}-\d{2}-\d{4}\b|"
                   r"\b(?:pass(?:word|wd|code|phrase)?s?|pin|pwd)\b\s*(?:is\b|[:=])\s*\S+|\b(?:api[_ -]?keys?|secrets?(?:[_ -]key)?|tokens?)\b\s*(?:is\b|[:=])\s*[\w\-./+]{8,}", re.I)
BLOB = re.compile(r"(?<![\w/.-])(?=[\w+=]*\d)(?=[\w+=]*[a-z])(?=[\w+=]*[A-Z])[\w+=]{24,}(?![\w/.-])")       # big, small and numbers glued together: a key
LEFT_OUT = "[left out: it looks like a password or a key]"


def secret(text):
    return bool(VALUE.search(text) or LOOKS_LIKE_A_KEY.search(text) or BLOB.search(re.sub(r"https?://\S+", "", text)))


def scrub(text):
    """(the text without lines that hold a password or key, how many that were)"""
    out, n = [], 0
    for line in text.split("\n"):
        if secret(line):
            number = re.match(r"\s*\[\d+\] ", line)
            out.append((number[0] if number else "") + LEFT_OUT)
            n += 1
        else:
            out.append(line)
    return "\n".join(out), n
