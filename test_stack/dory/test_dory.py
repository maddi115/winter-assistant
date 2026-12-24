#!/usr/bin/env python
"""Dory against Qwen on your same 15 coding tasks, with one potion each.

  python test_stack/dory/test_dory.py               -> 2 loops, 2 loops + thinking, 4 loops + thinking
  python test_stack/dory/test_dory.py --only 1      -> just the first (the quick, fair one)

Every setting is saved when it finishes, so you can stop any time.
"""
import argparse
import contextlib
import io
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from fixed_tests import scoreboard
from fixed_tests.coding_tasks import TASKS
from fixed_tests.score_coding import WORDS, ModelError, solve
from test_stack.dory import MODEL, SERVER
from test_stack.dory.server import Dory, free_gpu
from test_stack.progress import Bar

SETTINGS = [(2, False), (2, True), (4, True)]
RIVAL = "qwen3.5:9b"


def run(model, tasks=TASKS, live=None):
    """{task: result}, seconds. Stops early if the model dies."""
    kinds, items, t0, dead = list(dict.fromkeys(t["type"] for t in tasks)), {}, time.time(), 0
    lines = []
    with Bar(kinds, live=live, note_room=24) as bar:
        for n, t in enumerate(tasks, 1):
            bar.stage(t["type"], f"task {n} of {len(tasks)}")
            r = solve(t, model)
            items[t["id"]] = {"type": t["type"], "expect": t["version"], **r}
            if r["outcome"] != "right":
                lines.append(f"   {WORDS[r['outcome']]}  {t['id']}" + (f": {r['note']}" if r["note"] else ""))
            dead = dead + 1 if r["outcome"] == "error" else 0
            if dead == 2:
                break
        bar.finish("done", ok=dead < 2)
    print("\n".join(lines) or "   All right on the first try.")
    return items, time.time() - t0


def rival(runs):
    """The newest full Qwen 9B run with one potion and today's task wording."""
    now = {t["id"]: t["version"] for t in TASKS}
    for r in reversed(runs):
        if r["suite"] == "coding" and r["model"].startswith(RIVAL) and "potions 1" in r["model"] \
                and {i: x.get("expect") for i, x in r["items"].items()} == now:
            return r["items"]
    return None


def row(name, items, secs=None):
    b = scoreboard.by_type(items)
    right, total = sum(x["right"] for x in b.values()), sum(x["total"] for x in b.values())
    used = sum(x.get("tokens", 0) for x in items.values())
    print(f"{name:32} {right:>5}/{total:<3} {sum(x['silent'] for x in b.values()):>12} {used // right if right else '-':>14}"
          f" {f'{secs / len(items):.0f}s' if secs else '-':>13}")
    return right


def verdict(qwen, best, name):
    if qwen is None:
        return "No matching Qwen run yet. Run  python fixed_tests/score_coding.py  to get one."
    if best > qwen + 1:
        return f"Dory WINS with '{name}': {best} against {qwen}."
    if best < qwen - 1:
        return f"Qwen WINS: {qwen} against Dory's best, {best}."
    return f"Too close to call: Dory {best}, Qwen {qwen}. One task can be luck. Dory is the smaller model, so speed can decide it."


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", type=int, choices=[1, 2, 3])
    ap.add_argument("--seed", type=int, default=1, help="another number = a real repeat, with other random choices")
    args = ap.parse_args()
    if not SERVER.exists() or not MODEL.exists():
        sys.exit("Dory isn't set up yet. Run this first:  python test_stack/dory/setup_dory.py")
    free_gpu()
    done = []
    for loops, thinking in [SETTINGS[args.only - 1]] if args.only else SETTINGS:
        model = Dory(loops, thinking, seed=args.seed)
        if args.seed != 1:
            model.name += f" · seed {args.seed}"
        print(f"\n🐟 {model.name}\n")
        try:
            with model:
                items, secs = run(model)
        except KeyboardInterrupt:
            print("\nStopped. The rounds that finished are saved.")
            break
        except ModelError as e:
            print(f"🛑 {e}\n   Paste this to Claude.")
            continue
        if any(x["outcome"] != "error" for x in items.values()):
            done.append((model.name, items, secs))
            with contextlib.redirect_stdout(io.StringIO()):
                scoreboard.finish("coding", f"{model.name} (potions 1)", items)
    if not done:
        sys.exit("\nNothing could be tested.")
    print(f"\n{'':32} {'RIGHT':>8} {'SILENT WRONG':>13} {'TOKENS / RIGHT':>14} {'TIME / TASK':>13}")
    qwen = rival(scoreboard.load())
    q = row(f"{RIVAL} (your last run)", qwen) if qwen else None
    best = max(((row(name, items, secs), -secs, name) for name, items, secs in done))
    print(f"\n{verdict(q, best[0], best[2])}")


if __name__ == "__main__":
    main()
