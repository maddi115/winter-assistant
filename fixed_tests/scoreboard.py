#!/usr/bin/env python
"""Saves every run and says if Winter got better or worse.

  python fixed_tests/scoreboard.py        -> every saved run, newest last
"""
import json
import time
from collections import defaultdict
from pathlib import Path

HISTORY = Path(__file__).resolve().parent / "results" / "history.jsonl"

RIGHT = {"right", "right_healed"}
WRONG = {"silent_wrong"}
SKIPPED = {"error"}            # the model never answered (no internet, limit reached): not its fault


def by_type(items):
    """items: {id: {"type": .., "outcome": ..}} -> {type: {right, silent, total}}"""
    out = defaultdict(lambda: {"right": 0, "silent": 0, "total": 0})
    for it in items.values():
        if it["outcome"] in SKIPPED:
            continue
        t = out[it["type"]]
        t["total"] += 1
        t["right"] += it["outcome"] in RIGHT
        t["silent"] += it["outcome"] in WRONG
    return dict(out)


def load(path=None):
    path = Path(path or HISTORY)
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def save(run, path=None):
    path = Path(path or HISTORY)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(run) + "\n")


def last_like(run, runs):
    """The newest earlier run of the same test with the same model and settings."""
    same = [r for r in runs if r["suite"] == run["suite"] and r["model"] == run["model"]]
    return same[-1] if same else None


def compare(old, new):
    """Only looks at tests that both runs finished, with the same right answer."""
    ids = [i for i, it in new["items"].items() if i in old["items"]
           and it["outcome"] not in SKIPPED and old["items"][i]["outcome"] not in SKIPPED
           and it.get("expect") == old["items"][i].get("expect")]
    a = by_type({i: old["items"][i] for i in ids})
    b = by_type({i: new["items"][i] for i in ids})
    broke = [i for i in ids if old["items"][i]["outcome"] in RIGHT and new["items"][i]["outcome"] not in RIGHT]
    fixed = [i for i in ids if old["items"][i]["outcome"] not in RIGHT and new["items"][i]["outcome"] in RIGHT]
    worse = [t for t in b if b[t]["right"] < a[t]["right"] or b[t]["silent"] > a[t]["silent"]]
    better = [t for t in b if t not in worse
              and (b[t]["right"] > a[t]["right"] or b[t]["silent"] < a[t]["silent"])]
    verdict = "WORSE" if worse else "BETTER" if better else "SAME"
    return {"verdict": verdict, "worse": worse, "better": better, "broke": broke, "fixed": fixed, "shared": len(ids)}


def table(items):
    rows = by_type(items)
    print(f"\n{'TYPE':10} {'RIGHT':>8} {'SILENT WRONG':>14}")
    for t, r in rows.items():
        print(f"{t:10} {r['right']:>4}/{r['total']:<3} {r['silent'] or '-':>14}")
    if rows:
        print(f"{'all':10} {sum(r['right'] for r in rows.values()):>4}/{sum(r['total'] for r in rows.values()):<3} "
              f"{sum(r['silent'] for r in rows.values()) or '-':>14}")
    skipped = sum(it["outcome"] in SKIPPED for it in items.values())
    if skipped:
        print(f"\nNot scored: {skipped} (the model didn't answer)")


def finish(suite, model, items, extra=None, path=None):
    """Print the table, compare with last time, save. Returns the comparison (or None the first time)."""
    run = {"time": time.strftime("%Y-%m-%d %H:%M"), "suite": suite, "model": model, "items": items, **(extra or {})}
    table(items)
    if all(it["outcome"] in SKIPPED for it in items.values()):
        print("\nNothing was scored, so nothing was saved.")
        return None
    old = last_like(run, load(path))
    save(run, path)
    if not old:
        print("\nFirst run saved. The next run gets compared to this one.")
        return None
    c = compare(old, run)
    print(f"\nCompared to {old['time']}, on {c['shared']} shared tests: {c['verdict']}")
    for label, names in (("Worse at", c["worse"]), ("Better at", c["better"]),
                         ("Newly broken", c["broke"]), ("Newly fixed", c["fixed"])):
        if names:
            print(f"  {label}: {', '.join(names)}")
    if c["verdict"] == "WORSE":
        print("  Don't keep this change until the types above are back up.")
    return c


def main():
    runs = load()
    if not runs:
        print("No runs saved yet.")
        return
    types = {}
    for r in runs:
        types.setdefault(r["suite"], [])
        types[r["suite"]] += [t for t in by_type(r["items"]) if t not in types[r["suite"]]]
    for suite, cols in types.items():
        print(f"\n{suite.upper()}   (right/total, ! = silent wrong)")
        print(f"{'when':17} {'model':34} " + " ".join(f"{c:>9}" for c in cols))
        for r in (x for x in runs if x["suite"] == suite):
            b = by_type(r["items"])
            cells = [f"{b[c]['right']}/{b[c]['total']}" + (f" {b[c]['silent']}!" if b[c]["silent"] else "")
                     if c in b else "-" for c in cols]
            print(f"{r['time']:17} {r['model'][:34]:34} " + " ".join(f"{c:>9}" for c in cells))


if __name__ == "__main__":
    main()
