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
JUDGE = ("how well it answers", "same meaning", "rare words", "found in 2 ways", "has your words", "the lines around it", "how long it is", "all searches together")
START = "start"                                    # where the bar is before any evidence


@dataclass(frozen=True)
class Settings:
    rounds: int = 3                                # ways of looking, at most
    votes: int = 1                                 # how often Qwen is asked. 3 = the majority wins
    stasis: bool = False                           # a line that's good in every search beats one that's only good in one
    learned: tuple = ()                            # (start, one number for each piece of evidence), or () = my first guesses
    bars: tuple = ()                               # what a bar meant in the truth test: ((from, to, times right, times seen), ...). Only shown, never used
    once: bool = False                             # a line that 2 searches found is still one source, so that gives no extra points
    wins: bool = False                             # Qwen sees 1 or 2 past right answers before he picks
    notes: bool = True                             # your notes are in the fight too, next to your messages
    judge: tuple = ()                              # the tiny judge puts the lines in order (judge/): one number for each of JUDGE, or () = off
    fixes: bool = True                             # v8: "buy" also finds "bought", Qwen isn't asked about dates he can't see, and a word you never used needs a really good line
    stack: bool = True                             # your whole stack is on the pile and fills the evidence bar (stack/)
    off: tuple = ()                                # parts of your stack that are switched off. Only the truth test does that
    show: bool = True                              # the pickers see the evidence behind every line
    heal: bool = True                              # every picked line is checked: half sentences and empty ones are finished or dropped (healing/H4_check.py)


def of(d):
    """Settings from saved ones (asdict). What wasn't there yet when they were saved is how it starts now."""
    fit = lambda x: tuple(map(fit, x)) if isinstance(x, (list, tuple)) else x
    return Settings(**{k: fit(v) for k, v in d.items() if k in Settings.__dataclass_fields__ and k != "off"})


def load(file=FILE):
    """Never stops Winter: a missing or broken file is just the numbers I started with."""
    try:
        d = json.loads(file.read_text(encoding="utf-8"))
        numbers = d.get("learned") or {}
        learned = tuple(float(numbers[k]) for k in (START, *EVIDENCE)) if numbers else ()
        judge = tuple(float(d["judge"][k]) for k in JUDGE) if d.get("judge") else ()
        rounds, votes = int(d.get("rounds", 3)), int(d.get("votes", 1))
        if not (1 <= rounds <= 3 and votes in (1, 3) and all(math.isfinite(x) for x in learned + judge)):
            return Settings()
        bars = tuple(tuple(int(x) for x in b) for b in d.get("bars", ()) if len(b) == 4)
        return Settings(rounds, votes, bool(d.get("stasis", False)), learned, bars, bool(d.get("once", False)), bool(d.get("wins", False)), bool(d.get("notes", True)),
                        judge, bool(d.get("fixes", True)), bool(d.get("stack", True)), (), bool(d.get("show", True)), bool(d.get("heal", True)))
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return Settings()


def meant(s, points):
    """How often a bar this full was right in the truth test: (right, seen), or None if that isn't known well enough."""
    return next(((right, seen) for a, b, right, seen in s.bars if a <= points <= b and seen >= 8), None)


def save(s, why="", file=FILE):
    d = {"why": why, "rounds": s.rounds, "votes": s.votes, "stasis": s.stasis, "once": s.once, "wins": s.wins, "notes": s.notes, "fixes": s.fixes,
         "stack": s.stack, "show": s.show, "heal": s.heal,
         "judge": {k: round(x, 4) for k, x in zip(JUDGE, s.judge)},
         "learned": {k: round(x, 4) for k, x in zip((START, *EVIDENCE), s.learned)}, "bars": [list(b) for b in s.bars]}
    new = file.with_suffix(".new")
    new.write_text(json.dumps(d, indent=2) + "\n", encoding="utf-8")
    new.replace(file)
