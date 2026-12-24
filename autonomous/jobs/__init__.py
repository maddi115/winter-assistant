"""Her jobs. Small things a small model can really do: the finding is done by rules, Qwen only picks a number.

Every job has:  NAME, EVERY (hours before she does it again, 0 = whenever there's something)
                look(world) -> what there is to do, or [] (fast, only reads)
                do(world, found) -> Note
"""
from dataclasses import dataclass


@dataclass
class Note:
    title: str
    lines: list
    quotes: list = None            # [(address, words)] every real line it shows
    question: str = ""             # a question for you, if it has one
    used: list = None              # what not to bring up again

    def __post_init__(self):
        self.quotes, self.used = list(self.quotes or []), list(self.used or [])


from jobs import curious, this_day, connect, patterns, checkup  # noqa: E402

JOBS = [curious, this_day, connect, patterns, checkup]


def quote(m, n=150):
    text = " ".join(m.text.split())
    return f'"{text if len(text) <= n else text[:n - 3] + "..."}"'
