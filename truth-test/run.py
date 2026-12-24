#!/usr/bin/env python
"""The truth test: main.py against start.py, on questions made from your own messages. Qwen doesn't judge anything.

  main.py    your stack with your evidence transport model
  start.py   your stack with the evidence bar and the pickers

  python truth-test/run.py                      the test. Ctrl+C any time: run it again and it goes on where it was
  python truth-test/run.py --all                also the small switches (votes, rounds, learned points, the tiny judge). Slower. The night does this one
  python truth-test/run.py --show               only shows the questions and their right answers
  python truth-test/run.py --marks "1a 4b"      the same run again, with the marks from the blind sheet (R5_sheet.py)
  python truth-test/run.py --online             also tests the online picker you put a key in for. Your chat lines go there, a few cents at most
  python truth-test/run.py --undo               puts the switches back to how they were before the last test

Only what clearly helps gets switched on (decision-model-branch/settings.json). Winter's own files and your messages are only read.
"""
import argparse
import contextlib
import io
import json
import os
import sys
import time
from dataclasses import replace
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "decision-model-branch"))
import paths                                                 # first: it makes everything else findable
from paths import ROOT

sys.path.insert(0, str(HERE))
import R1_make as make
import R2_run
import R3_score as score
import R4_learn as learn
import R5_sheet as blind
import R6_ask
from picker import P1_choose
from judge import J3_practice
import settings
import words
from marks import Pick
from core import colors
from pink import Pink, bar as pink_bar
from tui.live import Live
from R2_run import ALONE, BLIND, V7, V9, JUDGE, LEARNED, START, NO_QWEN, NOTES, MAIN, ONCE, ONE_ROUND, PARTS, STASIS, UNCHECKED, VOTES, WINS
from saved import Asked, Book, Reader, Stopped, remember_vectors
from settings import Settings
from test_stack.brain import motor

RESULTS = HERE / "results"
BEFORE = "settings_before.json"
STAGES = ["make", "read", "parts", "learn", "main", "start", "switches", "4B or 9B", "score"]
POOL = 300                         # most questions to learn the points from, and to check them with
CALLS = {MAIN: 3, START: 1.4, V9: 0.8, BLIND: 1.0, UNCHECKED: 0.2, ONE_ROUND: 0.6, VOTES: 2.8, STASIS: 0.4, LEARNED: 1.0, ONCE: 0.4, NOTES: 0.6, WINS: 1.3, JUDGE: 0.6, V7: 0.8}       # about how often Qwen is needed for one question
SMALL = (ONE_ROUND, VOTES, STASIS, ONCE, WINS, V7, NOTES, LEARNED, JUDGE)                    # only with --all, and at night


class Left:
    """About how many minutes are left. A guess at first, and better the longer it runs."""
    def __init__(self, reads, versions):
        self.reads, self.calls, self.per_read, self.per_call = reads, sum(versions), 0.8, 1.0
        self.seen_reads = self.seen_calls = 0

    def read(self, secs):
        self.seen_reads += 1
        self.per_read += (secs - self.per_read) / min(20, self.seen_reads)
        self.reads -= 1

    def call(self, secs, expected):
        self.seen_calls += 1
        self.per_call += (secs / max(0.3, expected) - self.per_call) / min(20, self.seen_calls)
        self.calls -= expected

    def __str__(self):
        secs = max(0, self.reads) * self.per_read + max(0, self.calls) * self.per_call
        return "almost done" if secs < 45 else f"about {round(secs / 60) or 1} min left"


class TruthTest:
    """get_qwen(which) gives Qwen: "main" is the one Winter uses, "other" is the other size, or None if it isn't there."""
    def __init__(self, arena, cases, get_qwen, most=100, marks=None, bar=None, online=None, full=True, now=None):
        """full = also the small switches. now = what's switched on at this moment, so a switch that isn't tested stays how it is."""
        self.arena, self.get_qwen, self.marks, self.full = arena, get_qwen, marks or {}, full
        self.bar = bar or Pink(STAGES, live=False)
        table = make.choose(cases, most)
        self.out = score.Outcome(table, pool=table + [c for c in make.choose(cases, POOL) if c not in table], now=now or Settings())
        self.cases, self.results, self.reads, self.halves = table, self.out.results, {}, {}
        self.practice, self.sides = {}, {}
        self.online, self.used = online or {}, {}            # {name: how to make its picker}, {name: (tokens, dollars)}
        self.has_notes = bool(arena.brain.h.is_note.any())
        calls = [x for k, x in CALLS.items() if (k != NOTES or self.has_notes) and (full or k not in SMALL)]
        self.left = Left(len(self.out.pool) + len(table) * (1 + (3 + self.has_notes) * full) + len(self.marks), [x * len(table) for x in (*calls, CALLS[START])])

    def run(self):
        """Every step. If you stop it, what's finished is still scored."""
        try:
            self.read()
            self.parts()
            if self.full:
                self.learn()
            self.play()
        except KeyboardInterrupt:
            self.out.stopped = "you stopped it"
        except Stopped as e:
            self.out.stopped = str(e)
        finally:
            self.arena.reader.book.keep()
        self.bar.stage("score")
        shown = [s for got in (*self.results.values(), *self.out.points.values()) for s in got.values()]
        rows = {s.first for s in shown if s.first is not None} | {min(c.right) for c in self.cases if c.right}
        self.out.texts = {r: motor.said(r.words if isinstance(r, Pick) else self.arena.brain.h.store.rows[r]["text"]) for r in rows}
        return self.out

    # ---------- the steps ----------
    def _read(self, what, n, total, q, switches=Settings(), **more):
        self.bar.stage("read", f"{what} {n} of {total}, {self.left}")
        t0 = time.time()
        out = self.arena.read(q, switches, **more)
        self.left.read(time.time() - t0)
        return out

    def read(self):
        """The searches and the reranker, while they have the graphics card for themselves."""
        pool = self.out.pool
        for n, c in enumerate(pool, 1):
            self.reads[c.q] = self._read("question", n, len(pool), c.q)
            self.practice[c.q] = J3_practice.sample(self.arena.brain, self.arena.thought, c.right) if c.kind != make.YESNO and c.right and self.arena.thought.hits else None
        for n, c in enumerate(self.cases, 1):
            self._read("without your whole stack", n, len(self.cases), c.q, V9_SET)
        if not self.full:
            return
        for n, c in enumerate(self.cases, 1):
            self._read("with stasis", n, len(self.cases), c.q, Settings(stasis=True))
        for n, c in enumerate(self.cases, 1):                # nearly all of this is already read, so it's quick
            self._read("one source once", n, len(self.cases), c.q, Settings(once=True))
        for n, c in enumerate(self.cases, 1):
            self._read("without the v8 fixes", n, len(self.cases), c.q, Settings(fixes=False))
        for n, c in enumerate(self.cases if self.has_notes else [], 1):
            self._read("with your notes", n, len(self.cases), c.q, notes=True)
        for n, q in enumerate(self.marks, 1):
            self.reads[q] = self._read("your own marks", n, len(self.marks), q)

    def parts(self):
        """What is every part of your stack worth? One is switched off at a time, on all questions, without Qwen: so it's only about your stack."""
        a, pool, plain = self.arena, self.out.pool, self.arena.engine(None)
        self.bar.stage("parts", f"all of it, {len(pool)} questions")
        self.results[NO_QWEN] = {c.q: a.ask_engine(plain, c.q) for c in pool}
        for n, (name, switches) in enumerate(PARTS.items(), 1):
            self.bar.stage("parts", f"{name} · {n} of {len(PARTS)}")
            engine = a.engine(None, switches)
            self.out.parts[name] = {c.q: a.ask_engine(engine, c.q) for c in pool}
        a.reader.book.keep()

    def learn(self):
        """The points. Checked without Qwen, so it's only about the points, and always with numbers that never saw the question."""
        a, pool = self.arena, [c for c in self.out.pool if c.kind != make.YESNO]
        self.bar.stage("learn", f"{len(pool)} questions")
        guess = {c.q: self.results[NO_QWEN][c.q] for c in pool}
        self.sides = J3_practice.halves(pool, self.practice)
        if self.sides:
            self.out.judge = J3_practice.learn(pool, self.practice)
            for c in self.cases:                             # everything Qwen may see later is read now
                a.read(c.q, self.unseen(c, {JUDGE}))
            self.results[ALONE] = {c.q: self.ask_unseen(None, {JUDGE})(c.q) for c in self.cases}
        self.out.learned_on = pool
        self.halves = learn.halves(pool, self.reads)
        if not self.halves:
            return
        ask, self.out.learned = self.with_learned(None), learn.learn(pool, self.reads)       # learned from all of them: what Winter gets if it helps
        self.out.points = {"guess": guess, "learned": {c.q: ask(c.q) for c in pool}}
        final = Settings(learned=self.out.learned)
        self.out.marks = (learn.agrees(self.marks, self.reads), learn.agrees(self.marks, {q: a.read(q, final) for q in self.marks}))

    def with_learned(self, llm):
        """Answers every question with the numbers learned from the other half."""
        return self.ask_unseen(llm, {LEARNED})

    def unseen(self, case, on):
        """The switches in on, but every learned number comes from the half that this question isn't in."""
        s = make.side(case)
        return replace(self.out.switches([k for k in on if k not in (LEARNED, JUDGE)]), notes=False, learned=self.halves[s] if LEARNED in on else (), judge=self.sides[s] if JUDGE in on else ())

    def ask_unseen(self, llm, on):
        a, by = self.arena, {}
        for c in self.out.pool:
            by.setdefault(make.side(c), c)
        engines, side = {s: self._with_wins(a.engine(llm, self.unseen(c, on))) for s, c in by.items()}, {c.q: make.side(c) for c in self.out.pool}
        return lambda q: a.ask_engine(engines[side[q]], q)

    def _ask(self, stage, name, ask, llm, engine=None):
        """One version answers every question."""
        llm.fresh()
        got, book = {}, self.arena.reader.book
        for n, c in enumerate(self.cases, 1):
            self.bar.stage(stage, f"{name if stage in ('switches', '4B or 9B') else 'question'} {n} of {len(self.cases)}, {self.left}")
            t0, before, expected = time.time(), book.new, CALLS.get(name, CALLS[START])
            got[c.q] = ask(c.q)
            if engine is not None and c.right:
                self.out.where[c.q] = R2_run.where(engine, c.right)
            if got[c.q].broke and got[c.q].broke not in self.out.broke:
                self.out.broke.append(got[c.q].broke)
            if book.new > before:                            # really asked now, not known from last time
                self.left.call(time.time() - t0, expected)
            else:
                self.left.calls -= expected
            self._race(stage, got, n)
        self.results[name] = got

    def _with_wins(self, engine):
        """Your real wins aren't used, that would be cheating. The examples are other test questions, never about the same thing."""
        side, rows = {c.q: make.side(c) for c in self.out.pool}, self.arena.brain.h.store.rows
        wins = {s: [(c.q, rows[min(c.right)]["text"]) for c in self.out.pool if c.right and make.side(c) != s] for s in (0, 1)}
        engine.wins = lambda q: wins[side.get(q, 0)]
        return engine

    def _race(self, stage, got, n):
        """While main.py and start.py answer, you see both fill up."""
        if stage not in ("main", "start"):
            return
        now = sum(score.count(self.cases[:n], got, score.RIGHT))
        race = [("main ", now / len(self.cases), f"{now} right, {n} asked")]
        if stage == "start":
            first = self.out.right(MAIN)
            race = [("main ", first / len(self.cases), f"{first} right of {len(self.cases)}"), ("start", *race[0][1:])]
        self.bar.versus(race)

    def _get(self, which, stage):
        self.bar.versus([])
        self.bar.stage(stage, "loading Qwen")
        llm = self.get_qwen(which)
        self.out.qwen[which] = getattr(llm, "model_name", "") if llm is not None else ""
        return Asked(llm, self.arena.reader.book) if llm is not None else None

    def play(self):
        """The same questions for every version."""
        a, llm = self.arena, self._get("main", "main")
        if llm is None:
            self.out.stopped = "Qwen isn't running"
            return
        yours = a.main(llm)
        self._ask("main", MAIN, lambda q: a.ask_main(yours, q), llm)
        small = [(ONE_ROUND, Settings(rounds=1)), (VOTES, Settings(votes=3)), (STASIS, Settings(stasis=True)), (ONCE, Settings(once=True)), (WINS, Settings(wins=True)),
                 (V7, Settings(fixes=False)), *([(NOTES, Settings())] if self.has_notes else [])]
        for name, switches in [(START, Settings()), (V9, V9_SET), (BLIND, Settings(show=False)), (UNCHECKED, Settings(heal=False))] + small * self.full:
            engine = self._with_wins(a.engine(llm, switches, notes=name == NOTES))
            self._ask("start" if name == START else "switches", name, lambda q: a.ask_engine(engine, q), llm, engine if name == START else None)
            self.bar.versus([])
        if self.halves:
            self._ask("switches", LEARNED, self.with_learned(llm), llm)
        if self.sides:
            self._ask("switches", JUDGE, self.ask_unseen(llm, {JUDGE}), llm)
        for name, make_one in self.online.items():
            p = make_one(llm.llm)
            alone = Asked(p, a.reader.book, tries=2)
            for version, picker in ((name, alone), (name.replace(" picks", " and Qwen"), Together(alone, llm))):
                engine = self._with_wins(a.engine(picker, Settings()))
                try:
                    self._ask("switches", version, lambda q: a.ask_engine(engine, q), picker)
                    self.used[name] = p.spent
                except Stopped as e:                         # only this one stops, the rest of the test goes on
                    self.used[name] = str(e)
                    break
        on = self.out.helped()
        if len(on) > 1:                                      # do they also help together?
            self._ask("switches", score.TOGETHER, self.ask_unseen(llm, set(on)), llm)
        other = self._get("other", "4B or 9B")
        if other is not None:
            engine = a.engine(other, Settings())
            self._ask("4B or 9B", f"{size(self.out.qwen['other'])}, not {size(self.out.qwen['main'], '')}", lambda q: a.ask_engine(engine, q), other)


V9_SET = Settings(stack=False, show=False, heal=False)


def size(name, front="Qwen "):
    """qwen3.5:9b -> Qwen 9B"""
    return front + name.split(":")[-1].upper() if ":" in name else name or "Qwen"


# ---------------------------------------------------------------- the switches
def switch(o, file=settings.FILE, results=RESULTS):
    """Writes settings.json, if the test could decide it. Returns what to say."""
    if o.stopped or not {MAIN, START} <= set(o.results):
        return ["🔧 Nothing was switched, because the test isn't finished."]
    new, on, used = o.decide()
    was_on = replace(settings.load(file), bars=()) != Settings()
    R6_ask.backup(file, results)
    settings.save(replace(new, bars=score.bars(o.cases, o.results[used])), f"truth test {time.strftime('%Y-%m-%d')}, {len(o.cases)} questions", file)
    note = "   From now on she shows what a bar meant in this test. To go back:  python truth-test/run.py --undo"
    if not set(SMALL) & set(o.results):
        return ["🔧 Nothing was switched. This run was about your stack. The small switches are tested with --all, or by herself at night.", note]
    if on:
        return [f"🔧 Switched on, because it clearly helped: {', '.join(on)}.", note]
    return ["🔧 Nothing extra is switched on, because nothing clearly helped." + (" What the last test switched on is off again." if was_on else ""), note]


def undo(file=settings.FILE, results=RESULTS):
    if not (results / BEFORE).exists():
        return "There's no test to undo."
    was = (results / BEFORE).read_text(encoding="utf-8")
    if was:
        file.write_text(was, encoding="utf-8")
    else:
        file.unlink(missing_ok=True)
    (results / BEFORE).unlink()
    return "↩ The switches are back to how they were before the test."


def by_herself(o, mark, results=RESULTS, file=settings.FILE):
    """She ran it alone: nothing is switched. It goes on the morning page, and you say yes or no."""
    new, on, used = o.decide()
    gap = o.main()
    n = len(o.cases)
    says = "Too few questions to be sure." if n < score.FEW or gap is None else \
        {score.BETTER: f"{START} is clearly better.", score.WORSE: f"{MAIN} is clearly better. Use python main.py for now.",
         score.MIXED: "It's mixed: one has more right answers, the other fewer wrong ones."}.get(gap.says, "That gap can still be luck.")
    R6_ask.leave(replace(new, bars=score.bars(o.cases, o.results[used])), on, (o.right(START), o.right(MAIN), n), says + " Everything: truth-test/results/table.txt", mark, file, results)


def finish(o, results=RESULTS, file=settings.FILE, night=""):
    """Shows the table and what it means, sets the switches, and keeps everything in results/. night = she runs it by herself, so nothing is shown or switched."""
    if night:
        said = ["🔧 Nothing is switched yet. She asks you on the morning page."]
        if not o.stopped:
            by_herself(o, night, results, file)
    else:
        paint, said = pink_bar if colors.ENABLED else score.blocks, switch(o, file, results)
        print("\n".join(score.report(o, paint) + [""] + said))
    if not {MAIN, START} & set(o.results):                       # stopped before there was anything to score
        return
    results.mkdir(parents=True, exist_ok=True)
    (results / "table.txt").write_text("\n".join(score.report(o) + [""] + said) + "\n", encoding="utf-8")
    (results / "answers.txt").write_text("\n".join(score.everything(o)) + "\n", encoding="utf-8")
    counts = {k: {what: sum(score.count(o.cases, got, what)) for what in (score.RIGHT, score.UNKNOWN, score.WRONG, score.UNSURE)} for k, got in o.results.items()}
    with open(results / "runs.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps({"time": time.strftime("%Y-%m-%d %H:%M"), "questions": len(o.cases), "stopped": o.stopped, "judged": o.judged, "qwen": o.qwen, "scores": counts}) + "\n")


# ---------------------------------------------------------------- the real thing
def questions(store, config, by_message=None):
    """Every question, from Winter's messages. Private topics are already left out of those."""
    people = words.names(words.messages(store.rows, by_message or {}))
    return make.make(store.rows, people, R2_run.goes_to_her_search(config))


def show_questions():
    os.chdir(ROOT)
    from core.config import Config
    from storage.evidence_store import EvidenceStore
    config = Config.load()
    store = EvidenceStore(config)
    found = questions(store, config)
    table = make.choose(found, 100)
    for c in sorted(table, key=lambda c: (make.KINDS.index(c.kind), c.q)):
        print(f"\n{c.q}   " + colors.dim(f"({c.kind}, {len(c.right)} right)" if c.right else "(never said)"))
        for r in sorted(c.right)[:2]:
            print("   " + colors.green(motor.short(motor.said(store.rows[r]["text"]), 100)))
    more = len([c for c in make.choose(found, POOL) if c not in table])
    print(f"\n{len(table)} questions for the table." + (f" {more} more are only used for learning the points." if more else ""))


def open_now():
    """Another window that needs the graphics card too. Two at once = every answer times out."""
    if str(paths.ALONE) not in sys.path:
        sys.path.append(str(paths.ALONE))
    import A1_wake
    from test_stack.joined.chat import dory_is_running
    return A1_wake.other_programs(more=("start.py",)) + (["Dory"] if dory_is_running() else [])


def qwens():
    """The names of the models Ollama has. Breaks if Ollama isn't running."""
    import ollama
    return [str(m.get("model") or m.get("name") or "") for m in ollama.Client(timeout=10).list()["models"]]


def qwen_loader(brain, reader):
    """Gives Qwen the graphics card: first the search models move to normal memory."""
    from core.llm_ollama import OllamaLLM
    from test_stack.joined.test_joined import to_cpu
    c = brain.c

    def make_room():
        import gc
        to_cpu(type("Brain", (), {"lazy": type("Lazy", (), {"real": reader})()})())
        model = getattr(brain.senses.embedder, "model", None)
        if model is not None:
            model.to("cpu").float()
        gc.collect()
        try:
            import torch
            torch.cuda.empty_cache()
        except Exception:
            pass

    def get(which):
        name = c.model_name
        try:
            if which == "other":
                name = next((x for x in ("qwen3.5:4b", "qwen3.5:9b") if x != c.model_name and x in qwens()), "")
                if not name:
                    return None
                unload(c.model_name)
            else:
                make_room()
            with contextlib.redirect_stdout(io.StringIO()):
                return OllamaLLM(name, num_ctx=c.num_ctx, think=False, timeout=max(c.llm_timeout, 240))
        except Exception:
            return None
    return get


def unload(name):
    try:
        import ollama
        ollama.Client(timeout=10).generate(model=name, prompt="", keep_alive=0)
    except Exception:
        pass


class Counting(P1_choose.Picker):
    """An online picker for the test. What may not go online is picked by Qwen, and trouble is never hidden."""
    def __init__(self, local, name):
        super().__init__(local, name, strict=True)
        self.tokens = self.dollars = 0

    @property
    def model_name(self):                                    # its answers are saved under its own name
        return self.service.NAME

    @property
    def spent(self):
        return f"{self.tokens:,} tokens, ${self.dollars:.4f}"

    def chat_json(self, *a, **k):
        out = super().chat_json(*a, **k)
        self.tokens, self.dollars = self.tokens + self.last["tokens"], self.dollars + self.last["cost"]
        return out


class Together(P1_choose.Picker):
    """The online picker and Qwen, both picking from the same pile. What each of them said is remembered by itself, so nobody is asked twice."""
    def __init__(self, online, qwen):
        super().__init__(qwen, "", both=True)
        self.far, self.near = online, qwen

    @property
    def model_name(self):
        return f"{self.far.name} and {self.near.name}"

    @property
    def asked(self):
        return self.far.asked + self.near.asked

    def fresh(self):
        self.far.fresh()
        self.near.fresh()

    def pair(self):
        return self.far, self.near

    def chat_json(self, *a, **k):                            # one question for one picker: the self-check
        return self.far.chat_json(*a, **k)


def online_pickers(topics):
    """Every service you put a key in for."""
    def maker(name):
        def make_one(local):
            p = Counting(local, name)
            p.topics = topics
            return p
        return make_one
    return {f"{s.NAME} picks": maker(name) for name, s in P1_choose.SERVICES.items() if P1_choose.key_of(name)}


def test(most, night="", online=False, full=False):
    """night = started by autonomous/night.py. full = also the small switches. Returns True when it's finished."""
    if online and not any(P1_choose.key_of(n) for n in P1_choose.SERVICES):
        sys.exit("🛑 There's no key yet. Run:  python decision-model-branch/add_key.py minimax")
    busy = open_now()
    if busy:
        sys.exit(f"🛑 {busy[0]} is open in another window, and it needs the graphics card too.\n   Close that one first, then start the test again.")
    try:
        qwens()                                              # better to know now than after minutes of reading
    except Exception:
        sys.exit("🛑 Ollama isn't running. Start it first (ollama serve), then start the test again.")
    from test_stack.ask_brain import load
    from test_stack.brain import DATA
    from test_stack.brain.cerebellum import Judgements
    from test_stack.test_brain import free_chat_model, questions as from_file
    from T5_answer_key import AnswerKey
    quiet = contextlib.redirect_stdout(io.StringIO()) if night else contextlib.nullcontext()
    free_chat_model()                                        # the reranker needs the graphics card first
    with quiet:
        brain = load(ai=False)
        remember_vectors(brain.senses.embedder)
        real = brain.lazy.get()
    if real is None:
        sys.exit(f"🛑 The reranker isn't there ({brain.lazy.problem}). Run test_stack/setup_brain.py again.")
    if real.device == "cpu":
        print("⚠️  The reranker doesn't fit on the graphics card right now, so reading will be slow. Closing other programs helps.")
    arena = R2_run.Arena(brain, Reader(real, Book(RESULTS / "saved.db")))
    cases = questions(brain.h.store, brain.c, brain.book.by_message())
    asked_before = [q for f in ("brain_questions.txt", "joined/new_questions.txt") for q in from_file(ROOT / "test_stack" / f)]
    marks = learn.your_marks(brain.h.store.rows, Judgements(DATA / "judged.json"), AnswerKey(), asked_before)
    if not night:
        print("\n🔬 The truth test. Qwen doesn't judge anything, and there's nothing for you to label.\n"
              + colors.dim("   Stop any time with Ctrl+C. Run it again and it goes on where it was.") + "\n")
    with Live(STAGES) if night else Pink(STAGES, note_room=44) as bar:
        bar.stage("make", f"{len(cases)} questions")
        o = TruthTest(arena, cases, qwen_loader(brain, real), most, marks, bar, online_pickers(brain.c.private_topics) if online else {}, full or bool(night), settings.load())
        o, t = o.run(), o
        bar.finish(o.stopped or "done", ok=not o.stopped)
    unload(o.qwen.get("other") or "")
    finish(o, night=night)
    for name, used in t.used.items():
        print(f"🌐 {name}: {used}")
    if o.stopped:
        if night and o.stopped != "you stopped it":
            sys.exit(f"🛑 {o.stopped}")                      # that's trouble, not a pause
        return False
    blind.save(o, RESULTS)
    if night:
        return True
    left = len(blind.tags(o))
    if left:
        print(f"\n📄 The rules can't tell for {left} lines. For a sharper answer, attach this file to your chat with Claude:\n   truth-test/results/{blind.SHEET}")
    print(colors.dim("   Every question with both answers: truth-test/results/answers.txt"))
    return True


def main():
    ap = argparse.ArgumentParser(description="main.py against start.py, on questions made from your own messages.")
    ap.add_argument("--all", action="store_true", help="also the small switches: votes, rounds, learned points, the tiny judge. Slower")
    ap.add_argument("--show", action="store_true", help="only show the questions")
    ap.add_argument("--marks", help="the right lines from the blind sheet, like: 1a 4b")
    ap.add_argument("--undo", action="store_true", help="put the switches back")
    ap.add_argument("--online", action="store_true", help="also test the online picker you put a key in for")
    ap.add_argument("--night", default="", help=argparse.SUPPRESS)
    ap.add_argument("--questions", type=int, default=100, help="how many questions in the table")
    args = ap.parse_args()
    if args.undo:
        print(undo())
    elif args.show:
        show_questions()
    elif args.marks is not None:
        if not (RESULTS / blind.LAST).exists():
            sys.exit("There's no finished test yet. Run  python truth-test/run.py  first.")
        try:
            finish(blind.apply(blind.load(RESULTS), args.marks))
        except ValueError as e:
            sys.exit(f"🛑 {e}")
    elif args.night:
        try:
            sys.exit(0 if test(max(10, args.questions), args.night) else 3)
        except KeyboardInterrupt:                            # you came back while she was still loading
            sys.exit(3)
    else:
        test(max(10, args.questions), online=args.online, full=args.all)


if __name__ == "__main__":
    main()
