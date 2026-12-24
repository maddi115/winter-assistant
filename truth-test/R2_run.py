"""R2 - every version of Winter answers the same questions. The real code runs, not a copy of it."""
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
from T0_wheel import Wheel
from T5_answer_key import AnswerKey
from test_stack.answer_checker import CheckedTransport
from transport import TransportModel, classify

OLD, NEW = "old Winter (main.py)", "new engine"
ONE_ROUND, VOTES, STASIS, LEARNED, NO_QWEN, OTHER = ("1 round, not 3", "3 votes, not 1", "probability stasis on", "learned points", "without Qwen",
                                                     "the other Qwen")


@dataclass(frozen=True)
class Shown:
    rows: tuple                    # the lines she showed
    first: int = None              # the first one she picked, or None for "not sure"
    asked: int = 0                 # how often Qwen was asked
    broke: str = ""                # the loop broke, and why
    bar: int = None                # how full the best bar was, 0 to 10


class Arena:
    """Old Winter and the new engine on the same messages, with the same searches. Your corrections are left out, that would be cheating."""
    def __init__(self, brain, reader, now=None, nowhere=ROOT / "truth-test" / "results" / "no_corrections.json"):
        self.brain, self.reader = brain, reader
        brain.lazy = brain.focus.reranker = reader
        self.search = EvidenceSearch(brain.h.store, brain.senses.embedder, brain.c.evidence_k)
        self.wheel = Wheel(Sources(brain.book, ROOT / "memory"), AnswerKey(nowhere), brain.c, now)

    def old(self, llm):
        """Exactly python main.py. Only the summary she can write under her quotes is off, because only her picks count here."""
        return TransportModel(replace(self.brain.c, synthesis=False), self.search, llm=llm)

    def engine(self, llm, switches=Settings()):
        checked = CheckedTransport(TransportModel(replace(self.brain.c, synthesis=False), self.search, llm=llm))
        return Engine(OneAnswer(checked, self.brain, llm), self.wheel, switches)

    # ---------- answering ----------
    @staticmethod
    def ask_old(model, q):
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
                     top.points if top else None)

    # ---------- reading ahead ----------
    def read(self, q, switches=Settings()):
        """All 3 rounds, without stopping early. So every line that can come up has been read, and Qwen gets the graphics card later."""
        b = self.brain
        t, thrown, called, fights = S2_find.start(b, q, self.wheel.now), {}, [], []
        if t.private:
            return []
        for n in range(1, S2_find.ROUNDS + 1):
            new = called + S2_find.look(b, t, n)
            best = S3_rank.rank(b, t, new, n, self.wheel, thrown, switches)
            fights.append(S4_bar.fight(b, t, best, new, n, fights[-1] if fights else None, switches))
            called = S4_bar.challenge(b, t, fights[-1])
        self.reader.book.keep()
        return fights


def goes_to_her_search(config):
    """Only questions that really end up in her search. A saved fact, a tool or a yes / no question goes somewhere else."""
    from core.integrations.memory_injector import Router, Vessels
    router = Router(Vessels())
    return lambda q: (S1_route.route(q, config, router).kind == "maddi" and not classify.compare_options(q)
                      and classify.question_type(classify.unslang(q)) != "yes_no")
