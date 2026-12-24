#!/usr/bin/env python
"""Chat test with the answer checker. One run gives BOTH scores: without it and with it.

  python fixed_tests/label_answers.py        (your real answers, once)
  python test_stack/test_answers.py
  python test_stack/test_answers.py --no-ai  (algorithm only, faster)
"""
import argparse
import contextlib
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from fixed_tests import scoreboard
from fixed_tests.label_answers import load
from fixed_tests.score_chat import WORDS, build, grade, said
from test_stack.answer_checker import CheckedTransport
from test_stack.progress import Bar


def run(adapter, answers, live=None):
    """adapter.transport must be a CheckedTransport."""
    from core import colors
    checked = adapter.transport
    todo = [(q, t, a) for q, (t, a) in answers.items() if a != "skip"]
    before, after, lines = {}, {}, []
    kinds = list(dict.fromkeys(t for _, t, _ in todo))
    todo.sort(key=lambda x: kinds.index(x[1]))             # one type at a time, so the bar means something
    with Bar(kinds, live=live) as bar:
        for n, (q, kind, expect) in enumerate(todo, 1):
            bar.stage(kind, f"{n}/{len(todo)}")
            adapter.last_route, adapter.last_debug, checked.before = None, {}, None
            try:
                text = colors.strip("".join(adapter.chat(q))).strip()
            except Exception as e:
                text = f"error: {e}"
            debug = adapter.last_debug or {}
            got = said(adapter.last_route, debug.get("verdict"))
            old = said(checked.before.route, checked.before.debug.get("verdict")) if checked.before else got
            for items, g in ((before, old), (after, got)):
                items[q] = {"type": kind, "outcome": grade(expect, g), "expect": expect, "got": g}
            a, b = after[q]["outcome"], before[q]["outcome"]
            if a != "right" or a != b:
                lines.append(f"{WORDS[a]}  {q}\n        should be: {expect}   Winter: {got}"
                             + (f"   (before the checker: {old})" if old != got else "")
                             + (f'\n        "{text.splitlines()[0][:100]}"' if text else ""))
        bar.finish("done")
    print("\n" + "\n".join(lines) if lines else "\nEvery answer was right.")
    return before, after


def report(before, after):
    n = lambda items, o: sum(i["outcome"] == o for i in items.values())
    print(f"\n{'':24} {'WITHOUT':>9} {'WITH CHECKER':>14}")
    for word, o in (("Right", "right"), ("Silent wrong", "silent_wrong"), ("Missed (safe)", "missed")):
        print(f"{word:24} {n(before, o):>9} {n(after, o):>14}")
    up = [q for q in after if after[q]["outcome"] == "right" != before[q]["outcome"]]
    down = [q for q in after if before[q]["outcome"] == "right" != after[q]["outcome"]]
    if up:
        print(f"\nIt fixed: {', '.join(up)}")
    if down:
        print(f"\nIt spoiled: {', '.join(down)}")
    return up, down


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-ai", action="store_true")
    args = ap.parse_args()
    answers = load()
    if not any(t in ("like", "action", "hate", "have") and a != "skip" for t, a in answers.values()):
        sys.exit("No real answers yet. Run this first:  python fixed_tests/label_answers.py")
    adapter, name = build(args.no_ai)
    adapter.transport = CheckedTransport(adapter.transport)
    before, after = run(adapter, answers)
    report(before, after)
    with contextlib.redirect_stdout(io.StringIO()):
        scoreboard.finish("chat", name, before)
    print("\nBy type, with the checker:", end="")
    scoreboard.finish("chat", f"{name} + answer checker", after)


if __name__ == "__main__":
    main()
