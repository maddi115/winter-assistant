"""P5 - two pickers, one pile. They get the same lines with the same evidence, at the same time, and don't see each other's pick.

  both pick the same line      that's the answer
  they pick different lines    those two lines go head to head, and the evidence bar decides
  only one of them picks       it counts if the bar behind that line is at least half full
  both say none                she looks again, in a new way

NEVER_FORGET.md, rule 1: truth against truth. The pickers only give numbers. The evidence of your stack has the last word.
"""
import threading
from dataclasses import dataclass

from only_picks import OnlyPicks
from picker import P1_choose
from S5_pick import MOST, NONE, PICKED, SILENT

HALF = 5                                     # a bar goes from 0 to 10


@dataclass(frozen=True)
class Ballot:
    who: str
    what: str                                # picked, none, no answer
    numbers: tuple = ()


@dataclass
class Verdict:
    what: str
    numbers: tuple = ()
    how: str = ""                            # in plain words, for /details
    agreed: bool = False                     # two pickers, the same answer: no need to check it again
    hits: list = ()                          # the lines behind the numbers. The engine fills this in


def two(llm):
    """Do two pickers pick now?"""
    p = P1_choose.picker(llm)
    return bool(p is not None and p.pair())


def ask(llm, one):
    """one(llm) asks a single picker and gives (what, numbers). Two pickers are asked at the same time, so it takes as long as the slowest one."""
    p = P1_choose.picker(llm)
    pair = p.pair() if p is not None else None
    if not pair:
        what, numbers = one(llm)
        return [Ballot(p.used[-1]["who"] if p is not None and p.used else P1_choose.who(llm), what, tuple(numbers))]
    online, got = pair[0], {}

    def far():
        try:
            got["far"] = one(OnlyPicks(online))
        except Exception:
            got["far"] = (SILENT, ())
        except BaseException as e:                               # the truth test wants to stop
            got["stop"] = e
    wait = threading.Thread(target=far, daemon=True)
    wait.start()
    try:
        near = one(OnlyPicks(pair[1]))
    finally:
        wait.join()
    if "stop" in got:
        raise got["stop"]
    return [Ballot(online.name, got["far"][0], tuple(got["far"][1])), Ballot(pair[1].name, near[0], tuple(near[1]))]


def decide(ballots, bar, many=False, least=HALF):
    """What the ballots mean. bar[n] = how full the evidence bar behind line n is. many = the question asks for a list.
    least = how full it has to be if only one of them picks a line."""
    said = [b for b in ballots if b.what != SILENT]
    if not said:
        return Verdict(SILENT)
    if len(said) == 1:
        b = said[0]
        quiet = next((x.who for x in ballots if x.what == SILENT), "")
        return Verdict(b.what, b.numbers, f"{b.who} picked" + (f", {quiet} didn't answer" if quiet else "") if b.what == PICKED else f"{b.who}: none of them fits")
    a, b = said
    if a.what == b.what == NONE:
        return Verdict(NONE, how=f"{a.who} and {b.who}: none of them fits", agreed=True)
    if NONE in (a.what, b.what):
        yes, no = (a, b) if a.what == PICKED else (b, a)
        good = tuple(n for n in yes.numbers if bar[n] >= least)
        if good:
            return Verdict(PICKED, good, f"{yes.who} picked it, {no.who} said none. The bar is {bar[good[0]]} of 10, so it counts")
        return Verdict(NONE, how=f"only {yes.who} picked one, and the bar behind it is {bar[yes.numbers[0]]} of 10. That's too thin")
    place = lambda n: sum(x.numbers.index(n) if n in x.numbers else MOST for x in (a, b))
    same = sorted((n for n in a.numbers if n in b.numbers), key=lambda n: (place(n), -bar[n], n))
    if same:
        more = sorted({n for x in (a, b) for n in x.numbers if n not in same and bar[n] >= HALF}, key=lambda n: (-bar[n], n)) if many else []
        return Verdict(PICKED, tuple((same + more)[:MOST]), f"{a.who} and {b.who} both picked it", True)
    x, y = a.numbers[0], b.numbers[0]
    if bar[x] == bar[y]:
        return Verdict(PICKED, (x, y), f"{a.who} and {b.who} picked different lines, and both bars are {bar[x]} of 10. So you get both")
    best, by, other = (x, a, y) if bar[x] > bar[y] else (y, b, x)
    return Verdict(PICKED, (best,), f"{a.who} and {b.who} picked different lines. The bar decided for {by.who}: {bar[best]} against {bar[other]}")
