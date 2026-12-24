"""Puts it together: Winter answers -> the brain looks too -> the same checks on both -> compare -> ONE answer.

It wraps the checked Winter from v2, the same way that one wraps Winter. If the brain breaks, Winter's own answer
is used, so this can never leave you with nothing.
"""
import time
from dataclasses import dataclass, field, replace

from core import colors
from test_stack.brain import basal_ganglia, motor, thalamus, votes
from test_stack.brain.brainstem import STAGES as BRAIN_STAGES
from test_stack.joined.checks import Result, check
from test_stack.joined.compare import BRAIN, NOTHING, WINTER, compare
from transport import classify, templates
from transport.packer import pack


STAGES = BRAIN_STAGES + ["vote", "compare"]


@dataclass
class Report:
    who: str = WINTER
    why: str = ""
    used: list = field(default_factory=list)
    notes: list = field(default_factory=list)              # good finds in your notes: [(address, text)]
    dropped: int = 0
    voted: bool = False
    secs: float = 0.0                                      # the brain's part only
    where: str = ""                                        # what the reranker ran on
    problem: str = ""


class Counted:
    """The LLM, counting how often it was asked, so the screen never claims a vote that didn't happen."""
    def __init__(self, llm):
        self.llm, self.calls = llm, 0

    def chat_json(self, *a, **k):
        self.calls += 1
        return self.llm.chat_json(*a, **k)


class OneAnswer:
    always_look = False                                    # True in the test, which compares every question

    def __init__(self, checked, brain, llm=None, make_bar=None):
        self.inner, self.brain = checked, brain            # checked = v2's CheckedTransport
        self.llm = llm if llm is not None else getattr(checked, "llm", None)
        self.last = None                                   # the report for the last answer
        self.make_bar, self.bar = make_bar, None           # the pink bar, or None for silent

    def __getattr__(self, name):                           # everything else is Winter's own
        return getattr(self.inner, name)

    # ---------- the flow ----------
    def answer(self, question, exclude=frozenset(), tone_source=None):
        res = self.inner.answer(question, exclude, tone_source=tone_source)
        self.last = None
        # "anything else?", "X or Y?" and private topics stay Winter's. So does small talk.
        if exclude or res.route == "private" or res.debug.get("qtype") == "compare" \
                or not thalamus.wants_memory(question, self.brain.c.persona_name, self.brain.c.owner_handles):
            return res
        t0 = time.time()
        try:
            if self.make_bar is None:
                res, report = self._join(question, res)
            else:
                with self.make_bar() as self.bar:
                    res, report = self._join(question, res)
                    self.bar.finish(keep=False)
        except Exception as e:
            report = Report(why="the brain hit an error, so this is Winter's own", problem=str(e)[:80] or type(e).__name__)
        self.bar = None
        report.secs = time.time() - t0
        self.last = report
        return res

    def _join(self, question, res):
        rows, c = self.brain.h.store.rows, self.brain.c
        yes_no, said = res.debug.get("qtype") == "yes_no", not res.route.startswith("idk")
        newer = self._newer(question) if yes_no else []
        if yes_no and said and not self.always_look:       # a good yes / no stays hers, so the brain can rest
            hers = [check(self._winters(i), question, rows, self.brain.book, c.private_topics, newer)
                    for i in res.used_ids if 0 <= i < len(rows)]
            if any(r.ok for r in hers):
                return res, Report(WINTER, "a yes / no her own rules can prove", used=hers, dropped=sum(not r.ok for r in hers))
        thought, voted = self.look(question)
        if thought.private:
            return replace(res, text=templates.pick("PRIVATE", res.debug.get("tone", "neutral")), display="",
                           route="private", used_ids=[]), Report(why="that's private")
        self._stage("compare", "checking both")
        winter = [self._winters(i) for i in res.used_ids if 0 <= i < len(rows)] if said else []
        brain, notes = self._brains(thought)
        self._match(thought, winter)
        for r in winter + brain:
            check(r, question, rows, self.brain.book, c.private_topics, newer)
        who, why = compare(winter, brain, yes_no, said)
        report = Report(who, why, notes=notes, voted=voted, dropped=sum(not r.ok for r in winter + brain),
                        where=str(getattr(self.brain.focus.reranker, "device", "")))
        if who == WINTER:
            report.used = winter
            return res, report
        tone = res.debug.get("tone", "neutral")
        if who == NOTHING:
            if not said:
                return res, report
            return replace(res, text=templates.pick("IDK", tone), display="", route="idk_joined", used_ids=[]), report
        good = [r for r in brain if r.ok][:3]
        vessels = pack([dict(rows[r.row], idx=r.row) for r in good], classify.unslang(question), 3)
        report.used = good
        new = self.inner.inner._finish(templates.pick("MENTIONED" if yes_no else "FOUND", tone), vessels,
                                       res.debug.get("qtype", "factual"), False, "brain", dict(res.debug))
        return new, report

    # ---------- the pieces ----------
    def _stage(self, name, note=""):
        if self.bar is not None:
            self.bar.stage(name, note)

    def look(self, question):
        """The brain's own search, with Winter's 3-vote picker. (thought, did it vote?)"""
        t = self.brain.think(question, bar=self.bar, speak=False)
        if t.private:
            return t, False
        voted = False
        if "3 votes" in t.add and self.llm is not None and t.order:
            self._stage("vote", "3 votes")
            llm = Counted(self.llm)                        # one clear winner = no vote needed
            votes.decide(t, self.brain.h, llm, self.brain.c)
            voted = llm.calls > 0 and votes.SILENT not in t.flags
            basal_ganglia.pick(t, self.brain.h)
        return t, voted

    def _winters(self, row):
        x = self.brain.h.items[row]                        # Winter's messages come first in the brain, in the same order
        return Result(row, x["text"], x["addr"], ["Winter"])

    def _brains(self, t):
        out, notes = [], []
        for hit in t.shown:
            x = self.brain.h.items[hit.item]
            if x["kind"] == "message":
                out.append(Result(x["row"], x["text"], x["addr"], list(hit.found), hit.judged))
            else:
                notes.append((x["addr"], x["text"]))
        return out, notes

    def _match(self, t, results):
        """The reranker reads Winter's quotes too, so both sides are scored by the same reader."""
        r = self.brain.focus.reranker
        if r is None or not results:
            return
        for x, s in zip(results, r.scores(t.clean or t.question, [self.brain._describe(x.row) for x in results])):
            x.match = s

    def _newer(self, question):
        from test_stack.answer_checker import ask_about
        ask = ask_about(question)
        return self.inner.scan(ask) if ask["verbs"] and ask["subject"] else []

    # ---------- what you see ----------
    def block(self):
        """A few dim lines under the answer: whose answer it is, why, and where every quote lives."""
        r = self.last
        if r is None:
            return ""
        facts = [f"{r.secs:.1f}s", "3 votes" if r.voted else "no vote"] + ([f"reranker on {r.where}"] if r.where else [])
        out = [f"\n🧠 {motor.pink(f' used: {r.who} ')} " + colors.dim(" · ".join([r.why] + facts))]
        for n, x in enumerate(r.used, 1):
            bits = [motor.where(self.brain.book, x.addr), "found by " + " + ".join(x.found)] \
                + ([f"match {x.match:.2f}"] if x.match is not None else [])
            out.append(f"   [{n}] {motor.pink(' ' + (x.addr or 'no address') + ' ')} " + colors.dim(" · ".join(bits)))
        if r.used:
            passed = [k for k in r.used[0].checks if all(x.checks.get(k, True) for x in r.used)]
            out.append("   " + colors.dim("  ".join(f"✓ {k}" for k in passed)
                                          + (f"   ({r.dropped} thrown out)" if r.dropped else "")))
        for addr, text in r.notes[:2]:
            out.append(f"   📝 {motor.pink(' ' + addr + ' ')} {colors.dim(motor.short(text, 80))}")
        if r.problem:
            out.append("   " + colors.dim(r.problem))
        if r.used and r.used[0].addr:
            out.append("   " + colors.dim(f"type: read {r.used[0].addr}"))
        return "\n".join(out)
