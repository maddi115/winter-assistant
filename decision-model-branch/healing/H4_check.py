"""H4 - she checks her own answer before you see it. You don't have to tell her that a line is bad.

  1  it answers the question
  2  half a sentence     "whenever i eat spicy noodles"   -> what you typed next is put behind it (H1). Is there nothing? Then it's dropped
  3  it says nothing     "im working on it"             -> dropped
  4  it's about something else                          -> dropped

Rules look first, and that's free. A picker only looks too when there's doubt: the two pickers didn't agree, or there was only one and
the bar isn't full. Dropped lines never come back for this question, and the rest fights again, 2 times at most.

Her own checks are never saved as your corrections. Only what you say counts as that.
"""
import re

import S5_pick
from healing import H1_finish
from retrieval.gradient import content_terms
from transport import classify
from transport.verdict import NEGATORS, _tokens, base_forms, polarity

AGAIN = 2
FINE, HALF, EMPTY, ELSE = 1, 2, 3, 4
WHY = {HALF: "that's only half a sentence", EMPTY: "it doesn't say anything", ELSE: "it's about something else"}

# words that add nothing by themselves. "good" and "never" aren't in here: those do say something
AIR = set("lol lmao yeah yea yes ok okay oh um uh well so really very just still also too now rn today right thing things stuff something anything everything it that this "
          "one lot bit kinda like know mean guess think say said saying talk talking bro dude man guys chat people get got getting go going gonna wanna want do doing did "
          "have having make making work working try trying be been time day way much many back up out on".split())


def says_nothing(question, text):
    """You ask "any projects u working on?", and the line is "im working on it". Every real word in it was already in the question."""
    q = classify.unslang(question)
    if classify.question_type(q) == "yes_no" and not re.match(r"any\b", classify.norm(q)):
        return False                                         # "do you like tacos?" - "i like tacos" is a fine answer
    toks = _tokens(re.sub(r"@\w+", " ", text))
    if not toks or polarity(text) or NEGATORS & set(toks) or any(ch.isdigit() for ch in text):
        return not toks
    asked = {f for w in _tokens(q) for f in base_forms(w)} | set(content_terms(q))
    return not [w for w in content_terms(" ".join(toks)) if w not in AIR and w not in asked and not base_forms(w) & asked]


def by_rules(question, text, other_half):
    """1 to 4. other_half() says if what you typed next finishes this line."""
    if H1_finish.cut_off(text) or H1_finish.waits(text):
        time = classify.question_type(classify.unslang(question)) == "temporal" and not H1_finish.cut_off(text)
        return FINE if time or other_half() else HALF        # "when did you start?" - "when i was a kid" is whole
    return EMPTY if says_nothing(question, text) else FINE


def look(question, lines, other_half, llm=None, persona=""):
    """One number for every line. lines = what's on screen, other_half(n) = can H1 finish line n? llm = who looks too, or None for only the rules"""
    marks = [by_rules(question, x, lambda n=n: other_half(n)) for n, x in enumerate(lines)]
    left = [n for n, m in enumerate(marks) if m == FINE]
    if llm is not None and left:
        for n, m in zip(left, S5_pick.check(question, [lines[n] for n in left], llm, persona)):
            marks[n] = FINE if m == HALF and other_half(n) else m
    return marks
