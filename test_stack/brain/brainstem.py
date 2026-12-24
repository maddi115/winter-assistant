"""Brainstem: wakes the parts up and passes the thought along. If a part is missing, the rest still work."""
import json

import numpy as np

from test_stack.brain import (DATA, amygdala, basal_ganglia, callosum, cingulate, hypothalamus, language, motor, prefrontal,
                              stasis, thalamus, votes)
from test_stack.brain.cabinet import Cabinet
from test_stack.brain.hippocampus import Hippocampus, load_keys, moment
from test_stack.brain.sensory import Senses
from test_stack.brain.temporal_lobe import TemporalLobe
from test_stack.brain.thought import Thought

STAGES = ["spark", "spread", "agree", "filter", "read"]


def load_notes(folder):
    """Your note pieces, from their own LanceDB table."""
    import lancedb
    from storage.evidence_store import has_table
    if not (folder / "notes_db").exists():
        return None
    db = lancedb.connect(str(folder / "notes_db"))
    if not has_table(db, "notes"):
        return None
    df = db.open_table("notes").to_pandas()
    return {"rows": df.drop(columns=["vector"]).to_dict("records"),
            "vectors": np.stack(df["vector"].to_numpy()).astype(np.float32)} if len(df) else None


class LazyReranker:
    """Loads the reranker the first time it's needed. Missing = the brain works without it."""
    def __init__(self):
        self.real, self.problem = None, ""

    def get(self):
        if self.real is None and not self.problem:
            try:
                self.real = prefrontal.Reranker()
            except Exception as e:
                self.problem = str(e).split("\n")[0][:80] or type(e).__name__
        return self.real


class Brain:
    def __init__(self, config, store, embedder, walker=None, llm=None, reranker=None, folder=DATA):
        self.c, self.llm = config, llm
        self.book = callosum.AddressBook(folder / "addresses.db")
        self.h = Hippocampus(store, self.book.by_message(), load_notes(folder),
                             load_keys(folder, store, config.embedding_model))
        self.senses = Senses(embedder)
        self.cabinet = Cabinet(self._drawers(embedder), self.h, embedder)
        self.keep = self._kept(folder)                        # the extras that won the last test
        self.graph = TemporalLobe(walker, self.h)
        self.lazy = reranker if reranker is not None else LazyReranker()
        self.focus = prefrontal.Prefrontal(self.h, None, config.stability_min, config.confidence_min, self._describe)

    def _drawers(self, embedder):
        try:
            from retrieval.cabinet_system import CabinetSystem
            return CabinetSystem.from_config(self.c, embedder)
        except Exception:
            return None

    @staticmethod
    def _kept(folder):
        try:
            return set(json.loads((folder / "keep.json").read_text()))
        except (OSError, ValueError):
            return set()

    def _describe(self, i):
        """What the reranker reads: the memory, plus what was said just before it."""
        x = self.h.items[i]
        if x["kind"] == "note":
            return f"{x['heading']}\n{x['text']}" if x.get("heading") else x["text"]
        before, _ = moment(self.h.store, x["row"], 1, 0)
        return f"{x['text']}\n(said just before: {before[-1]})" if before else x["text"]

    @property
    def ready(self):
        return bool(self.h.items) and any(x["addr"] for x in self.h.items)

    def status(self):
        with_file = sum(1 for x in self.h.items if x["addr"] and callosum.parse(x["addr"])[0])
        return (f"{with_file} memories with a file and line · {int(self.h.is_note.sum())} note pieces · "
                f"moments {'✓' if self.h.has_keys else '✗'} · graph {'✓' if self.graph.ready else '✗'} · "
                f"cabinet {'✓' if self.cabinet.ready else '✗'}"
                + (" (old: rebuild it with python tools/graph_build.py)" if self.graph.old else ""))

    def think(self, question, off=(), bar=None, speak=True, now=None, add=None) -> Thought:
        t = Thought(question, set(off), set(self.keep if add is None else add))
        stage = bar.stage if bar else (lambda *a: None)

        def part(name, step):
            t.trace.append(name)
            stage(step, name)

        part("thalamus", "spark")
        thalamus.route(t, now)
        part("amygdala", "spark")
        amygdala.feel(t, self.c.private_topics)
        if t.private:
            return t
        part("sensory", "spark")
        self.senses.sense(t)
        part("hippocampus", "spark")
        self.h.recall(t)
        part("temporal lobe", "spread")
        self.graph.link(t)
        if t.on("note links"):
            part("callosum", "spread")
            self._note_links(t)
        if "cabinet" in t.add:
            part("cabinet", "spread")
            self.cabinet.link(t)
        part("cingulate", "agree")
        cingulate.compare(t, self.h, self.graph.ready)
        if "stasis merge" in t.add:
            stasis.merge(t, self.h)

        part("prefrontal", "filter")
        self._focus(t)
        if not t.sure and self.focus.reranker is not None and t.on("reranker"):
            part("hippocampus", "filter")                     # back to look once more, wider. Only once.
            t.flag("looked twice")
            if t.since is not None:
                t.flag(f"nothing good from '{t.time_words}', so I searched everything")
                t.since = t.until = None
            wider = Thought(question, t.off, t.add, clean=t.clean, words=t.words, only=t.only, vector=t.vector)
            self.h.recall(wider, 90)
            t.sims.update(wider.sims)
            for name, found in wider.scores.items():
                t.scores[name] = {**found, **t.scores.get(name, {})}
            for i, hit in wider.hits.items():
                t.hits.setdefault(i, hit)
            if "stasis merge" in t.add:
                stasis.merge(t, self.h)
            part("prefrontal", "filter")
            self._focus(t)

        if "stasis final" in t.add:
            stasis.final(t, self.h)
        if speak and "3 votes" in t.add and self.llm is not None:
            part("votes", "filter")
            votes.decide(t, self.h, self.llm, self.c)

        part("basal ganglia", "filter")
        basal_ganglia.pick(t, self.h)
        if speak and self.llm is not None and t.path == "hard":
            part("language", "read")
            language.speak(t, self.llm, self.h, hypothalamus.Budget(), self.c.persona_name)
        part("motor", "read")
        t.opposite = self.graph.opposites(t, t.shown)
        return t

    def _focus(self, t):
        if t.on("reranker"):
            r = self.lazy.get() if hasattr(self.lazy, "get") else self.lazy
            if r is None:
                t.flag("the reranker isn't downloaded yet")
            self.focus.reranker = r
        self.focus.focus(t)

    _links = None

    def _note_links(self, t):
        """Notes and messages that share rare words pull each other up."""
        if self._links is None:
            self._links = self.book.links()
        if not self._links:
            return
        ok, near, why = self.h.allowed(t), [], {}
        starts = self.h.ranked(t)[:5]
        for hit in starts:
            for addr, words in self._links.get(hit.addr, []):
                i = self.h.by_addr.get(addr)
                if i is not None and ok[i] and i not in why:
                    near.append(i)
                    why[i] = f"shares '{words}' with {hit.addr}"
        if near:
            self.h.vote_links(t, "note link", starts, near[:10], 0.5, why)

    def block(self, t):
        return motor.show(t, self.h, self.book)

    def read(self, addr):
        return motor.read(addr, self.book, self.h, lambda x: amygdala.private(x, self.c.private_topics))
