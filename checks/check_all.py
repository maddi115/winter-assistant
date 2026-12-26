#!/usr/bin/env python
"""Runs every test. No AI, no internet, only made-up messages. About 5 minutes.

  python checks/check_all.py
"""
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TESTS = """checks/test_backup.py truth-steering-wheel/test_wheel.py decision-model-branch/test_engine.py decision-model-branch/test_pile.py decision-model-branch/test_tui.py wither-storm/test_storm.py
autonomous/test_autonomous.py truth-test/test_truth_test.py test_stack/joined/test_offline.py test_stack/test_brain_offline.py test_stack/test_offline.py
test_stack/dory/test_offline.py tests/test_transport_offline.py tests/test_cabinet_system.py tests/test_graph_memory.py tests/test_fixed_tests.py""".split()


def main():
    good, bad = 0, []
    for t in TESTS:
        start = time.time()
        r = subprocess.run([sys.executable, str(ROOT / t)], cwd=ROOT, capture_output=True, text=True)
        said = re.findall(r"(\d+) passed", r.stdout + r.stderr)
        good += int(said[-1]) if said else 0
        print(f"{'❌' if r.returncode else '✅'} {t:44} {said[-1] if said else '?':>4} passed  {time.time() - start:3.0f}s", flush=True)
        if r.returncode:
            bad.append(t)
            lines = [x for x in r.stdout.splitlines() if "❌" in x] or (r.stderr or r.stdout).splitlines()[-4:]
            print("\n".join("     " + x.strip()[:220] for x in lines[:8]))
    print(f"\n{'❌ ' + str(len(bad)) + ' files with problems' if bad else '✅ Everything works'}: {good:,} checks passed")
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
