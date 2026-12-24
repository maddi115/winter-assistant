"""E5 - is this line about you? Your "only things I said about myself" check, plus: who is the sentence about?

"u just ate a pizza" is about someone else. "hes my favorite actor" is still about you, and your own FAVORITE rule knows that.
And "how's your hair?" is about your hair, so "i love your hair", what you typed to someone else, never answers it.
Saved AI chats and code in your notes aren't your words at all, so those never answer a question about you.
"""
import re

from retrieval.evidence_search import FAVORITE, REACTION
from retrieval.gradient import stem, tokenize
from transport import classify

ME = set("i im ive id ill my we were our".split())
THEY = set("u you ur your youre youll youve yall he hes she shes they theyre his her their hed shed theyd".split())
NOT_YET = re.compile(r"^(?:(?:yo|bro|bruh|dude|man|lol|lmao|omg|damn|yeah|yea|no|nah|so|and|but|well|ok|okay|like|honestly|tbh|ngl) )*(?:(?:u|you) know(?: what)? )?")
SAID = re.compile(r"\b(?:say|said|saying|talk|talked|talking|mention|mentioned)\b")
YOURS = re.compile(r"\b(?:ur|your|my)\b")
THEIRS = set("your ur his her their yo theyre moms dads mamas papas brothers sisters cousins friends grandmas grandpas aunts uncles girlfriends boyfriends exs neighbors".split())


def about(text):
    """1 = about yourself, -1 = about someone else, 0 = about a thing, or it can't tell"""
    if FAVORITE.search(text) or REACTION.search(text):
        return 1
    words = tokenize(NOT_YET.sub("", " ".join(tokenize(re.sub(r"@\w+", " ", text)))))
    first = next((w for w in words if w in ME | THEY), None)
    return 0 if first is None else 1 if first in ME else -1


def asks_about_you(t):
    """"what did you eat" is about you. "what do you think about ryan gosling" isn't: there a line about him is fine."""
    from test_stack.brain.thalamus import ASKING
    q = classify.norm(t.clean)
    m = ASKING.search(q)
    if m:
        return bool(YOURS.search(q[m.end():]))               # "how do you feel about your hair"
    return not SAID.search(q)


def whose(text, things):
    """Whose is it? "my" (my car), "their" (your car, his car, my moms car) or "" (the car, cars). My comes first if both are in there."""
    toks, found = re.findall(r"[a-z0-9]+|\x01", re.sub(r"['’]s\b", " \x01", text.lower()).replace("'", "").replace("’", "")), set()
    for k, w in enumerate(toks):
        if stem(w) in things:
            near = set(toks[max(0, k - 2):k])
            found.add("their" if near & THEIRS or "\x01" in toks[max(0, k - 1):k] else "my" if near & {"my", "our"} else "")
    return "my" if "my" in found else "" if "" in found else "their" if found else ""


def yours(t):
    """What of yours is this about? "how's your hair?" -> {"hair"}. Then "i love your hair" is about someone else's, so it can't answer that."""
    return {stem(w) for w in re.findall(r"\b(?:your|ur) (\w+)", classify.norm(t.clean))}


SOMEONE = re.compile(r"^(?:yo |so |and |hey )*(?:what|whats) (?:did|does|has|is|was) (\w+) (?:say|said|saying|tell|told|type|typed|write|wrote|think|thinking)\b(?! about (?:you|u|ur|your)\b)")
NOBODY = ME | THEY | set("we it that this there people everyone everybody anyone anybody someone somebody chat ya everything mean means".split())


def asks_about_someone(question, me=()):
    """"what did viewer5 say?" -> viewer5. Winter only has your side of a chat, so she has to say that. "" = it's a normal question"""
    m = SOMEONE.match(classify.norm(question).rstrip("? "))
    return m[1] if m and m[1] not in NOBODY and m[1] not in me else ""


# ---------- notes that aren't your words ----------
AI_CHAT = re.compile(r"\b(?:You're|You’re|Here's|Here’s|Would you like|Let me know|Great question|I'd recommend|Want me to|You can now|ChatGPT|Claude|As an AI)\b|\*\*[^*\n]+\*\*|[✅❌🎯📦🔍🚀⚠🔄]|\bYou said:|\[FROM:|^#{1,4} ", re.M)
CODE = re.compile(r"^\s*(?:def |class |import |from \w+ import|return\b|const |let |function |if __name__|sudo |pip |npm |git |cd |\$ )|[{};]\s*$|\w+\([^)\n]*\)\s*[:;{]|=>|</?\w+>|\w+ = \w+[.(\[]|```|Traceback|\bself\.", re.M)
MOST = 0.3                                                   # this much of a note looks like it: then all of it is


def not_your_words(text):
    return bool(AI_CHAT.search(text) or CODE.search(text))


def saved_from_elsewhere(brain, i):
    """Is this note a saved AI chat or code? Every note is only looked at once, and only when it's needed: there can be thousands."""
    h, words = brain.h, lambda x: f"{x.get('heading') or ''}\n{x['text']}"
    where, kept = h.__dict__.get("pieces_of"), h.__dict__.setdefault("elsewhere", {})
    if where is None:
        where = h.__dict__["pieces_of"] = {}
        for x in h.items[h.n_messages:]:
            where.setdefault(x["addr"].split(":")[0], []).append(x)
    note = h.items[i]["addr"].split(":")[0]
    if note not in kept:
        pieces = where.get(note, [])
        kept[note] = bool(pieces) and sum(not_your_words(words(x)) for x in pieces) / len(pieces) >= MOST
    return kept[note] or not_your_words(words(h.items[i]))
