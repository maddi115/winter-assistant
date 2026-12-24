"""What's switched on. Without settings.json, it's the numbers I started with.

The truth test writes settings.json, and only for something that clearly helped:   python truth-test/run.py
To go back:                                                                         python truth-test/run.py --undo
"""
import json
import math
from dataclasses import dataclass

from paths import ENGINE

FILE = ENGINE / "settings.json"
# the pieces of evidence behind a line, in the order the learned numbers are kept (S4_bar.py measures them)
EVIDENCE = ("how well it answers", "found in 2 ways", "said on other days", "won the last round too", "a newer one says the opposite",
            "probability stasis")
START = "start"                                    # where the bar is before any evidence


@dataclass(frozen=True)
class Settings:
    rounds: int = 3                                # ways of looking, at most
    votes: int = 1                                 # how often Qwen is asked. 3 = the majority wins
    stasis: bool = False                           # a line that's good in every search beats one that's only good in one
    learned: tuple = ()                            # (start, one number for each piece of evidence), or () = my first guesses
    bars: tuple = ()                               # what a bar meant in the truth test: ((from, to, times right, times seen), ...). Only shown, never used


def load(file=FILE):
    """Never stops Winter: a missing or broken file is just the numbers I started with."""
    try:
        d = json.loads(file.read_text(encoding="utf-8"))
        numbers = d.get("learned") or {}
        learned = tuple(float(numbers[k]) for k in (START, *EVIDENCE)) if numbers else ()
        rounds, votes = int(d.get("rounds", 3)), int(d.get("votes", 1))
        if not (1 <= rounds <= 3 and votes in (1, 3) and all(math.isfinite(x) for x in learned)):
            return Settings()
        bars = tuple(tuple(int(x) for x in b) for b in d.get("bars", ()) if len(b) == 4)
        return Settings(rounds, votes, bool(d.get("stasis", False)), learned, bars)
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return Settings()


def meant(s, points):
    """How often a bar this full was right in the truth test: (right, seen), or None if that isn't known well enough."""
    return next(((right, seen) for a, b, right, seen in s.bars if a <= points <= b and seen >= 8), None)


def save(s, why="", file=FILE):
    d = {"why": why, "rounds": s.rounds, "votes": s.votes, "stasis": s.stasis,
         "learned": {k: round(x, 4) for k, x in zip((START, *EVIDENCE), s.learned)}, "bars": [list(b) for b in s.bars]}
    new = file.with_suffix(".new")
    new.write_text(json.dumps(d, indent=2) + "\n", encoding="utf-8")
    new.replace(file)
