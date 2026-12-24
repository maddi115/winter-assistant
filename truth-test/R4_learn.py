"""R4 - learns what each piece of evidence is worth. Simple math on the processor, no graphics card, a few seconds.

It starts at my first guesses and only moves as far as your messages say. It never looks at the words of a line, only at what
the searches, the dates and the graph said about it.

How it's checked: learn on one half of the questions, check on the other half, then swap. So every question is checked
with numbers that never saw it. The numbers Winter gets in the end are learned from all of them.
"""
import numpy as np

import R1_make as make
from S4_bar import as_learned
from settings import EVIDENCE, START

# my guesses, on the scale the math uses (2.5 points on the bar are about 1 here)
GUESS = (-1.0, 0.5, 0.8, 0.4, 0.8, -0.8, 0.0)
HOLD = 3.0                         # how strongly it holds on to a guess: like 3 questions that say so


def samples(case, fights):
    """[(evidence, was it right?, weight)] for every stack in every round of one question. Every question counts the same."""
    out = []
    for f in fights:
        for s in f.stacks:
            out.append((as_learned(s.evidence), float(s.top.item in case.right), 1 / len(f.stacks) / len(fights)))
    return out


def fit(data, start=GUESS, hold=HOLD, steps=60):
    """The numbers that would have been right most often. (Logistic regression, pulled toward the start.)"""
    x = np.array([[1.0, *e] for e, _, _ in data])
    y, weight = np.array([r for _, r, _ in data]), np.array([w for *_, w in data])
    start = np.array(start, dtype=float)
    w = start.copy()
    for _ in range(steps):
        p = 1 / (1 + np.exp(-np.clip(x @ w, -30, 30)))
        slope = x.T @ (weight * (p - y)) + hold * (w - start)
        curve = (x * (weight * p * (1 - p))[:, None]).T @ x + hold * np.eye(len(w))
        step = np.linalg.solve(curve, slope)
        w -= step
        if np.abs(step).max() < 1e-8:
            break
    return tuple(float(v) for v in w)


def learn(cases, fights):
    """fights = {question: its 3 rounds}. () if there's too little to learn from."""
    data = [x for c in cases for x in samples(c, fights[c.q])]
    good = sum(any(s.top.item in c.right for f in fights[c.q] for s in f.stacks) for c in cases)
    return fit(data) if good >= 15 and any(c.kind == make.NEVER for c in cases) else ()


def halves(cases, fights):
    """{side: numbers learned from the OTHER side}, or {} if one half has too little to learn from"""
    out = {s: learn([c for c in cases if make.side(c) != s], fights) for s in (0, 1)}
    return out if all(out.values()) else {}


def explain(learned):
    """What each piece of evidence is worth now, in points on the bar, next to what I guessed."""
    # near the middle of the bar, 1 on the math's scale is about 2.5 points. "how well it answers" runs over the whole scale, so that one is shown from 0.5 to 0.9
    out = []
    for name, was, now in zip((START, *EVIDENCE), GUESS, learned):
        if name != START:
            size = 2.5 * (2.2 if name == EVIDENCE[0] else 1)
            out.append((name, size * was, size * now))
    return out


# ---------------------------------------------------------------- the lines you marked yourself
def your_marks(rows, judged, key, questions):
    """{question: ({rows you said are right}, {rows you said are wrong})}. These are the only marks a person made, so they get the last word."""
    out = {}
    for q in questions:
        yes, no = set(), set()
        for i, r in enumerate(rows):
            said = judged.get(q, r["text"])
            if said is not None:
                (yes if said else no).add(i)
        if yes and no:
            out[q] = (yes, no)
    words = lambda t: " ".join(t.split()).lower()
    for e in key.data.values():
        yes, no = ({words(w) for _, w in e[k]} for k in ("right", "wrong"))
        good, bad = {i for i, r in enumerate(rows) if words(r["text"]) in yes}, {i for i, r in enumerate(rows) if words(r["text"]) in no}
        if good and bad:
            out[e["question"]] = (good, bad)
    return out


def agrees(marks, fights):
    """(pairs where your right line has the fuller bar, all pairs). Two equal bars count as half."""
    score = pairs = 0
    for q, (yes, no) in marks.items():
        if not fights.get(q):
            continue
        bar = {x.item: s.trust if s.chance is not None else s.points / 10 for s in fights[q][-1].stacks for x in s.hits}
        for a in yes:
            for b in no:
                if a in bar or b in bar:                     # at least one of them came up
                    pairs += 1
                    score += 1.0 if bar.get(a, 0) > bar.get(b, 0) else 0.5 if bar.get(a, 0) == bar.get(b, 0) else 0.0
    return score, pairs
