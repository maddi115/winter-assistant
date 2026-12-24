"""Temporal lobe: follows the links in Winter's graph. No AI. The graph is only read.

Two walks, for two different jobs:
  from the QUESTION's words   what does the graph find by itself? (used to see if both databases agree)
  from what was FOUND         what is connected to it? (finds things that use different words)
"""
import numpy as np

from graph_memory.graph_router import WEAK, plan

STEPS, JUMP_BACK = 20, 0.35
KEEP = 250                 # tune-up: only the strongest places stay lit after each step
FADE = 0.01                # tune-up: a link across 70 days carries about half
FADE_MIN = 0.2


class TemporalLobe:
    def __init__(self, walker, hippocampus):
        self.w = walker
        self.h = hippocampus
        self.ready = walker is not None and walker.ready
        self.old = False
        if not self.ready:
            return
        w = walker
        self.m0 = w.off["Message"]
        self.items, wrong = [], 0                                    # graph message -> memory
        for m in w.msgs:
            i = hippocampus.by_id.get(int(m["id"]))
            if i is not None and hippocampus.items[i]["text"].strip() != str(m["text"]).strip():
                i, wrong = None, wrong + 1                           # same number, other words: the graph is old
            self.items.append(i)
        self.old = wrong > 0.01 * max(1, len(w.msgs))
        self.place = {i: n for n, i in enumerate(self.items) if i is not None}
        when = np.full(w.n, -1.0)
        for name, rows, key in (("Fact", w.facts, "said_at"), ("Message", w.msgs, "said_at"), ("Session", w.sessions, "started")):
            for n, r in enumerate(rows):
                when[w.off[name] + n] = r[key]
        a, b = when[w.src], when[w.dst]
        days = np.where((a > 0) & (b > 0), np.abs(a - b) / 86400, 0.0)
        self.tuned = w.w * np.maximum(np.exp(-FADE * days), FADE_MIN)
        self.facts_of = {}
        for f, msgs in w.fact_msgs.items():
            for m in msgs:
                self.facts_of.setdefault(m, set()).add(f)

    def spread(self, seeds, tuned=True):
        w, s = self.w, np.zeros(self.w.n)
        for node, weight in seeds.items():
            s[node] += weight
        if s.sum() <= 0:
            return s
        s /= s.sum()
        power, r = (self.tuned if tuned else w.w), s.copy()
        for _ in range(STEPS):
            nxt = np.bincount(w.dst, weights=r[w.src] * power, minlength=w.n) if len(power) else np.zeros(w.n)
            r = JUMP_BACK * s + (1 - JUMP_BACK) * nxt
            if tuned and w.n > KEEP:
                r[r < np.partition(r, -KEEP)[-KEEP]] = 0.0
        return r

    def _memories(self, score, ok, skip=(), k=15):
        part = score[self.m0:self.m0 + len(self.items)]
        skip = {self.h.same[i] for i in skip}
        order = np.argsort(-part, kind="stable")
        out = []
        for n in order[:400]:
            i = self.items[n]
            if part[n] <= 0:
                break
            if i is not None and ok[i] and self.h.same[i] not in skip:
                out.append(i)
        return self.h._unique(out, k)

    def alone(self, t, ok):
        """What the graph finds from the question's words, without any help from the vector search."""
        w = self.w
        p = plan(t.words or t.clean)
        things, T = w.at["Thing"], w.off["Thing"]
        seeds = {T + things[a]: (0.3 if a in WEAK else 1.0) / max(1, w.things[things[a]]["df"]) ** 0.5
                 for a in p["anchors"] if a in things}
        for c in w.match_channels(p["words"]):
            for x in (x for x in w.sessions if x["channel"] == c):
                seeds[w.off["Session"] + w.at["Session"][x["id"]]] = 0.1
        if not seeds:
            return []
        power = self.spread(seeds, t.on("graph tune-up"))
        found = self._memories(power, ok)
        t.scores["graph"] = {i: float(power[self.m0 + self.place[i]]) for i in found}
        return found

    def why(self, a, b):
        """How memory b is connected to memory a, in plain words."""
        ma, mb = self.h.items[a]["id"], self.h.items[b]["id"]
        fa, fb = self.facts_of.get(ma, set()), self.facts_of.get(mb, set())
        for f in fa:
            if any(o in fb for o, _ in self.w.later.get(f, [])):
                return "said earlier"
            if any(o in fb for o, _ in self.w.earlier.get(f, [])):
                return "said later"
            if fb & set(self.w.opposite.get(f, [])):
                return "opposite feeling"
        shared = self.w.msg_things.get(ma, set()) & self.w.msg_things.get(mb, set())
        if self.w.msg_session.get(ma) and self.w.msg_session.get(ma) == self.w.msg_session.get(mb):
            return "same chat session"
        if shared:
            return "also about " + min(shared, key=lambda x: self.w.things[self.w.at["Thing"][x]]["df"])
        return "a few links away"

    def link(self, t):
        if not self.ready:
            return t
        ok = self.h.allowed(t)
        t.by_graph = self.alone(t, ok)
        if not t.on("graph vote"):
            t.scores.pop("graph", None)
            return t
        self.h.vote(t, "graph", t.by_graph)
        start = [h for h in self.h.ranked(t) if h.item in self.place][:3]
        seeds = {self.m0 + self.place[h.item]: h.score for h in start}
        if seeds:
            skip = {h.item for h in start}
            near = self._memories(self.spread(seeds, t.on("graph tune-up")), ok, skip, 10)
            why = {i: f"{self.why(start[0].item, i)}, from {start[0].addr or 'the top one'}" for i in near}
            self.h.vote_links(t, "links", start, near, 0.7, why)
        return t

    def opposites(self, t, hits):
        """Pairs among what we found, or one step away, where you said opposite things."""
        if not self.ready:
            return []
        out = []
        for h in hits:
            m = self.h.items[h.item]["id"]
            for f in self.facts_of.get(m, ()):
                for o in self.w.opposite.get(f, []):
                    for om in self.w.fact_msgs.get(o, []):
                        j = self.h.by_id.get(int(om))
                        if j is not None and self.h.items[j]["addr"]:
                            pair = tuple(sorted((h.addr, self.h.items[j]["addr"])))
                            if pair not in out:
                                out.append(pair)
        return out[:2]
