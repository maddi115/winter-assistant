"""W4 - the tentacles. She starts with 3, and gets 13 when her ideas beat plain search (W13_ten.py). Each one has its own move and its own branch: what it
finds stays there, until the judge looked at it (W6) and the boss kept it (W7).

A tentacle passes numbers of lines, never whole texts, and it can only do this. Every step is written down, that's its trail:
  WANDER   where to start      TUNNEL   follow a tunnel      JUDGE   keep the best places      OPEN   read the real line      WRITE   write one idea
There is no delete, move or change. A step that isn't on the list, or too many steps, stops the tentacle.
"""
import random
from pathlib import Path

import L11_age
from W5_writer import nums, shape, text

STEPS, MOST_STEPS, PLACES = ("WANDER", "TUNNEL", "JUDGE", "OPEN", "WRITE"), 14, 3
MOODS = ("follow", "lost", "wander")                          # go on with a warm trail, dig up something forgotten, or go anywhere
# (name, the tunnel it follows, what it's asked to do)
MOVES = [
    ("combine", "far", "Combine these into one new thing. What can they only do together?"),
    ("deeper", "near", "Go deeper into the same thing. What's the next step nobody took?"),
    ("bring back", "old", "One of these is old. What would it be if he started it today, with what he knows now?"),
    ("steal", "far", "Take how the one works, and use it for the other."),
    ("10x cheaper", "near", "Make it ten times cheaper or simpler, and keep what matters."),
    ("the problem", "old", "What's the real problem that keeps coming back in these? Solve that one."),
    ("someone else", "far", "Do the same thing for completely different people, who are already in his lines."),
    ("remove a part", "near", "Take one part away. What's left, and why is it better?"),
    ("tomorrow", "old", "What's the smallest version of this that can happen tomorrow, in the real world?"),
    ("flip", "near", "Turn it around: the other side pays, asks or brings it."),
    ("what's missing", "far", "One of these has what the other is missing. Put it there."),
    ("the money", "near", "Who already pays for something like this, going by his lines? Build it for them."),
    ("the pattern", "old", "He came back to this after a long time. What does that say he should build?"),
]
PROMPT = Path(__file__).with_name("storm_prompt.txt")
SHAPE = shape(title="str", idea="str", first="str", from_="ints")


class Stop(RuntimeError):
    """The tentacle did something that isn't allowed."""


class Tentacle:
    """tunnels = W12_tunnels.Tunnels, read(id) = the real row of a line or None if it isn't there anymore, seen = {line: how often she was there}"""
    def __init__(self, move, tunnels, read, mind, seen=None, warnings="", door=None):
        self.move, self.tunnels, self.read, self.mind, self.seen, self.warnings = move, tunnels, read, mind, seen or {}, warnings
        self.door, self.stopped = door, ""                    # door(lines) -> (the strong ones, why not). F3_worth_it.strong
        self.trail, self.edges = [], []

    def step(self, name, *more):
        if name not in STEPS:
            raise Stop(f"{name} isn't one of her steps")
        if len(self.trail) >= MOST_STEPS:
            raise Stop("too many steps")
        self.trail.append(" ".join([name, *map(str, more)]))

    def reach(self, start):
        """Two tunnels deep: {line: (how strong, why, the way there)}"""
        kind = self.move[1]
        self.step("TUNNEL", start, kind)
        first = self.tunnels.go(start, kind) or self.tunnels.go(start, "near") or self.tunnels.go(start, "far")
        out = {to: (s, why, [(start, to)]) for to, s, why in first}
        for to, s, _ in first:
            for far, s2, why2 in self.tunnels.go(to, kind):
                if far != start and far not in out:
                    out[far] = (s * s2 * 0.5, why2, [(start, to), (to, far)])
        return out

    def best(self, start, found, origin):
        """The strongest places, but new ones first, and each from another note."""
        self.step("JUDGE", len(found))
        order = sorted(found, key=lambda i: (-(found[i][0] + 0.15 / (1 + self.seen.get(i, 0))), i))
        out, notes = [], {origin(start)}
        for i in order:
            if origin(i) not in notes:
                out.append(i)
                notes.add(origin(i))
            if len(out) == PLACES:
                break
        return out

    def run(self, start, origin):
        """{"title", "idea", "first", "lines", "trail", "edges"} or None"""
        self.trail, self.edges, self.stopped = [], [], ""
        self.step("WANDER", start)
        found = self.reach(start)
        lines = []
        for i in [start, *self.best(start, found, origin)]:
            self.step("OPEN", i)
            row = self.read(i)
            if row:                                           # a line you removed is never used
                lines.append(row)
        if self.door:                                         # not 2 strong lines that belong together? Then nothing is made, and MiniMax is never asked
            lines, self.stopped = self.door(lines)
        if len(lines) < 2:
            return None
        edges = [e for r in lines if r["id"] in found for e in found[r["id"]][2]]
        got = write(self.mind, self.move, lines, self.warnings, self.step)
        return got and got | {"trail": self.trail, "edges": edges, "branch": self.move[0]}


def write(mind, move, lines, warnings="", step=lambda *a: None):
    """One idea from these lines, or None. Plain search uses exactly this too, so the test between them is fair."""
    from L9_battle import shown
    step("WRITE")
    d, by = mind.write(f"storm: {move[0]}", PROMPT.read_text(encoding="utf-8"), [], SHAPE, f"What to do with them: {move[2]}\n\n{L11_age.tell(lines)}{warnings}\nThe lines:\n{shown(lines)}", 500)
    said = text(d.get("idea"), 700)
    if not said:
        return None
    used = [lines[n - 1] for n in nums(d.get("from")) if 1 <= n <= len(lines)]
    return {"title": " ".join(text(d.get("title"), 90).split()[:9]) or move[0], "idea": said, "first": text(d.get("first"), 250), "lines": used, "by": by}


def tonight(night, arms):
    """The moves of this night. With 3 arms: always one near, one far and one old, and other ones every night."""
    if arms >= len(MOVES):
        return MOVES
    return [[m for m in MOVES if m[1] == kind][(night - 1) % sum(m[1] == kind for m in MOVES)] for kind in ("far", "near", "old")]


def starts(mood, ids, rows, bank, how_many, night, near_problem=(), back=None, subject=None):
    """Where the tentacles start. The same night always gives the same places. back = {line: how often you came back to it}, and that goes first."""
    dice = random.Random(night * 7919)
    ids = [i for i in ids if i in rows and rows[i]["state"] == "kept"] or [i for i in ids if i in rows]          # she starts at a line of yours, never at what an AI said
    if near_problem:
        return [i for i in near_problem if i in ids][:how_many] or ids[:how_many]
    subject = subject if any(i in (subject or {}) for i in ids) else None
    if subject:                                               # only your biggest subjects, never a loose line
        ids = [i for i in ids if i in subject]
    seen = {r["line"]: r["times"] for r in bank.all("SELECT * FROM visited")}
    if mood == "follow":
        warm = [r["src"] for r in bank.all("SELECT src, SUM(heat) h FROM trails GROUP BY src ORDER BY h DESC, src")]
        first = [i for i in warm if i in ids][:max(1, how_many // 2)]
    elif mood == "lost":
        first = sorted(ids, key=lambda i: (seen.get(i, 0), rows[i]["day"], i))[:max(1, how_many // 2)]
    else:
        first = []
    rest = [i for i in ids if i not in first]
    dice.shuffle(rest)
    rest.sort(key=lambda i: (seen.get(i, 0), rows[i]["state"] != "kept", -(back or {}).get(i, 0)))          # new places first, your own words before what you saved, and what you came back to most
    if subject:                                               # what's still true first, and then one from every subject in turn
        turn = {}
        order = {i: turn.setdefault(subject[i], []).append(i) or len(turn[subject[i]]) for i in rest}
        rest.sort(key=lambda i: (L11_age.is_old(L11_age.day_of(rows[i])), order[i], subject[i]))
    out, notes = list(first), {bank.origin(rows[i]["file"]) for i in first}
    for again in (False, True):                               # every start in another note, as long as there are enough
        for i in rest:
            if len(out) < how_many and i not in out and (again or bank.origin(rows[i]["file"]) not in notes):
                out.append(i)
                notes.add(bank.origin(rows[i]["file"]))
    return out[:how_many]
