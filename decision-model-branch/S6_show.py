"""S6 - show it. The real sentences, joined with small fixed words, then the fight and the trail.

NEVER_FORGET.md, rule 5: and / but / if you mean (date). Never "because" or "so": that would claim a reason you never gave.
"""
from dataclasses import replace

import pink
import S2_find
import S4_bar
import trail
from core import colors
from test_stack.brain import motor
from transport.packer import cosmetic
from transport.verdict import polarity

AND, BUT, IF = "and", "but", "if you mean"
MONTH = "January February March April May June July August September October November December".split()


def month(day):
    """2025-06-15 -> June 2025"""
    return f"{MONTH[int(day[5:7]) - 1]} {day[:4]}" if len(day) >= 7 else "back then"


def joints(lines, stuck=(), sides=()):
    """The small word in front of every line after the first. Rules only. lines = [(text, day)]
    stuck = lines that go on where the one before was cut off. Those need no word. sides = +1 or -1 for every line, if that's known already (E7)."""
    out, felt = [], None                                     # felt = the last line that says yes or no about something
    for n, (text, day) in enumerate(lines):
        p = sides[n] if sides else polarity(text)
        if n in stuck:
            out.append("")
        elif n:
            against = felt and p * felt[0] < 0
            out.append((IF if felt[1][:7] != day[:7] and felt[1] and day else BUT) if against else AND)
        if p:
            felt = (p, day)
    return out


def connect(lines, paint=lambda x: x, stuck=(), words=None, sides=(), low=False):
    """[(text, day)] -> 'I love hiking [1], and I wanna go more [2].' Every sentence is real, only the joints are ours.
    words = {place: the one word you typed right after that line, because it was cut off}   low = it goes on after "Well," so no capital letter"""
    small, out, words = joints(lines, stuck, sides), [], words or {}
    for n, (text, day) in enumerate(lines):
        real = cosmetic(text).rstrip(".")
        before, after = small[n - 1] if n else "", small[n] if n < len(small) else ""
        if IF in small and (not n or before == IF):
            lead = f"If you mean {month(day)}: "
        else:
            lead = f"{before} " if before else ""
            if (n or low) and real[1:2].islower() and real[:1].isupper():
                real = real[0].lower() + real[1:]
        half = f" {paint(words[n])}" if n in words else ""
        out.append(f"{lead}{paint(real)} [{n + 1}]{half}{'' if n + 1 in stuck else ',' if after in (AND, BUT) else '.'}")
    return " ".join(out)


def without(text, numbers):
    """Takes away the 🧵 blocks of these numbers: that chat is already shown at the line before it."""
    out, skip = [], False
    for x in text.split("\n"):
        plain = colors.strip(x).strip()
        if plain.startswith("🧵 ["):
            skip = int(plain[3:].split("]")[0]) in numbers
        elif plain.startswith("["):
            skip = False
        if not skip:
            out.append(x)
    return "\n".join(out)


def nothing(thrown):
    """What to say when there's no answer. It's always what really happened, never "I never said that"."""
    checks = {c for c, _ in thrown.values()}
    if "T5" in checks:
        return "Not sure. The lines I found are ones you said are wrong."
    if checks and checks <= {"H4", "E5"}:
        return "Not sure. What I found was only half a sentence, or it didn't really say anything."
    if checks and checks <= {"T2"}:
        return "Not sure. I found something about it, but not from the time you asked about."
    return "Not sure. I couldn't find anything I've said that answers that."


def only_my_side(res, name):
    """"what did viewer5 say?": Winter has your messages, not theirs. So she says that first."""
    have = f"I only have what I typed, not what {name} said."
    if not res.used_ids:
        return replace(res, text=f"{have} And I couldn't find anything I said about {name}.", display="")
    say = lambda x: f"{have} What I said about {name}: {x}" if x else x
    return replace(res, text=say(res.text), display=say(res.display))


def from_note(quotes, start=0, paint=lambda x: x):
    """[(line, what it hangs under, the note's name)] -> 'My notes say, under "things i hate": yogurt [1].' Never "I said": a note can be something you copied."""
    out, last = [], None
    for n, (said, above, name) in enumerate(quotes, start + 1):
        where = f'under "{above}"' if above else ""
        lead = ", ".join(x for x in ("" if name == last else f"My note {name} says", where) if x) or "and"
        out.append(f"{lead[0].upper() + lead[1:]}: {paint(said.rstrip('.'))} [{n}].")
        last = name
    return " ".join(out)


def words(reads, stack, n=80):
    """The best line of a stack, short enough to show next to its bar."""
    return motor.short(motor.said(reads(stack.top.item)), n)


def rounds(fights, words, meant=lambda points: None):
    """Every round: the two best stacks, head to head. words(item) gives the line. meant(points) = how often a bar this full was right."""
    out = []
    for n, f in enumerate(fights, 1):
        room = max(map(len, f.names))
        out.append(f"   {f.about}" if f.about else f"   round {n}  " + colors.dim(("+ " if n > 1 else "") + S2_find.SAYS[n]))
        for name, s in zip(f.names, f.stacks[:2]):
            more = f"  (+{len(s.hits) - 1} more)" if len(s.hits) > 1 else ""
            sure = f"{round(100 * s.chance)}%  " if s.chance is not None else ""
            full = pink.bar(s.points / 10, 10) if colors.ENABLED else S4_bar.draw(s.points)
            out.append(f"     {name:{room}} {full}  " + colors.dim(f'{sure}"{motor.short(motor.said(words(s.top.item)), 52)}"{more}'))
    if fights and fights[-1].winner:
        f = fights[-1]
        end = {S4_bar.WINS: f"{f.names[0]} wins", S4_bar.TIE: "a tie", S4_bar.WEAK: f"{f.names[0]} is ahead" + (", but thin" if f.winner.points < S4_bar.FULL else "")}.get(f.says, "")
        if end:
            out.append("   " + colors.dim(f"{end}: " + " · ".join(f.winner.why)))
        known = meant(f.winner.points)
        if known:
            out.append("   " + colors.dim(f"with a bar this full, the answer was right {known[0]} of {known[1]} times in the truth test"))
    return out


def away(thrown, shown=()):
    """At most 3 lines that were thrown out, the ones you'd want to know about first."""
    order = sorted(((a, c, w) for a, (c, w) in thrown.items() if a not in shown), key=lambda x: {"T5": 0, "T2": 1}.get(x[1], 2))
    return ["   " + colors.dim(f"↩ steered away from {a or 'a line'}: {w}") for a, c, w in order[:3]]


def steps(path):
    return "   " + colors.dim("trail: " + trail.short(path) + "   (type: trail)")
