"""Finds the ideas in your chat messages. Rules only: a message that looks like an idea, with its address. Nothing is judged or made up.

It only reads the messages that are already in Winter. Your notes aren't used here.
"""
import re

import words
from transport.verdict import _tokens

MAKE = r"(?:make|build|create|start|invent|launch|design|code|sell|write|record|film|host|organize)"
IDEA = re.compile(
    r"\b(?:business|app|game|video|stream|startup|product|website|content|song|shirt|merch|million dollar|billion dollar) ideas?\b|"
    r"\b(?:i (?:have|had|got|just had|just got)|heres|here is) (?:an?|this|another)(?: \w+){0,2} idea\b|^idea\b|\bidea: ?(?=\w{2})|\bmy (?:next |new |big )?idea (?:is|was)\b|"
    rf"\b(?:i|we|somebody|someone|yall)(?: \w+)? (?:should|could|gotta|wanna|want to|gonna|going to|might|need to)(?: \w+)? {MAKE} (?:an?|my|our|my own|the first|one)\b|"
    r"\bopen an? (?:\w+ )?(?:shop|store|cart|business|cafe|restaurant|truck|stand|studio)\b|"
    r"\bwhat if (?:i|we|there (?:was|were)|someone|you could)\b|"
    r"\bwould be (?:so |really |pretty )?(?:cool|dope|sick|nice|fire|awesome|great) (?:if (?:i|we|there|someone|you could)|to (?:make|build|have))\b|"
    r"\b(?:need|want|wish there was|imagine|invent) an? (?:\w+ )?(?:app|website|site|tool|bot|machine|robot|service) (?:that|where|which|for|to)\b", re.I)
NOT = re.compile(r"\b(?:no|any|bad|what a|not a good) idea\b|\bidea (?:what|why|how|who|where|if)\b|"
                 rf"\b{MAKE} (?:a|an|my|some|the first|one) (?:\w+ )?(?:mistakes?|difference|decision|choice|deal|joke|fool|mess|noise|call|move|fight|war|riot|drama|day|week|bed|face|point|note)\b", re.I)
LEAST, LONGEST = 5, 60                      # words


def looks_like_one(text):
    text = words.clean(text) if hasattr(words, "clean") else text
    plain = " ".join(text.replace("'", "").replace("’", "").split())
    return LEAST <= len(plain.split()) <= LONGEST and bool(IDEA.search(plain)) and not NOT.search(plain)


def find(messages, about=""):
    """The messages that look like an idea, newest first. The same words twice count once. about = only the ones with these words."""
    want, seen, out = {words.stem(w) for w in _tokens(about)}, set(), []
    for m in reversed(messages):
        same = " ".join(_tokens(m.text))
        if same in seen or not looks_like_one(m.text) or not want <= {words.stem(w) for w in _tokens(m.text)}:
            continue
        seen.add(same)
        out.append(m)
    return out
