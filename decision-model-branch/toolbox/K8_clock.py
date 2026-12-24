"""K8 - the time, the date, and how many days until something. From this PC's clock."""
import re
from datetime import date

ADDRESS, NEEDS = "K8", False
SAYS = "the time, today's date, or how many days until a date"

NOW = re.compile(r"^(?:so |yo |hey )?(?:what|whats)(?: is)?(?: the)? (?:time|date|day)(?: is it| is today| today)?(?: right now| rn| now| today)?$|^what (?:time|day|date) is it(?: right now| rn| now| today)?$")
UNTIL = re.compile(r"\b(?:how many days|how long|days)(?: is it| are there| left)? (?:until|till|til|to|before) (?P<x>.+)$")
KNOWN = {"christmas": (12, 25), "xmas": (12, 25), "christmas eve": (12, 24), "new year": (1, 1), "new years": (1, 1), "new years eve": (12, 31),
         "halloween": (10, 31), "valentines": (2, 14), "valentines day": (2, 14), "independence day": (7, 4)}


def match(q, text, before):
    if NOW.match(q):
        return ""
    m = UNTIL.search(q)
    return m["x"] if m and when(m["x"], date.today()) else None


def when(x, today):
    """The next time this date comes up, or None."""
    from test_stack.brain.thalamus import MONTHS
    x = re.sub(r"(?<=\d)(?:st|nd|rd|th)\b", "", x.strip())
    md, year = KNOWN.get(x), None
    m = re.fullmatch(r"([a-z]+) (\d{1,2})(?: (20\d\d))?|(\d{1,2}) ([a-z]+)(?: (20\d\d))?|(20\d\d) (\d{1,2}) (\d{1,2})", x)
    if m:
        a, b, y1, c, d, y2, y3, mo, da = m.groups()
        month = MONTHS.get(a or d or "", 0) if (a or d) else int(mo)
        md, year = (month, int(b or c or da)), y1 or y2 or y3
    if not md or not md[0]:
        return None
    try:
        if year:
            return date(int(year), *md)
        for y in range(today.year, today.year + 9):           # february 29 can take a few years
            try:
                d = date(y, *md)
            except ValueError:
                continue
            if d >= today:
                return d
    except ValueError:
        pass
    return None


def run(kit, about):
    from toolbox.box import Out
    now = kit.now()
    if not about:
        return Out((f"{now:%A, %B} {now.day}, {now.year}, {now:%I:%M %p}".replace(" 0", " "),), source="this PC's clock")
    d = when(about, now.date())
    if d is None:
        return Out((f'I don\'t know what date "{about}" is.',), source="")
    n = (d - now.date()).days
    day = f"{d:%A, %B} {d.day}, {d.year}"
    return Out(("That's today!" if n == 0 else f"{n:,} day{'' if n == 1 else 's'}, it's on {day}." if n > 0 else f"That was {-n:,} days ago, on {day}.",),
               source="this PC's clock")
