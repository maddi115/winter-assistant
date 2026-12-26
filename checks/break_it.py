#!/usr/bin/env python
"""Are the tests any good? Breaks one thing at a time, in a copy, and looks if a test notices. Your own files are never changed.

  python checks/break_it.py --list          every break, with its number
  python checks/break_it.py S0_question     only the ones in that file (or type numbers: 12 40)
  python checks/break_it.py                 all of them. That takes over an hour
  python checks/break_it.py --fresh         are all the lines to break still in the code? Takes a second

Did you change a line that's in breaks.py? Then update it there. Did you add something new? Then add a break for it.
"""
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from breaks import BREAKS

ROOT = Path(__file__).resolve().parent.parent
PRIVATE = shutil.ignore_patterns(".git", "venv", "__pycache__", "brain_data", "results", "trails", "her_space", "answer_key", "*.lance", "graph_db", "conversations_fallback", "from_backup", ".env*", "picker.json",
                                 "settings.json", "archive", "twitch_*.json", "what_I_learned", "storm_data")


def one(n):
    what, file, test, line, broken = BREAKS[n]
    with tempfile.TemporaryDirectory() as t:
        copy = Path(t) / "winter"
        shutil.copytree(ROOT, copy, ignore=PRIVATE)
        text = (copy / file).read_text(encoding="utf-8")
        if line not in text:
            return n, "?? gone", "that line isn't in the code anymore: update breaks.py"
        (copy / file).write_text(text.replace(line, broken, 1), encoding="utf-8")
        r = subprocess.run([sys.executable, str(copy / test)], cwd=copy, capture_output=True, text=True)
    bad = [x.strip()[2:120] for x in r.stdout.splitlines() if "❌" in x]
    return n, "noticed" if r.returncode else "NOT NOTICED", bad[0] if bad else ""


def main():
    want = sys.argv[1:]
    if want == ["--list"]:
        return print("\n".join(f"{n:4} {b[1]:46} {b[0]}" for n, b in enumerate(BREAKS)))
    if want == ["--fresh"]:
        gone = [f"{n} {b[0]}" for n, b in enumerate(BREAKS) if b[3] not in (ROOT / b[1]).read_text(encoding="utf-8")]
        print("\n".join(gone) or f"✅ all {len(BREAKS)} are still in the code")
        sys.exit(bool(gone))
    pick = [n for n, b in enumerate(BREAKS) if not want or any(w == str(n) or (not w.isdigit() and w in b[1]) for w in want)]
    missed = 0
    with ThreadPoolExecutor(2) as ex:
        for n, how, why in ex.map(one, pick):
            missed += how != "noticed"
            print(f"{'✅' if how == 'noticed' else '❌'} {how:12} {n:3} {BREAKS[n][0]}" + (f"\n{'':20}{why}" if why else ""), flush=True)
    print(f"\n{len(pick) - missed} of {len(pick)} noticed")
    sys.exit(bool(missed))


if __name__ == "__main__":
    main()
