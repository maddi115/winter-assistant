"""Patterns: what you talk about more, less, or stopped talking about. Every number is counted."""
from datetime import date, timedelta

import words
from A4_check import HARD

NAME, EVERY = "patterns", 24 * 7
SPAN, LEAST = 45, 3                # days in each half, and days a topic has to come up in one of them
REAL = 1.5                         # it has to change by half or more. 36 days -> 32 days is nothing


def halves(world):
    """The last 45 days you chatted in, and the 45 before that. Counted back from your newest message."""
    ms = [m for m in world.messages if m.day]
    if not ms:
        return [], [], ""
    end = date.fromisoformat(ms[-1].day)
    a, b = (end - timedelta(days=SPAN)).isoformat(), (end - timedelta(days=2 * SPAN)).isoformat()
    return [m for m in ms if m.day > a], [m for m in ms if b < m.day <= a], ms[-1].day


def look(world):
    new, old, end = halves(world)
    if not new or not old or f"{end}:{len(world.messages)}" in world.state.get("used", {}).get(NAME, []):
        return []                                          # nothing new since last time
    now, was = words.by_day(new, world.config.private_topics), words.by_day(old, world.config.private_topics)
    out = [(w, len(was.get(w, ())), len(now.get(w, ()))) for w in set(now) | set(was)]
    return [x for x in out if not HARD.search(x[0]) and max(x[1:]) >= LEAST and abs(x[1] - x[2]) >= 2 and max(x[1:]) >= REAL * min(x[1:])]


def do(world, found):
    from jobs import Note
    name = lambda w: words.as_typed(w, world.messages)
    days = lambda n: words.count(n, "day")
    up = sorted((x for x in found if x[1] and x[2] > x[1]), key=lambda x: (x[1] - x[2], x[0]))[:3]
    fresh = sorted((x for x in found if not x[1]), key=lambda x: (-x[2], x[0]))[:3]
    down = sorted((x for x in found if x[2] and x[2] < x[1]), key=lambda x: (x[2] - x[1], x[0]))[:3]
    gone = sorted((x for x in found if not x[2]), key=lambda x: (-x[1], x[0]))[:3]
    lines = [f"New: {name(w)} ({days(n)})" for w, _, n in fresh] + [f"More: {name(w)} ({days(a)} → {days(b)})" for w, a, b in up] \
        + [f"Less: {name(w)} ({days(a)} → {days(b)})" for w, a, b in down] + [f"Stopped: {name(w)} ({days(a)} → 0)" for w, a, _ in gone]
    _, _, end = halves(world)
    return Note(f"What changed in the {SPAN} days up to {end}", lines, used=[f"{end}:{len(world.messages)}"])
