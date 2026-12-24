#!/usr/bin/env python
"""Homework: she tries the questions again that went wrong. Autonomous mode starts this, after the truth test.

  python autonomous/homework.py          do it now, and watch
  python autonomous/homework.py --show   only show which questions she would try

It answers like the chat does, with the same models. The only thing it writes is in her_space/.
"""
import argparse
import contextlib
import io
import sys
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "decision-model-branch"))
from paths import HER_SPACE, ROOT, TRAILS                       # first: it makes everything else findable

if str(HERE) not in sys.path:
    sys.path.append(str(HERE))
import settings
import steplog
import T6_private
from A4_check import HARD
from A5_diary import add
from learning import L3_homework
from marks import NO_MATCH
from T5_answer_key import AnswerKey

FINISHED, PAUSED, TROUBLE = 0, 3, 4


def todo(space=HER_SPACE, trails=TRAILS, key=None, config=None, book=None):
    """(the questions, the version of herself, the config). No model is needed for this."""
    from test_stack.brain import DATA
    from test_stack.brain.callosum import AddressBook
    if config is None:
        from core.config import Config
        config = Config.load()
    if not steplog.there(trails) and not list(Path(trails).glob("20*.jsonl")):
        return [], "", config
    key = key if key is not None else AnswerKey()
    now = steplog.knows(book or AddressBook(DATA / "addresses.db"), len(key), replace_bars(settings.load()))
    leave = lambda q: T6_private.check(q, config.private_topics).result == NO_MATCH or bool(HARD.search(q))
    return L3_homework.due(steplog.StepLog(trails), key, now, space, leave), now, config


def replace_bars(s):
    """What a bar meant is only shown, so it doesn't change how she answers."""
    from dataclasses import replace
    return replace(s, bars=())


def writer(space, now=datetime.now):
    """Puts one find in her diary, with a question for you: is this right?"""
    count = []

    def write(question, picks, words):
        count.append(1)
        t = now()
        add(space, {"id": f"{t:%Y%m%d-%H%M%S}-homework-{len(count)}", "time": f"{t:%Y-%m-%d %H:%M}", "job": "homework", "why": "it went wrong before",
                    "title": f'I tried "{" ".join(question.split())}" again', "lines": [words.split("\n")[0], "Is that right?"],
                    "quotes": [[p.addr, p.words] for p in picks], "question": question, "secs": 0.0, "trail": ["L3", "T1", "T6", "A5"]})
    return write


def engine():
    """The same engine as in the chat, with your corrections and your switches."""
    from chat import OneAnswer
    from engine import Engine
    from retrieval.evidence_search import EvidenceSearch
    from sources import Sources
    from T0_wheel import Wheel
    from test_stack.answer_checker import CheckedTransport
    from test_stack.ask_brain import load
    from transport import TransportModel
    brain = load()
    brain.lazy.get()
    model = TransportModel(brain.c, EvidenceSearch(brain.h.store, brain.senses.embedder, brain.c.evidence_k), llm=brain.llm)
    return Engine(OneAnswer(CheckedTransport(model), brain, brain.llm), Wheel(Sources(brain.book, ROOT / "memory"), AnswerKey(), brain.c))


def main():
    ap = argparse.ArgumentParser(description="Homework")
    ap.add_argument("--show", action="store_true", help="only show the questions")
    args = ap.parse_args()
    questions, version, _ = todo()
    if args.show or not questions:
        print("\n".join(["Questions worth another try:"] + [f"  {q}" for q in questions]) if questions else "No homework. Nothing went wrong, or nothing changed since the last try.")
        return
    from tui.live import Live
    try:
        with Live(["homework"]) as bar:
            bar.stage("homework", "getting ready")
            with contextlib.redirect_stdout(io.StringIO()):
                e = engine()
            if e.llm is None:
                sys.exit("🛑 Ollama isn't running, so there's no homework now.")
            t0 = time.time()

            def tell(n, q):
                left = (time.time() - t0) / (n - 1) * (len(questions) - n + 1) if n > 1 else 0
                bar.stage("homework", f"question {n} of {len(questions)}" + (f", about {max(1, round(left / 60))} min left" if left else ""))
            L3_homework.do(e, questions, version, HER_SPACE, steplog.StepLog(HER_SPACE, "own time"), writer(HER_SPACE), tell)
    except KeyboardInterrupt:                                # you're back. Every finished question is saved
        sys.exit(PAUSED)


if __name__ == "__main__":
    main()
