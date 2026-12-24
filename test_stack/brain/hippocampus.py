"""Hippocampus: finds memories from a small clue. Reads Winter's messages and your notes together.

Three ways to find something, merged by rank:
  meaning      the words mean the same
  moment       the messages right around it mean the same ("yeah same" is found by what came before it)
  rare words   it has the same unusual words
"""
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from retrieval.gradient import GradientProximitySearch, tokenize
from test_stack.brain import thalamus
from test_stack.brain.thought import Hit

RRF = 60


def to_secs(ts: str, date: str = "") -> int:
    for v, f in ((ts, "%Y-%m-%d %H:%M:%S"), (date, "%Y-%m-%d")):
        try:
            return int(datetime.strptime(str(v), f).replace(tzinfo=timezone.utc).timestamp())
        except ValueError:
            continue
    return -1


def moment(store, i, before=2, after=1):
    """(messages just before, messages just after) in the same chat, within 3 minutes."""
    line = store.thread(i, 180, max(before, after))
    at = next((n for n, (_, me) in enumerate(line) if me), None)
    if at is None:
        return [], []
    return ([store.rows[j]["text"] for j, _ in line[max(0, at - before):at]],
            [store.rows[j]["text"] for j, _ in line[at + 1:at + 1 + after]])


def moment_text(store, i):
    b, a = moment(store, i)
    return " / ".join(b + [store.rows[i]["text"]] + a)


class Hippocampus:
    def __init__(self, store, addresses, notes=None, keys=None):
        """store = Winter's messages, addresses = {message number: address},
        notes = {"rows": [...], "vectors": array}, keys = one vector per message (the moment around it)."""
        self.store = store
        self.items = []
        for i, r in enumerate(store.rows):
            self.items.append({"kind": "message", "addr": addresses.get(int(r["id"]), ""), "text": r["text"],
                               "secs": to_secs(r.get("ts"), r.get("date")), "row": i, "id": int(r["id"])})
        self.n_messages = len(self.items)
        vecs = store.vectors
        self.key_vectors = keys if keys is not None else vecs
        self.has_keys = keys is not None
        if notes and notes["rows"]:
            for r in notes["rows"]:
                self.items.append({"kind": "note", "addr": r["addr"], "text": r["text"], "secs": r["secs"], "row": None,
                                   "id": None, "heading": r["heading"]})
            nv = np.asarray(notes["vectors"], dtype=np.float32)
            vecs = np.vstack([vecs, nv]) if len(vecs) else nv
            self.key_vectors = np.vstack([self.key_vectors, nv]) if self.n_messages else nv
        self.vectors = vecs
        self.secs = np.array([x["secs"] for x in self.items])
        self.is_note = np.array([x["kind"] == "note" for x in self.items])
        self.words = GradientProximitySearch([x["text"] for x in self.items])
        self.by_addr = {x["addr"]: i for i, x in enumerate(self.items) if x["addr"]}
        self.by_id = {x["id"]: i for i, x in enumerate(self.items) if x["id"] is not None}
        self.same = [" ".join(tokenize(x["text"])) for x in self.items]
        self.rare_cache = {}

    def allowed(self, t):
        ok = np.ones(len(self.items), dtype=bool)
        if t.since is not None:
            ok &= (self.secs >= t.since) & (self.secs < t.until)
        if t.only:
            ok &= self.is_note if t.only == "note" else ~self.is_note
        return ok

    def _top(self, sims, ok, k):
        sims = np.where(ok, sims, -9.0)
        order = np.argsort(-sims, kind="stable")[:k * 3]
        return self._unique([int(i) for i in order if sims[i] > -9.0], k)

    def _unique(self, order, k):
        """The same words said twice count once."""
        seen, out = set(), []
        for i in order:
            if self.same[i] not in seen:
                seen.add(self.same[i])
                out.append(i)
        return out[:k]

    def _rare(self, words, ok, k):
        if words not in self.rare_cache:
            self.rare_cache[words] = dict(self.words.search(words, 400)) if words else {}
        return self._unique([i for i in self.rare_cache[words] if ok[i]], k)

    def recall(self, t, k=30):
        ok = self.allowed(t)
        if t.since is not None and not ok.any():             # "in july": the last july you said something in
            t.since, t.until, _ = thalamus.last_time((t.since, t.until, t.time_words), lambda a, b: bool(((self.secs >= a) & (self.secs < b)).any()))
            ok = self.allowed(t)
        if t.since is not None and not ok.any():
            t.flag(f"nothing from '{t.time_words}', so I searched everything")
            t.since = t.until = None
            ok = self.allowed(t)
        if t.only and not ok.any():
            t.flag("no notes are set up yet" if t.only == "note" else "no messages found")
            t.only = ""
            ok = self.allowed(t)
        t.sims["meaning"] = self.vectors @ t.vector
        t.by_meaning = self._top(t.sims["meaning"], ok, k)
        self.vote(t, "meaning", t.by_meaning)
        if t.on("context keys") and self.has_keys:
            t.sims["moment"] = self.key_vectors @ t.vector
            self.vote(t, "moment", self._top(t.sims["moment"], ok, k))
        if t.on("rare words"):
            found = self._rare(t.words, ok, k)
            t.scores["rare words"] = {i: self.rare_cache[t.words][i] for i in found}
            self.vote(t, "rare words", found)
        return t

    def vote(self, t, how, ranked, weight=1.0, why=None):
        """Merge one ranked list in. Being found in more ways = a higher score."""
        for rank, i in enumerate(ranked, 1):
            h = t.hits.get(i)
            if h is None:
                twin = next((x for x in t.hits if self.same[x] == self.same[i]), None)
                h = t.hits[twin] if twin is not None else t.hits.setdefault(i, Hit(i, self.items[i]["addr"]))
            if how not in h.found:
                h.found[how] = rank
                h.score += weight / (RRF + rank)
            if why and why.get(i) and not h.why and h.item == i:
                h.why = why[i]

    def vote_links(self, t, how, starts, near, weight, why):
        """Memories linked FROM the best ones get a vote. The ones we started from get at least as much,
        otherwise the best matches would be pushed down by their own neighbours."""
        for rank, h in enumerate(starts, 1):
            h.score += weight / (RRF + rank)
        self.vote(t, how, near, weight, why)

    def ranked(self, t):
        return sorted(t.hits.values(), key=lambda h: (-h.score, h.item))


# ---------- the moment vectors, saved once by setup_brain.py ----------
def save_keys(folder: Path, vectors, store, model):
    folder.mkdir(parents=True, exist_ok=True)
    np.save(folder / "moments.npy", np.asarray(vectors, dtype=np.float32))
    (folder / "moments.json").write_text(json.dumps({"model": model, "ids": [int(r["id"]) for r in store.rows]}))


def load_keys(folder: Path, store, model):
    """The saved vectors, only if they still match Winter's messages exactly. Otherwise None."""
    try:
        meta = json.loads((folder / "moments.json").read_text())
        if meta["model"] == model and meta["ids"] == [int(r["id"]) for r in store.rows]:
            v = np.load(folder / "moments.npy")
            if v.shape == store.vectors.shape:
                return v
    except (OSError, ValueError, KeyError):
        pass
    return None
