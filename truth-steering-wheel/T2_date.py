"""T2 - is it from the time you asked about? Compares the time in the question to the date on the real line.

Only runs when the question names a time ("in july 2025", "last week", "today").
"""
import re
from datetime import datetime, timezone

from marks import CANT, MATCH, NO_MATCH, Mark
from test_stack.brain.thalamus import MONTHS, last_time, time_range
from transport.classify import unslang
from transport.verdict import _tokens

LOOSE = re.compile(r"\b(recently|lately|these days)\b")        # no exact start, so it can't be proven wrong
ALSO_WORDS = {"may", "march", "mar"}                            # "i may go" isn't about the month


def talks_about(words, time_words):
    """The line says the same month or year, so it can be about that time even if it was written later."""
    asked = {w for w in _tokens(time_words) if (w in MONTHS and w not in ALSO_WORDS) or re.fullmatch(r"20\d\d", w)}
    months = {MONTHS[w] for w in asked if w in MONTHS}
    for w in _tokens(words):
        if w in asked or (w in MONTHS and w not in ALSO_WORDS and MONTHS[w] in months):
            return True
    return False


def check(question, pick, sources, now=None):
    """A Mark, or None if the question doesn't name a time."""
    asked = time_range(unslang(question), now)
    if not asked:
        return None
    words = asked[2]
    say = lambda result, why="": Mark("T2", "right time", result, why)
    line = sources.line(pick.addr)
    if line.words is None:
        return say(CANT, line.problem)
    if not line.when:
        return say(CANT, "that line has no date")
    secs = datetime.strptime(line.when, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).timestamp()
    start, end, _ = last_time((asked[0] or 0, *asked[1:]), lambda a, b: a <= secs < b)      # "in july" without a year: any july is fine
    if start <= secs < end:
        return say(MATCH)
    why = f'you asked about "{words}", that line is from {line.when[:10]}'
    return say(CANT if LOOSE.search(words) or talks_about(line.words, words) else NO_MATCH, why)
