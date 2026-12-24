#!/usr/bin/env python
"""Stops Winter's own time, even in the middle of a job.   python autonomous/stop.py"""
import json
import os
import signal
import sys
import time
from pathlib import Path

SPACE = Path(__file__).resolve().parent / "her_space"
NIGHT = "night.json"                                         # autonomous mode (night.py), which starts the others


def born(pid):
    """When this program started. A number can be used again by another program, but not with the same start."""
    return Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[19]


def running(space=SPACE, name="running.json"):
    """Her process number if she's really running, else 0. Never the number of some other program."""
    try:
        d = json.loads((Path(space) / name).read_text())
        return int(d["pid"]) if born(int(d["pid"])) == d["born"] else 0
    except (OSError, ValueError, KeyError, TypeError, IndexError):
        return 0


def main():
    night = running(name=NIGHT)
    if night:                                                # it stops what's running in it, and saves the test
        os.kill(night, signal.SIGTERM)
        for _ in range(150):
            if not running(name=NIGHT):
                print("🌙 She stopped.")
                return
            time.sleep(0.2)
    pid = running()
    if not pid:
        print("She isn't running.")
        return
    (SPACE / "STOP").write_text("stop")
    for _ in range(50):
        if not running():
            print("🌙 She stopped.")
            return
        time.sleep(0.2)
    os.kill(pid, signal.SIGKILL)                             # she didn't listen for 10 seconds
    (SPACE / "running.json").unlink(missing_ok=True)
    (SPACE / "STOP").unlink(missing_ok=True)
    print("🌙 She didn't answer, so I turned her off.")


if __name__ == "__main__":
    sys.exit(main())
