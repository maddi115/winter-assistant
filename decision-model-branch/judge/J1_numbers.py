"""J1 - the numbers behind each address. Only what the searches and the reranker say, never what the line itself says.

That's on purpose: with the words in here, the judge could learn how the truth test makes its questions, and win without being better.
"""
import numpy as np

from retrieval.gradient import content_terms, stem, tokenize
from S4_bar import logit
from S2_find import SOURCE

NAMES = ("how well it answers", "same meaning", "rare words", "found in 2 ways", "has your words", "the lines around it", "how long it is", "all searches together")


def spread(v):
    """The same numbers, around 0, so every question counts the same."""
    v = np.asarray(v, dtype=float)
    return (v - v.mean()) / (v.std() + 1e-6) if len(v) else v


def around(h, i, sims):
    """How well the messages right before and after it fit the question"""
    row = h.items[i]["row"]
    near = [] if row is None else [j for j, me in h.store.thread(row, 180, 1) if not me]
    return max((float(sims[j]) for j in near), default=float(sims.min()))


def lines(brain, t, notes):
    """Every line she read that could be the answer. Not a question, and not a note if those are out or if you asked about a time."""
    items = brain.h.items
    notes = notes and t.since is None
    return [h for h in t.hits.values() if h.judged is not None and not items[h.item]["text"].strip().endswith("?") and (notes or items[h.item]["kind"] != "note")]


def table(brain, t, hits):
    """One row of numbers for each hit."""
    h, sims = brain.h, t.sims["meaning"]
    if not hits:
        return np.zeros((0, len(NAMES)))
    rare = {h.same[i]: s for i, s in t.scores.get("rare words", {}).items()}
    asked = set(content_terms(t.words))
    words = [[stem(w) for w in tokenize(h.items[x.item]["text"])] for x in hits]
    return np.stack([
        [logit(x.judged) for x in hits],
        spread([sims[x.item] for x in hits]),
        [rare.get(h.same[x.item], 0.0) for x in hits],
        [float(len({SOURCE.get(k, k) for k in x.found}) > 1) for x in hits],
        [len(asked & set(w)) / max(1, len(asked)) for w in words],
        spread([around(h, x.item, np.asarray(sims)) for x in hits]),
        spread([np.log1p(len(w)) for w in words]),
        spread([x.score for x in hits])], axis=1).astype(float)
