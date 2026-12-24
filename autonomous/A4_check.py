"""A4 - nothing goes in her diary unless it's true. Every quote goes through the wheel.

NEVER_FORGET.md, rule 3: she writes nothing of her own. A note is real messages, real counts and fixed words.
"""
import re

from marks import MATCH, NO_MATCH, Claim, Pick

# You can ask about these. She just never brings them up by herself.
HARD = re.compile(r"\b(diagnos\w*|disease\w*|disorder\w*|illness\w*|sick|surger\w*|hospital\w*|pregnan\w*|miscarr\w*|depress\w*|anxiety|suicid\w*|"
                  r"kill(ed|ing)? (my|him|her)self|kms|self.?harm\w*|overdos\w*|addict(ed|ion)|rehab|abus\w*|rape\w*|cancer|died|dead|death|funeral\w*|passed away|"
                  r"arrested|jail|prison|pain|painful)\b", re.I)


def quotes(note, wheel):
    """The note if every quote in it is really yours, else None."""
    if any(HARD.search(words) for _, words in note.quotes):
        return None
    for addr, words in note.quotes:
        marks = wheel.check(Claim("", (Pick(addr, words),))).picks[0]
        if not any(m.check == "T1" and m.result == MATCH for m in marks) or any(m.result == NO_MATCH for m in marks):
            return None
    if any(m.result == NO_MATCH for m in wheel.check(Claim("", screen="\n".join([note.title, *note.lines, note.question, *(p["text"] for p in note.prompts)]))).marks):
        return None                                        # something private
    return note
