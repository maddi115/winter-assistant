"""R2 - every version of Winter answers the same questions. The real code runs, not a copy of it.

  main.py     your stack with your evidence transport model
  start.py    your stack with the evidence bar and the pickers
"""
from dataclasses import dataclass, replace

import S2_find
import S3_rank
import S4_bar
import S1_route
from chat import OneAnswer
from engine import Engine
from paths import ROOT
from retrieval.evidence_search import EvidenceSearch
from settings import Settings
from sources import Sources
from stack import E6_pile
from T0_wheel import Wheel
from T5_answer_key import AnswerKey
from test_stack.answer_checker import CheckedTransport
from transport import TransportModel, classify

MAIN, START = "main.py", "start.py"              # main.py = your stack and your transport model. start.py = your stack and the evidence bar
RENAMED = {"old Winter (main.py)": MAIN, "new engine": START}       # how they were called in tests from before v10
ONE_ROUND, VOTES, STASIS, LEARNED, NO_QWEN, OTHER = ("1 round, not 3", "3 votes, not 1", "probability stasis on", "learned points", "without Qwen",
                                                     "the other Qwen")
ONCE, NOTES, WINS = "one source counts once", "your notes too", "past wins shown to Qwen"
JUDGE, ALONE, V7 = "the tiny judge + Qwen", "the tiny judge alone", "without the v8 fixes"
V9 = "without your whole stack"                  # like start.py was in v9: only vector and gradient first, and no 60/40, Hopscotch or stasis
BLIND, UNCHECKED = "evidence not shown to Qwen", "without the self-check"
PARTS = {f"without {x}": Settings(off=(x,)) for x in E6_pile.PARTS}       # one part of your stack switched off


@dataclass(frozen=True)
class Shown:
    rows: tuple                    # the lines she showed
    first: int = None              # the first one she picked, or None for "not sure"
    asked: int = 0                 # how often Qwen was asked
    broke: str = ""                # the loop broke, and why
    bar: int = None                # how full the best bar was, 0 to 10
    sure: float = None             # the tiny judge: how sure it was about the first line, 0 to 1


class Arena:
    """main.py and start.py on the same messages, with the same searches. Your corrections are left out, that would be cheating."""
    def __init__(self, brain, reader, now=None, nowhere=ROOT / "truth-test" / "results" / "no_corrections.json"):
        self.brain, self.reader = brain, reader
        brain.lazy = brain.focus.reranker = reader
        self.search = EvidenceSearch(brain.h.store, brain.senses.embedder, brain.c.evidence_k)
        self.wheel = Wheel(Sources(brain.book, ROOT / "memory"), AnswerKey(nowhere), brain.c, now)

    def main(self, llm):
        """Exactly python main.py. Only the summary she can write under her quotes is off, because only her picks count here."""
        return TransportModel(replace(self.brain.c, synthesis=False), self.search, llm=llm)

    def engine(self, llm, switches=Settings(), notes=False):
        """The questions come from your messages, so your notes stay out. Only one version has them, to see if they get in the way."""
        checked = CheckedTransport(TransportModel(replace(self.brain.c, synthesis=False), self.search, llm=llm))
        return Engine(OneAnswer(checked, self.brain, llm), self.wheel, replace(switches, notes=notes))

    # ---------- answering ----------
    @staticmethod
    def ask_main(model, q):
        before = getattr(model.llm, "asked", 0)
        res = model.answer(q)
        return Shown(tuple(res.used_ids), res.used_ids[0] if res.used_ids else None, getattr(model.llm, "asked", 0) - before)

    @staticmethod
    def ask_engine(engine, q):
        llm = getattr(engine.llm, "llm", None)
        before = getattr(llm, "asked", 0)
        res = engine.answer(q)
        top = engine.fights[-1].winner if engine.fights else None
        return Shown(tuple(res.used_ids), engine.first if res.used_ids else None, getattr(llm, "asked", 0) - before, engine.fell_back,
                     top.points if top else None, _sure(engine))

    # ---------- reading ahead ----------
    def read(self, q, switches=Settings(), notes=False):
        """All 3 rounds, without stopping early. So every line that can come up has been read, and Qwen gets the graphics card later."""
        if classify.question_type(classify.unslang(q)) == "yes_no":       # yes against no: the engine reads both sides itself
            self.ask_engine(self.engine(None, switches, notes), q)
            self.reader.book.keep()
            return []
        b, switches = self.brain, replace(switches, notes=notes)
        t, thrown, called, fights = S2_find.start(b, q, self.wheel.now), {}, [], []
        if t.private:
            return []
        for n in range(1, S2_find.ROUNDS + 1):
            new = called + S2_find.look(b, t, n, switches)
            best = S3_rank.rank(b, t, new, n, self.wheel, thrown, switches)
            fights.append(S4_bar.fight(b, t, best, new, n, fights[-1] if fights else None, switches))
            called = S4_bar.challenge(b, t, fights[-1])
        self.reader.book.keep()
        self.thought = t                                     # the judge practices with what was read
        return fights


def _sure(engine):
    """How sure the judge was about the line she showed first."""
    chance, at = getattr(engine.thought, "chance", None) or {}, engine.first
    return round(chance[at], 4) if at in chance else None


NEVER, READ, BEST = "never found", "read, but not in her best 6", "in her best 6, but not picked"


def where(engine, right):
    """A miss: where did the right line get stuck?"""
    t, h = engine.thought, engine.brain.h
    if t is None:
        return NEVER
    same = {h.same[r] for r in right}
    if engine.fights and any(h.same[x.item] in same for s in engine.fights[-1].stacks for x in s.hits):
        return BEST
    return READ if any(h.same[x.item] in same and x.judged is not None for x in t.hits.values()) else NEVER


def goes_to_her_search(config):
    """Only questions that really end up in her search. A saved fact or a tool answers the others."""
    from core.integrations.memory_injector import Router, Vessels
    router = Router(Vessels())
    return lambda q: S1_route.route(q, config, router).kind == "maddi" and not classify.compare_options(q)
