"""E1 - your own search, exactly as you built it: vector + gradient, merged, then your 60/40 ranker.

The code is yours: retrieval/evidence_search.py. This only calls it, and keeps what it found so nothing is searched twice.
"""
from retrieval.evidence_search import EvidenceSearch


def _yours(brain, gradient):
    mine = brain.__dict__.setdefault("own_search", {})
    if gradient not in mine:
        mine[gradient] = EvidenceSearch(brain.h.store, brain.senses.embedder, brain.c.evidence_k)
        if not gradient:                                     # only the truth test does this, to see what gradient is worth
            mine[gradient].gradient = None
    return mine[gradient]


def found(brain, t, gradient=True):
    """Your ranked list for this question: [{"idx", "sem", "grad", "combo", "found_by", "first_person", ...}], best first"""
    if t.only == "note":
        return []
    kept, key = brain.__dict__.setdefault("own_found", {}), (t.clean, t.since, t.until, gradient)
    if key not in kept:
        ok = brain.h.allowed(t)
        other_time = {i for i in range(brain.h.n_messages) if not ok[i]} if t.since is not None else frozenset()
        kept[key] = _yours(brain, gradient).search(t.clean or t.question, other_time)
    return kept[key]


def look(brain, t, off=()):
    t.own = found(brain, t, "gradient" not in off)
    if "60/40" not in off:
        brain.h.vote(t, "60/40", [c["idx"] for c in t.own])
        t.scores["60/40"] = {c["idx"]: max(0.0, c["combo"]) for c in t.own}
        t.top3 = {brain.h.same[c["idx"]] for c in t.own[:3]}
