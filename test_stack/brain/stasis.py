"""Probability stasis as a way to choose: is a memory good everywhere, or only once?

  StasisScore = mean(p) / (1 + variance(p))

Every search gives a memory a score p from 0 to 1. High in many searches = stable. High in only one = shaky.
A search that didn't find it has no opinion. That's left out, not counted as 0.
"""
import numpy as np


def score(ps):
    ps = np.asarray(ps, dtype=float)
    return float(ps.mean() / (1 + ps.var())) if len(ps) else 0.0


def opinions(t, h, reranker=False):
    """{memory: [p, p, ...]} for everything found so far."""
    items = list(t.hits)
    out = {i: [] for i in items}
    if not items:
        return out
    for sims in t.sims.values():                         # meaning, moment: these have an opinion about everything
        v = np.array([float(sims[i]) for i in items])
        lo, hi = v.min(), v.max()
        for i, x in zip(items, v):
            out[i].append((x - lo) / (hi - lo) if hi > lo else 1.0)
    for found in t.scores.values():                      # rare words, graph, cabinet: only about what they found
        top = max(found.values(), default=0)
        same = {h.same[i]: s for i, s in found.items()}
        for i in items:
            s = same.get(h.same[i])
            if s is not None and top > 0:
                out[i].append(s / top)
    if reranker:
        for i in items:
            if t.hits[i].judged is not None:
                out[i].append(t.hits[i].judged)
    return out


def merge(t, h):
    """Replaces the rank-based score, before the reranker reads the best 20."""
    for i, ps in opinions(t, h).items():
        t.hits[i].score = score(ps)


def final(t, h):
    """The reranker becomes one opinion among the others, and stasis decides the order."""
    ps = opinions(t, h, reranker=True)
    t.order.sort(key=lambda x: (x.judged is None, -score(ps[x.item])))
