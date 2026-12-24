#!/usr/bin/env python
"""Coding test with the rule checker. One run gives BOTH scores: without it and with it.

  python test_stack/test_code.py                        -> Winter's model
  python test_stack/test_code.py --model qwen3.5:4b     -> another Ollama model
  python test_stack/test_code.py --show                 -> also print every rule it tested

The model's code runs on your computer in a throwaway folder. Only test models you trust.
"""
import argparse
import contextlib
import io
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from fixed_tests import scoreboard
from fixed_tests.coding_tasks import TASKS
from fixed_tests.score_coding import ModelError, pick_model, run_checks
from test_stack.code_checker import STAGES, solve
from test_stack.progress import Bar

WORDS = {"right": "✅ right", "right_healed": "🧪 healed", "caught": "🛑 failed, and she knows it",
         "silent_wrong": "❌ SILENT WRONG", "doubted": "🤔 right, but she doubted it", "error": "⏭️  no answer"}


def grade(task, r):
    """(outcome without the rule checker, outcome with it). The hidden checks are only used here."""
    if r["before"] is None:
        return "caught", "caught"
    good = lambda files: run_checks(task, files, task["hidden"])[0]
    was = good(r["before"])
    now = was if r["after"] == r["before"] else good(r["after"])
    before = ("right_healed" if r["healed_run"] else "right") if was else "silent_wrong"
    if now:
        after = "doubted" if r["failed"] else "right_healed" if r["healed_run"] or r["healed_rule"] else "right"
    else:
        after = "caught" if r["failed"] else "silent_wrong"
    return before, after


def run(tasks, model, show=False, live=None):
    before, after, dead = {}, {}, 0
    for n, t in enumerate(tasks, 1):
        bar = Bar(STAGES, title=f"{n:2}/{len(tasks)} {t['id']:16}", live=live)
        try:
            with bar:
                r = solve(t, model, bar)
                bar.finish(keep=False)
            b, a = grade(t, r)
        except ModelError as e:
            b = a = "error"
            r = {"tokens_before": 0, "tokens": 0, "note": str(e), "rules": [], "failed": []}
        info = {"type": t["type"], "expect": t["version"]}
        before[t["id"]] = {**info, "outcome": b, "tokens": r["tokens_before"]}
        after[t["id"]] = {**info, "outcome": a, "tokens": r["tokens"]}
        ok = sum(x.get("ok", False) for x in r["rules"])
        print(f"{n:2}/{len(tasks)} {t['id']:16} {WORDS[a]}" + (f"   (was: {WORDS[b]})" if a != b else "")
              + (f"   rules {ok}/{len(r['rules'])}" if r["rules"] else ""), flush=True)
        if r["note"]:
            print(f"      {r['note']}")
        for x in r["rules"] if show else []:
            print(f"      {'✓' if x.get('ok') else '✗'} {x['rule'][:90]}"
                  + (f"   [{x['judged']} was wrong]" if x.get("judged") else ""))
        dead = dead + 1 if a == "error" else 0
        if dead == 2:
            print("\nThe model failed to answer twice in a row, so I stopped here.")
            break
    return before, after


def report(before, after):
    good, bad = scoreboard.RIGHT, scoreboard.WRONG
    count = lambda items, kinds: sum(i["outcome"] in kinds for i in items.values())
    tok = lambda items: sum(i["tokens"] for i in items.values())
    per = lambda items: tok(items) // count(items, good) if count(items, good) else "-"
    total = sum(i["outcome"] != "error" for i in after.values())
    print(f"\n{'':24} {'WITHOUT':>9} {'WITH CHECKER':>14}")
    print(f"{'Right':24} {count(before, good):>6}/{total:<2} {count(after, good):>11}/{total:<2}")
    print(f"{'Silent wrong':24} {count(before, bad):>9} {count(after, bad):>14}")
    print(f"{'Tokens per right answer':24} {per(before):>9} {per(after):>14}")
    saved = [i for i in after if before[i]["outcome"] in bad and after[i]["outcome"] not in bad]
    broke = [i for i in after if before[i]["outcome"] in good and after[i]["outcome"] not in good]
    if saved:
        print(f"\nSilent wrongs it stopped: {', '.join(saved)}")
    if broke:
        print(f"\nRight answers it spoiled: {', '.join(broke)}")
    if len(saved) > len(broke):
        print("\nThe checker HELPED this time.")
    elif len(saved) < len(broke):
        print("\nThe checker HURT this time.")
    else:
        print("\nThe checker made no real difference this time, and it cost extra tokens.")
    return saved, broke


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model")
    ap.add_argument("--type", choices=sorted({t["type"] for t in TASKS}))
    ap.add_argument("--show", action="store_true", help="print every rule it tested")
    args = ap.parse_args()
    tasks = [t for t in TASKS if args.type in (None, t["type"])]
    model = pick_model(args.model)
    print(f"\nTesting {model.name} on {len(tasks)} coding tasks, with the rule checker\n")
    before, after = run(tasks, model, args.show)
    if Counter(i["outcome"] for i in after.values())["error"] == len(after):
        sys.exit("\nNothing was scored.")
    report(before, after)
    with contextlib.redirect_stdout(io.StringIO()):        # same names as fixed_tests, so they line up
        scoreboard.finish("coding", f"{model.name} (potions 1)", before)
    print("\nBy type, with the checker:", end="")
    scoreboard.finish("coding", f"{model.name} + rule checker", after)


if __name__ == "__main__":
    main()
