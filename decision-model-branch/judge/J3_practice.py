"""J3 - practice. The judge learns from the questions of the truth test, where the right line is known. A second or less, no AI.

Every question in the test is judged by numbers that never saw it: learned on one half, checked on the other, then swapped.
It holds on to the reranker's order, and only moves away from it as far as your messages say.
"""
import numpy as np

import R1_make as make
from judge import J1_numbers, J2_judge

HOLD, LEAST = 3.0, 15                                   # how strongly it holds on, and how many good questions it needs


def sample(brain, t, right):
    """(numbers, was it right?) for every line she read for one question. None if the right line wasn't there: nothing to learn from that."""
    hits = J1_numbers.lines(brain, t, notes=False)        # the questions are about your messages
    same = {brain.h.same[r] for r in right}
    y = np.array([brain.h.same[h.item] in same for h in hits])
    return (J1_numbers.table(brain, t, hits), y) if y.any() and not y.all() else None


def fit(samples, hold=HOLD, steps=80):
    start = np.array(J2_judge.START)
    w = start.copy()
    for _ in range(steps):
        slope, curve = hold * (w - start), hold * np.eye(len(w))
        for x, y in samples:
            p = J2_judge.chances(w, x)
            q = np.where(y, p, 0) + 1e-12 * y
            q /= q.sum()
            slope += x.T @ (p - q)
            curve += (x * p[:, None]).T @ x - np.outer(x.T @ p, x.T @ p)
        step = np.linalg.solve(curve, slope)
        w = w - step
        if np.abs(step).max() < 1e-6:
            break
    return tuple(float(v) for v in w)


def learn(cases, samples):
    good = [samples[c.q] for c in cases if samples.get(c.q) is not None]
    return fit(good) if len(good) >= LEAST else ()


def halves(cases, samples):
    """{side: numbers learned from the OTHER side}, or {} if there's too little"""
    out = {s: learn([c for c in cases if make.side(c) != s], samples) for s in (0, 1)}
    return out if all(out.values()) else {}
