"""E7 - two sides. "do you like coffee?" is yes against no, "cats or dogs?" is cats against dogs. Truth against truth.

Every line of yours that takes a side goes on the stack of that side, and each stack fills its own bar (E6). What a line says is decided
by your own rules (transport/verdict.py and test_stack/answer_checker.py), and one more: "i love coffee" is a yes, "coffee is gross" is a no.
The pickers only choose which of those lines really answer it. The words yes and no never come from an AI.
"""
import re
from dataclasses import dataclass

import S3_rank
import S4_bar
from retrieval.gradient import STOP_WORDS, stem
from stack import E6_pile
from stack.E5_about import THEIRS, whose
from test_stack.answer_checker import ask_about, states
from transport import classify
from transport.verdict import ADVERBS, NEGATORS, action_polarity, mentions_object, polarity_about, possesses
from words import CHATTY

READ, SHOW = 6, 3                                # lines of one side that are read, and that the pickers see
YES, NO = "yes", "no"


@dataclass
class Side:
    name: str
    rows: list                                   # every line of yours on this side, newest first
    stack: object = None                         # S4_bar.Stack
    score: int = 0                               # cats or dogs: how often you said you like it, minus how often you don't


GOOD = set("awesome amazing delicious great good perfect fire dope bomb yummy beautiful cool fun underrated goated".split())
BAD = set("gross nasty disgusting trash garbage overrated bad terrible horrible awful boring annoying mid lame".split())
IS, ISNT = set("is are was were tastes tasted taste smells looks sounds".split()), set("isnt arent wasnt werent aint".split())
VERY = ADVERBS | set("very super pretty hella too such a an the all".split())
WHEN = set("period lowkey highkey tho daily weekly atm yall since during until".split())        # "i love trains tho": still about trains
WHERE = set("day days thing things idea time times person people guy guys girl one ones".split())       # "a bad idea" is about the idea


def opinion(text, subject):
    """"soda is gross", "my computer is trash", "that song slaps": about the thing itself, there's no "i like" in it. +1, -1 or 0"""
    if text.strip().endswith("?"):
        return 0
    text, found = re.sub(r"['’]s\b", " \x01 ", re.sub(r"@\w+", " ", text.lower())), []        # "my moms car is trash" isn't about mom
    for part in re.split(r"[.!?,;:\n]+", text):
        toks = re.findall(r"[a-z0-9]+|\x01", part.replace("'", "").replace("’", ""))
        for k, w in enumerate(toks[:-1]):
            if stem(w) not in subject or set(toks[max(0, k - 2):k]) & (THEIRS | {"\x01"}):
                continue
            n = k + 1
            if toks[n] in ("sucks", "suck", "sucked", "slaps", "rocks"):
                found.append(1 if toks[n] in ("slaps", "rocks") else -1)
                continue
            no = toks[n] in ISNT
            if toks[n] not in IS | ISNT:
                continue
            n += 1
            while n < len(toks) and toks[n] in VERY | NEGATORS:
                no |= toks[n] in NEGATORS
                n += 1
            after = toks[n + 1:n + 3]
            if n < len(toks) and toks[n] in GOOD | BAD and (not after or after[0] not in WHERE | {"for", "at", "enough"} or after in (["for", "me"], ["for", "us"])):
                found.append((1 if toks[n] in GOOD else -1) * (-1 if no else 1))
    return (sum(found) > 0) - (sum(found) < 0)


def other_thing(text, subject):
    """"i watched the weather forecast": that's a forecast, not the weather. True if every time the word is only the first half of another one."""
    toks = re.findall(r"[a-z0-9]+", text.lower().replace("'", "").replace("’", ""))
    after = [toks[k + 1] if k + 1 < len(toks) else "" for k, w in enumerate(toks) if stem(w) in subject]
    return bool(after) and all(len(w) > 2 and w not in STOP_WORDS | WHEN and w not in CHATTY and stem(w) not in subject for w in after)


ENDS = re.compile(r"(?<!\bdr)(?<!\bmr)(?<!\bms)(?<!\bst)\.+|[!?;\n]+|(?:^|\s)[:;=xX8]['-]?[()DPp3oO/\\|*]+(?=\s|$)", re.I)       # a smiley ends a sentence too
BACK = re.compile(r"\b(?:it|that|them|those|these|em|this)\b", re.I)


def sentences(text, subject):
    """The sentences that are about it. "i hate not sleeping. my dog wakes me up" says nothing about the dog.
    The next one belongs to it if it points back: "i tried sushi again. i love it now"."""
    parts = [x.strip() for x in ENDS.split(text) if x.strip()]
    here = [mentions_object(x, subject) for x in parts] + [True]
    return [x + (f" {parts[n + 1]}" if not here[n + 1] and BACK.search(parts[n + 1]) else "") for n, x in enumerate(parts) if here[n]]


def says(text, ask):
    """+1 this line says yes, -1 it says no, 0 it doesn't say"""
    if text.strip().endswith("?"):
        return 0
    if ask["have"]:                                          # "do you have a dog?": "my dog" is a yes
        return (action_polarity(text, ask["verbs"]) or int(possesses(text, ask["subject"][0]))) if mentions_object(text, ask["subject"]) else 0
    if not ask["feeling"]:
        return states(text, ask)
    found = 0
    for part in sentences(text, ask["subject"]):
        sign = states(part, ask)
        if sign and not polarity_about(part, ask["subject"]) and other_thing(part, ask["subject"]):
            sign = 0                                         # it only says what you did, and with something else
        found += sign or opinion(part, ask["subject"])
    return (found > 0) - (found < 0)


def signed(brain, t, ask):
    """[(row, +1 or -1)], newest first. All your messages are read, not only the pile: one missed "i hate it now" would make the answer wrong."""
    h = brain.h
    ok, keys = h.allowed(t), [k[:4] for k in ask["subject"]]
    if not keys:
        return []
    found = [(i, says(h.items[i]["text"], ask)) for i in range(h.n_messages) if ok[i] and any(k in h.items[i]["text"].lower() for k in keys)]
    found = sorted(((i, s) for i, s in found if s), key=lambda x: (-h.secs[x[0]], -x[0]))
    if ask["have"]:
        return found
    owner = {i: whose(h.items[i]["text"], ask["subject"]) for i, _ in found}
    about = "your" if re.search(r"\b(?:your|ur|yo)\b", ask["q"].lower()) else whose(ask["q"], ask["subject"])
    not_that = {"your": "their", "": "their", "my": "my"}.get(about)       # "i love your hair" says nothing about yours. "do you like MY hair?" is about the hair of who's asking
    found = [x for x in found if owner[x[0]] != not_that]
    if about == "your" and "my" in (owner[i] for i, _ in found):           # "your computer" is about "my computer", if there's a line like that
        found = [x for x in found if owner[x[0]] == "my"]
    return found


def build(brain, t, name, rows, wheel, thrown, settings, against=()):
    """One side with its stack, or None if nothing of it may be used. against = the lines of the other side."""
    h = brain.h
    rows = [r for r in rows if S3_rank.lets_through(brain, t, r, wheel, thrown, settings)]
    if not rows:
        return None
    first = [r for r in rows if r in t.hits]                 # what your stack found itself, then the newest ones
    todo = list(dict.fromkeys(rows[:2] + first + rows))[:READ]
    h.vote(t, f"{name} line", todo)
    mine = {h.same[r] for r in todo}
    hits = [x for i, x in t.hits.items() if h.same[i] in mine and not h.is_note[i]]
    brain.focus._judge(t, [x for x in hits if x.judged is None])
    hits = sorted((x for x in hits if x.judged is not None), key=lambda x: S3_rank._order(brain, t, x, settings))
    if not hits:
        return None
    days = len({int(h.secs[r] // 86400) for r in rows if h.secs[r] > 0})
    newer = h.items[against[0]]["addr"] if against and h.secs[against[0]] > h.secs[rows[0]] else ""
    s = S4_bar.Stack(hits, newer=newer, evidence=(hits[0].judged, 1, min(2, max(0, days - 1)), 0, int(bool(newer)), 0.0))
    s.points, s.why = E6_pile.points(brain, t, hits, max(1, days), False, newer)
    return Side(name, rows, s)


def yes_no(brain, t, question, wheel, thrown, settings):
    """[the stronger side, the other one], without a side that has no lines. [] = you never said yes or no about it."""
    ask = ask_about(question)
    if not ask["yes_no"] or not ask["subject"]:
        return []
    want = -1 if ask["flip"] else 1                          # "do you hate it?": then "i hate it" is the yes
    found = signed(brain, t, ask)
    rows = {YES: [r for r, s in found if s == want], NO: [r for r, s in found if s == -want]}
    sides = [build(brain, t, name, rows[name], wheel, thrown, settings, rows[NO if name == YES else YES]) for name in (YES, NO)]
    return sorted((s for s in sides if s), key=lambda s: (-s.stack.points, -brain.h.secs[s.rows[0]]))


def versus(brain, start, options, wheel, thrown, settings):
    """cats against dogs. start(question) searches one side the normal way. Gives ([side, side], [lines about both])"""
    sides, both, words = [], [], [w for _, w in options]
    for (root, word), (other, _) in zip(options, options[::-1]):
        t = start(f"do you like {word}?")
        found = signed(brain, t, ask_about(f"do you like {word}?"))
        likes, hates = [r for r, s in found if s > 0], [r for r, s in found if s < 0]
        side = build(brain, t, word, likes, wheel, thrown, settings) if likes else None
        side = side or Side(word, [])
        side.score, side.against, side.thought = len(likes) - len(hates), [r for r in hates if S3_rank.lets_through(brain, t, r, wheel, thrown, settings)], t
        both += [r for r in likes + hates if other in {stem(w) for w in classify.norm(brain.h.items[r]["text"]).split()}]
        sides.append(side)
    return sides, list(dict.fromkeys(both))
