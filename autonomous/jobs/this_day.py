"""This day: something you said on this day, one or more months or years ago."""
import words
from A4_check import HARD

NAME, EVERY = "this_day", 20
MOST = 40


def look(world):
    """Messages from the same day of the month, best first."""
    now, used = world.now(), set(world.state.get("used", {}).get(NAME, []))
    today = f"{now:%Y-%m-%d}"
    there = [m for m in world.messages if m.day[8:10] == today[8:10] and m.day[:7] < today[:7] and m.addr and m.addr not in used
             and 6 <= len(words.clean(m.text).split()) <= MOST and not m.text.strip().endswith("?") and words.topics(m.text) and not HARD.search(m.text)]
    same = [m for m in there if m.day[5:7] == today[5:7]]                        # exactly a year ago is even better
    return sorted(same or there, key=lambda m: (-len(words.topics(m.text)), m.when))


def ago(day, now):
    months = (now.year - int(day[:4])) * 12 + now.month - int(day[5:7])
    years, left = divmod(months, 12)
    parts = [words.count(years, "year")] * bool(years) + [words.count(left, "month")] * bool(left)
    return " and ".join(parts)


def do(world, found):
    from jobs import Note, quote
    m = found[0]
    return Note(f"{ago(m.day, world.now())} ago today, you said", [quote(m)], [(m.addr, m.text)], used=[m.addr])
