"""Connect: finds two messages from very different times that share a rare thing."""
from collections import defaultdict
from datetime import date

import words
from A4_check import HARD
from transport.classify import private_pattern

NAME, EVERY = "connect", 6
APART = 45                         # days


def look(world):
    """[(word, old message, new message, days apart)], furthest apart first."""
    used, hidden = set(world.state.get("used", {}).get(NAME, [])), private_pattern(list(world.config.private_topics))
    people, there = words.names(world.messages), defaultdict(list)
    for m in world.messages:
        if m.addr and m.day and not HARD.search(m.text):
            for w in set(words.topics(m.text)):
                there[w].append(m)
    out = []
    for w, ms in there.items():
        if w in used or w in people or len(w) < 4 or not 2 <= len(ms) <= 4 or (hidden and hidden.search(w)):
            continue
        a, b = ms[0], ms[-1]
        far = (date.fromisoformat(b.day) - date.fromisoformat(a.day)).days
        if far >= APART and all(6 <= len(words.clean(m.text).split()) <= 40 for m in (a, b)) and words.clean(a.text).lower() != words.clean(b.text).lower():
            out.append((words.as_typed(w, [a, b]), a, b, far))
    return sorted(out, key=lambda x: (-len(set(words.topics(x[1].text)) & set(words.topics(x[2].text))), -x[3], x[0]))


def do(world, found):
    from jobs import Note, quote
    from retrieval.gradient import stem
    word, a, b, far = found[0]
    return Note(f"Two memories, {far} days apart, both about {word}", [f"{a.day}  {quote(a)}", f"{b.day}  {quote(b)}"],
                [(a.addr, a.text), (b.addr, b.text)], used=[stem(word)])
