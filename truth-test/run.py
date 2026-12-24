#!/usr/bin/env python
"""The truth test: old Winter against the new engine, on questions made from your own messages. Qwen doesn't judge anything.

  python truth-test/run.py                      the whole test. Ctrl+C any time: run it again and it goes on where it was
  python truth-test/run.py --show               only shows the questions and their right answers
  python truth-test/run.py --marks "1a 4b"      the same run again, with the marks from the blind sheet (R5_sheet.py)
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
import settings
import words
from core import colors
from pink import Pink, bar as pink_bar
from tui.live import Live
from R2_run import LEARNED, NEW, NO_QWEN, OLD, ONE_ROUND, STASIS, VOTES
from saved import Asked, Book, Reader, Stopped, remember_vectors
from settings import Settings
from test_stack.brain import motor

RESULTS = HERE / "results"
BEFORE = "settings_before.json"
STAGES = ["make", "read", "learn", "old", "new", "switches", "4B or 9B", "score"]
POOL = 300                         # most questions to learn the points from, and to check them with
CALLS = {OLD: 3, NEW: 1.3, ONE_ROUND: 0.6, VOTES: 2.8, STASIS: 1.0, LEARNED: 1.0}       # about how often Qwen is needed for one question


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
    def __init__(self, arena, cases, get_qwen, most=100, marks=None, bar=None):
        self.arena, self.get_qwen, self.marks = arena, get_qwen, marks or {}
        self.bar = bar or Pink(STAGES, live=False)
        table = make.choose(cases, most)
        self.out = score.Outcome(table, pool=table + [c for c in make.choose(cases, POOL) if c not in table])
        self.cases, self.results, self.reads, self.halves = table, self.out.results, {}, {}
        self.left = Left(len(self.out.pool) + len(table) + len(self.marks), [x * len(table) for x in (*CALLS.values(), CALLS[NEW])])

    def run(self):
        """Every step. If you stop it, what's finished is still scored."""
        try:
            self.read()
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
        self.out.texts = {r: motor.said(self.arena.brain.h.store.rows[r]["text"]) for r in rows}
        return self.out

    # ---------- the steps ----------
    def _read(self, what, n, total, q, switches=Settings()):
        self.bar.stage("read", f"{what} {n} of {total}, {self.left}")
        t0 = time.time()
        out = self.arena.read(q, switches)
        self.left.read(time.time() - t0)
        return out

    def read(self):
        """The searches and the reranker, while they have the graphics card for themselves."""
        pool = self.out.pool
        for n, c in enumerate(pool, 1):
            self.reads[c.q] = self._read("question", n, len(pool), c.q)
        for n, c in enumerate(self.cases, 1):
            self._read("with stasis", n, len(self.cases), c.q, Settings(stasis=True))
        for n, q in enumerate(self.marks, 1):
            self.reads[q] = self._read("your own marks", n, len(self.marks), q)

    def learn(self):
        """The points. Checked without Qwen, so it's only about the points, and always with numbers that never saw the question."""
        a, pool, plain = self.arena, self.out.pool, self.arena.engine(None)
        self.bar.stage("learn", f"{len(pool)} questions")
        guess = {c.q: a.ask_engine(plain, c.q) for c in pool}
        self.results[NO_QWEN] = guess
        self.halves = learn.halves(pool, self.reads)
        if not self.halves:
            return
        ask, self.out.learned = self.with_learned(None), learn.learn(pool, self.reads)       # learned from all of them: what Winter gets if it helps
        self.out.points = {"guess": guess, "learned": {c.q: ask(c.q) for c in pool}}
        final = Settings(learned=self.out.learned)
        self.out.marks = (learn.agrees(self.marks, self.reads), learn.agrees(self.marks, {q: a.read(q, final) for q in self.marks}))

    def with_learned(self, llm):
        """Answers every question with the numbers learned from the other half."""
        a = self.arena
        engines, side = {s: a.engine(llm, Settings(learned=x)) for s, x in self.halves.items()}, {c.q: make.side(c) for c in self.out.pool}
        return lambda q: a.ask_engine(engines[side[q]], q)

    def _ask(self, stage, name, ask, llm):
        """One version answers every question."""
        llm.fresh()
        got, book = {}, self.arena.reader.book
        for n, c in enumerate(self.cases, 1):
            self.bar.stage(stage, f"{name if stage in ('switches', '4B or 9B') else 'question'} {n} of {len(self.cases)}, {self.left}")
            t0, before, expected = time.time(), book.new, CALLS.get(name, CALLS[NEW])
            got[c.q] = ask(c.q)
            if got[c.q].broke and got[c.q].broke not in self.out.broke:
                self.out.broke.append(got[c.q].broke)
            if book.new > before:                            # really asked now, not known from last time
                self.left.call(time.time() - t0, expected)
            else:
                self.left.calls -= expected
            self._race(stage, got, n)
        self.results[name] = got

    def _race(self, stage, got, n):
        """While old Winter and the new engine answer, you see both fill up."""
        if stage not in ("old", "new"):
            return
        now = sum(score.count(self.cases[:n], got, score.RIGHT))
        race = [("old", now / len(self.cases), f"{now} right, {n} asked")]
        if stage == "new":
            old = self.out.right(OLD)
            race = [("old", old / len(self.cases), f"{old} right of {len(self.cases)}"), ("new", *race[0][1:])]
        self.bar.versus(race)

    def _get(self, which, stage):
        self.bar.versus([])
        self.bar.stage(stage, "loading Qwen")
        llm = self.get_qwen(which)
        self.out.qwen[which] = getattr(llm, "model_name", "") if llm is not None else ""
        return Asked(llm, self.arena.reader.book) if llm is not None else None

    def play(self):
        """The same questions for every version."""
        a, llm = self.arena, self._get("main", "old")
        if llm is None:
            self.out.stopped = "Qwen isn't running"
            return
        old = a.old(llm)
        self._ask("old", OLD, lambda q: a.ask_old(old, q), llm)
        for name, switches in ((NEW, Settings()), (ONE_ROUND, Settings(rounds=1)), (VOTES, Settings(votes=3)), (STASIS, Settings(stasis=True))):
            engine = a.engine(llm, switches)
            self._ask("new" if name == NEW else "switches", name, lambda q: a.ask_engine(engine, q), llm)
            self.bar.versus([])
        if self.halves:
            self._ask("switches", LEARNED, self.with_learned(llm), llm)
        on = self.out.helped()
        if len(on) > 1:                                      # do they also help together?
            engine = a.engine(llm, self.out.switches(on))
            self._ask("switches", score.TOGETHER, lambda q: a.ask_engine(engine, q), llm)
        other = self._get("other", "4B or 9B")
        if other is not None:
            engine = a.engine(other, Settings())
            self._ask("4B or 9B", f"{size(self.out.qwen['other'])}, not {size(self.out.qwen['main'], '')}", lambda q: a.ask_engine(engine, q), other)


def size(name, front="Qwen "):
    """qwen3.5:9b -> Qwen 9B"""
    return front + name.split(":")[-1].upper() if ":" in name else name or "Qwen"


# ---------------------------------------------------------------- the switches
def switch(o, file=settings.FILE, results=RESULTS):
    """Writes settings.json, if the test could decide it. Returns what to say."""
    if o.stopped or not {OLD, NEW} <= set(o.results):
        return ["🔧 Nothing was switched, because the test isn't finished."]
    new, on, used = o.decide()
    was_on = replace(settings.load(file), bars=()) != Settings()
    R6_ask.backup(file, results)
    settings.save(replace(new, bars=score.bars(o.cases, o.results[used])), f"truth test {time.strftime('%Y-%m-%d')}, {len(o.cases)} questions", file)
    note = "   From now on she shows what a bar meant in this test. To go back:  python truth-test/run.py --undo"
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
        {score.BETTER: "The new engine is clearly better.", score.WORSE: "Old Winter is clearly better. Use python main.py for now.",
         score.MIXED: "It's mixed: one has more right answers, the other fewer wrong ones."}.get(gap.says, "That gap can still be luck.")
    R6_ask.leave(replace(new, bars=score.bars(o.cases, o.results[used])), on, (o.right(NEW), o.right(OLD), n), says + " Everything: truth-test/results/table.txt", mark, file, results)


def finish(o, results=RESULTS, file=settings.FILE, night=""):
    """Shows the table and what it means, sets the switches, and keeps everything in results/. night = she runs it by herself, so nothing is shown or switched."""
    if night:
        said = ["🔧 Nothing is switched yet. She asks you on the morning page."]
        if not o.stopped:
            by_herself(o, night, results, file)
    else:
        paint, said = pink_bar if colors.ENABLED else score.blocks, switch(o, file, results)
        print("\n".join(score.report(o, paint) + [""] + said))
    if not {OLD, NEW} & set(o.results):                       # stopped before there was anything to score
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
    for c in sorted(table, key=lambda c: (list(make.SHARE).index(c.kind), c.q)):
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


def test(most, night=""):
    """night = started by autonomous/night.py. Returns True when it's finished."""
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
        o = TruthTest(arena, cases, qwen_loader(brain, real), most, marks, bar).run()
        bar.finish(o.stopped or "done", ok=not o.stopped)
    unload(o.qwen.get("other") or "")
    finish(o, night=night)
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
    ap = argparse.ArgumentParser(description="Old Winter against the new engine, on questions made from your own messages.")
    ap.add_argument("--show", action="store_true", help="only show the questions")
    ap.add_argument("--marks", help="the right lines from the blind sheet, like: 1a 4b")
    ap.add_argument("--undo", action="store_true", help="put the switches back")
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
        test(max(10, args.questions))


if __name__ == "__main__":
    main()
