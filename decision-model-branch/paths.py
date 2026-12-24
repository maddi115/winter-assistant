"""Where everything is. Importing this makes Winter, the wheel and the engine findable from any folder."""
import os
import sys
from pathlib import Path

os.environ.setdefault("LANCEDB_LOG", "error")     # the database's own warnings would cut through the pink bar. Real errors still show

ENGINE = Path(__file__).resolve().parent
ROOT = ENGINE.parent
WHEEL = ROOT / "truth-steering-wheel"
ALONE = ROOT / "autonomous"
TEST = ROOT / "truth-test"
HER_SPACE = ALONE / "her_space"                   # the only place she can write when she's alone
TRAILS = ENGINE / "trails"

for p in (TEST, ENGINE, WHEEL, ROOT):             # ROOT ends up first
    if str(p) in sys.path:
        sys.path.remove(str(p))
    sys.path.insert(0, str(p))


def addresses():
    """{address: (file, job)} from addresses.txt"""
    out = {}
    for line in (ENGINE / "addresses.txt").read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            name, file, job = line.split(None, 2)
            out[name] = (file, job.strip())
    return out
