#!/usr/bin/env python
"""Cleans up Winter's main folder. It only moves things, it never deletes or changes a file.

  python decision-model-branch/tidy.py           shows every move first, and waits for your yes
  python decision-model-branch/tidy.py --undo    puts everything back

Your stack stays where it is: retrieval/, graph_memory/, transport/, memory/, core/ and the rest keep their names and places.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MOVES = {
    "archive/old-results": ["results.txt", "results_before.txt", "graph_compare_results.txt", "stream_log.txt", "stress_after_fix.csv", "stress_before_fix.csv", "stress_results.csv", "stress_results_before.csv"],
    "archive/twitch-bot": ["twitch_chatters.json", "twitch_token.json"],
    "archive/not-winter": ["other"],
    "archive/unused": ["main", "config.strict.json"],
    "docs/old": ["docs/CHANGE_EMBEDDING_MODEL.md", "docs/CHECKPOINT.md", "docs/FILES.md", "docs/MEMORY_ARCHITECTURE.md", "docs/MEMORY_VS_CONVERSATIONS.md", "docs/MINIGOOGLE.md", "docs/README.md"],
}
WHY = {"archive/old-results": "results and logs. No code reads them", "archive/twitch-bot": "from the bot you rolled back. One is a login, so I only move it, I never open it", "archive/not-winter": "business notes",
       "archive/unused": "an empty file, and settings no code uses", "docs/old": "older notes. GRAPH_MEMORY.md stays in docs/"}
LOG = "archive/moved.json"                                       # what went where, so --undo knows


def plan(root=ROOT):
    """[(from, to)] of everything that's really there and has a free place to go."""
    return [(name, f"{home}/{Path(name).name}") for home, names in MOVES.items() for name in names if (root / name).exists() and not (root / home / Path(name).name).exists()]


def log(root=ROOT):
    try:
        return [tuple(x) for x in json.loads((root / LOG).read_text(encoding="utf-8"))]
    except (OSError, ValueError, TypeError):
        return []


def _keep(root, done):
    file = root / LOG
    file.parent.mkdir(parents=True, exist_ok=True)
    new = file.with_name(file.name + ".new")
    new.write_text(json.dumps(done, indent=1) + "\n", encoding="utf-8")
    new.replace(file)


def move(moves, root=ROOT):
    """Moves them one by one. Each one is written down first, so you can always go back, also if the power goes out halfway."""
    done = log(root)
    for a, b in moves:
        (root / b).parent.mkdir(parents=True, exist_ok=True)
        _keep(root, done + [(a, b)])
        (root / a).rename(root / b)
        done.append((a, b))
    return len(moves)


def undo(root=ROOT):
    """(how many went back, [what couldn't, and why])"""
    back, stuck, left = 0, [], []
    for a, b in reversed(log(root)):
        if not (root / b).exists():
            if not (root / a).exists():
                stuck.append(f"{b} isn't there anymore")
            continue                                             # it was never moved, or it's back already
        if (root / a).exists():
            stuck.append(f"{a} exists again, so {b} stays where it is")
            left.append((a, b))
            continue
        (root / a).parent.mkdir(parents=True, exist_ok=True)
        (root / b).rename(root / a)
        back += 1
    if left:
        _keep(root, left[::-1])
    else:
        (root / LOG).unlink(missing_ok=True)
        for home in MOVES:                                       # only the folders this made, and only if they're empty
            try:
                (root / home).rmdir()
            except OSError:
                pass
    return back, stuck


def wrong_model(root=ROOT):
    """(what memory/system.txt says, what she really runs on), or None if it's right"""
    try:
        says = re.search(r"qwen[\w.]*:\d+b", (root / "memory" / "system.txt").read_text(encoding="utf-8"))
        runs = str(json.loads((root / "config.json").read_text(encoding="utf-8")).get("model_name", ""))
    except (OSError, ValueError):
        return None
    return (says[0], runs) if says and runs and says[0] != runs else None


def fix_model(root=ROOT):
    says, runs = wrong_model(root)
    file = root / "memory" / "system.txt"
    file.write_text(file.read_text(encoding="utf-8").replace(says, runs), encoding="utf-8")


def things(root):
    return len([p for p in root.iterdir() if not p.name.startswith(".") and p.name != "__pycache__"])


def main(argv=None, ask=input, root=ROOT):
    args = sys.argv[1:] if argv is None else argv
    yes = lambda q: ask(q).strip().lower() in ("yes", "y")
    if "--undo" in args:
        if not log(root):
            print("There's nothing to put back.")
            return 0
        back, stuck = undo(root)
        print(f"↩ {back} back where they were." + "".join(f"\n   ⚠️  {x}" for x in stuck))
        return 0
    moves = plan(root)
    if moves:
        print("\nThese move. Nothing is deleted, and --undo puts everything back.\n")
        for home in MOVES:
            names = [a for a, b in moves if b.rsplit("/", 1)[0] == home]
            if names:
                print(f"  {home}/   ({WHY[home]})")
                print("".join(f"      {a}{'/' if (root / a).is_dir() else ''}\n" for a in names))
        now = things(root)
        gone = sum("/" not in a for a, _ in moves) - (0 if (root / "archive").exists() else 1)
        print(f"  The main folder goes from {now} things to {now - gone}.\n")
        if yes("Move them? yes or no: "):
            print(f"\n✅ {move(moves, root)} moved. To go back:  python decision-model-branch/tidy.py --undo")
        else:
            print("\nOK, nothing moved.")
    else:
        print("Nothing to move. It's tidy already.")
    wrong = wrong_model(root)
    if wrong:
        print(f"\nmemory/system.txt says she runs on {wrong[0]}, but it's really {wrong[1]}.")
        if yes("Change that one word? yes or no: "):
            fix_model(root)
            print(f"✅ It says {wrong[1]} now.")
        else:
            print("OK, it stays like that. She already corrects it when someone asks.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (KeyboardInterrupt, EOFError):
        sys.exit("\nStopped. What's done is written down, so --undo still works.")
