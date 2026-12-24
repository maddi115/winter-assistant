"""Curious: truth against truth. Finds two messages where you said the opposite, and asks which one is true now. Your answer goes in the answer key."""
import json
import re
from collections import defaultdict

import trail
import words
from stack import E7_sides
from stack.E5_about import whose
from T5_answer_key import same_question
from transport.classify import private_pattern
from A4_check import HARD
from retrieval.gradient import stem
from transport.verdict import NEG_VERBS, POS_VERBS, _tokens, polarity, polarity_about

NAME, EVERY = "curious", 0
MOST, SHOW = 40, 5                 # a word in more messages than this is too general
NOT_A_THING = {stem(w) for w in E7_sides.GOOD | E7_sides.BAD | set("ugly pretty cute stupid dumb weird crazy sad happy lucky sorry".split())}
TO_YOU = re.compile(r"\b(?:love|like|hate|miss|want|need) (?:you|u|ya|yall|(?:it )?(?:when|how|that|if))\b", re.I)       # "i love you with all my heart" isn't about your heart


def feels(text, word):
    """+1 you like it, -1 you don't, 0 = this message doesn't really say that about this word"""
    found = sum(polarity_about(s, [word]) for s in E7_sides.sentences(text, [word]) if not E7_sides.other_thing(s, [word]) and not TO_YOU.search(s))
    return (found > 0) - (found < 0)


def look(world):
    """[(word as you type it, older message, newer message)], newest first."""
    if waiting(world):
        return []                                          # one question at a time
    used, hidden = set(world.state.get("used", {}).get(NAME, [])), private_pattern(list(world.config.private_topics))
    people, feel, seen = words.names(world.messages), defaultdict(list), defaultdict(int)
    for m in world.messages:
        terms = words.topics(m.text)
        for w in terms:
            seen[w] += 1
        if len(m.text.split()) > 30 or m.text.strip().endswith("?") or not polarity(m.text) or (hidden and hidden.search(m.text)) or HARD.search(m.text):
            continue
        for w in terms:
            p = feels(m.text, w) if w not in people and w not in NOT_A_THING else 0
            if p:
                feel[w, which(m.text, w), whose(m.text, {w})].append((m, p))       # "i love your hair" and "i hate my hair" aren't opposites
    out, lines = [], set()
    for (w, _, _), said in feel.items():
        if w in used or not 2 <= seen[w] <= MOST:
            continue
        newest, sign = said[-1]
        older = next((m for m, p in reversed(said) if p == -sign and m.day != newest.day), None)
        if older is None or not older.addr or not newest.addr or (older.addr, newest.addr) in lines:
            continue
        word = words.as_typed(w, [older, newest])
        q = question(word)
        if world.wheel.key.find(q):
            continue                                       # you already answered that one
        lines.add((older.addr, newest.addr))
        out.append((word, older, newest))
    return sorted(out, key=lambda x: x[2].when, reverse=True)


def which(text, word):
    """The word that says which one it is: "plain" in plain yogurt, "" in this yogurt. Only the same one can be an opposite."""
    toks = _tokens(text)
    at = next((n for n, t in enumerate(toks) if stem(t) == word), 0)
    before = toks[at - 1] if at else ""
    return stem(before) if before and before not in POS_VERBS | NEG_VERBS and words.topics(before) else ""


def question(word):
    return f"do you like {word}?"


def waiting(world):
    """Is there still a question of hers that you haven't seen?"""
    try:
        rows = [json.loads(x) for x in (world.space / "diary.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    except (OSError, ValueError):
        return False
    seen = set(trail.read(world.trails)["seen"])
    return any(r.get("question") and r["id"] not in seen for r in rows)


SHAPE = {"type": "object", "properties": {"pick": {"type": "integer"}}, "required": ["pick"]}


def choose(world, found):
    """Qwen picks which pair is really about the same thing. If he can't, it's the newest one."""
    if world.llm is None or len(found) < 2:
        return 0
    listing = "\n".join(f'[{n}] {w}: "{a.text[:120]}" / "{b.text[:120]}"' for n, (w, a, b) in enumerate(found, 1))
    try:
        n = json.loads(world.llm.chat_json([
            {"role": "system", "content": f"{world.config.persona_name} wrote these pairs of chat lines. In which pair do the two lines say the opposite "
                                          'about the same thing? Pick the clearest one. Reply ONLY as JSON: {"pick": 1}'},
            {"role": "user", "content": listing}], SHAPE, max_tokens=20, temperature=0.0))["pick"]
        return n - 1 if 1 <= n <= len(found) else 0
    except Exception:
        return 0


def do(world, found):
    from jobs import Note, quote
    found = found[:SHOW]
    word, older, newer = found[choose(world, found)]
    return Note(f"You said two different things about {word}",
                [f"[1] {older.day}  {quote(older)}", f"[2] {newer.day}  {quote(newer)}", "Which one is true now?"],
                [(older.addr, older.text), (newer.addr, newer.text)], question(word), [stem(word)])
