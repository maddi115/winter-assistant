"""Cabinet: localjev's fact drawers, used as a search of its own.

A drawer knows things a search can't: "games.json" holds "i play valorant", so "what games do you play?" can find
Valorant messages that never say the word "game". The facts are only used to FIND your real messages.
Winter's own cabinet code picks the drawer. The drawers are only read.
"""
import re

import numpy as np

NEAR = 0.5            # how close a message must be to a fact
PER_FACT = 4


class Cabinet:
    def __init__(self, system, hippocampus, embedder):
        self.system, self.h, self.embedder = system, hippocampus, embedder
        self.seen = {}

    @property
    def ready(self):
        return self.system is not None and self.system.ready

    def facts(self, question):
        """(drawer name, [short facts]) for the drawer that fits, or ('', [])."""
        hit = self.system.pick(question) if self.ready else None
        if not hit:
            return "", []
        d = hit["drawer"]
        typed = [x.strip() for x in re.split(r"[,;\n]| and ", d["typed"]) if 1 <= len(x.split()) <= 12]
        return d["name"], list(dict.fromkeys([f["fact"] for f in d["facts"]] + typed[:5]))

    def link(self, t):
        name, facts = self.facts(t.clean or t.question)
        if not facts:
            return t
        new = [f for f in facts if f not in self.seen]
        if new:
            self.seen.update(zip(new, self.embedder.encode_docs(new)))
        ok, best, lists = self.h.allowed(t), {}, []
        for f in facts:
            sims = self.h.vectors @ self.seen[f]
            row = [i for i in self.h._top(sims, ok, PER_FACT) if sims[i] >= NEAR]
            lists.append(row)
            for i in row:
                if sims[i] > best.get(i, (0, ""))[0]:
                    best[i] = (float(sims[i]), f)
        # take turns: the best match for each fact first, then the second best for each...
        ranked = [r[n] for n in range(PER_FACT) for r in lists if n < len(r)]
        ranked = self.h._unique(list(dict.fromkeys(ranked)), 12)
        t.scores["cabinet"] = {i: best[i][0] for i in ranked}
        self.h.vote(t, "cabinet", ranked, 1.0, {i: f"{name} drawer: '{best[i][1]}'" for i in ranked})
        return t
