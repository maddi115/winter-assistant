"""J2 - the judge: turns the numbers of each address into one %. Together they make 100%, like votes.

It's 8 numbers (settings.json). It only puts lines in order. If there's enough evidence at all, S4 decides that, like before.
"""
import numpy as np

from judge import J1_numbers

START = (1.0,) + (0.0,) * (len(J1_numbers.NAMES) - 1)         # before any practice it does exactly what the reranker says


def chances(weights, numbers):
    if not len(numbers):
        return np.zeros(0)
    s = numbers @ np.asarray(weights, dtype=float)
    p = np.exp(s - s.max())
    return p / p.sum()


def order(brain, t, weights, notes=True):
    """{place: how likely}, for every line that's been read. Empty if something is wrong, then the reranker's order counts."""
    try:
        hits = J1_numbers.lines(brain, t, notes)
        p = chances(weights, J1_numbers.table(brain, t, hits))
    except Exception:                                    # the judge never costs you the answer
        return {}
    return {h.item: float(x) for h, x in zip(hits, p)} if np.isfinite(p).all() else {}
