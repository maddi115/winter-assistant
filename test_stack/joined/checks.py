"""Step 3: the same checks on every result, no matter which search found it. Rules only, no AI.

  real words     the words match the real file
  a statement    it says something, it isn't a question
  about it       it mentions the thing asked. For open questions the reranker can vouch for it instead
  still true     nothing newer says the opposite (yes / no questions)
  not private    no private topic in it
"""
from dataclasses import dataclass, field

from test_stack.answer_checker import ask_about, states, when
from transport import classify
from transport.verdict import mentions_object

ANSWERS = 0.5              # the reranker is sure this answers it
FLOOR = 0.05               # the reranker is sure this does NOT answer it


@dataclass
class Result:
    row: int                               # place in Winter's messages
    text: str
    addr: str = ""
    found: list = field(default_factory=list)
    match: float = None                    # the reranker's 0..1
    checks: dict = field(default_factory=dict)

    @property
    def ok(self):
        return all(self.checks.values())

    @property
    def honest(self):
        """Nothing wrong with the quote itself, even if the rules can't tell that it's about the question."""
        return all(ok for name, ok in self.checks.items() if name != "about it")

    @property
    def failed(self):
        return [name for name, ok in self.checks.items() if not ok]


def same(a, b):
    return " ".join(a.split()) == " ".join(b.split())


def check(r, question, rows, book, private_topics=(), newer=()):
    """Fills r.checks. newer = [(row, +1 / -1)] every message that clearly says yes or no about it."""
    ask = ask_about(question)
    if r.addr:
        real, problem = book.words_at(r.addr)
        # a missing file isn't a wrong quote: then the database's copy is all there is
        gone = real is None and "changed" not in problem
        r.checks["real words"] = gone or (real is not None and same(real, r.text))
    r.checks["a statement"] = not r.text.strip().endswith("?")
    about = bool(ask["subject"]) and mentions_object(r.text, ask["subject"])
    r.checks["about it"] = (about or not ask["subject"] or (not ask["yes_no"] and (r.match or 0) >= ANSWERS)) and (r.match is None or r.match >= FLOOR)
    if ask["yes_no"] and ask["verbs"] and ask["subject"]:
        mine = states(r.text, ask)
        r.checks["still true"] = not (mine and any(s == -mine and when(rows[i]) > when(rows[r.row]) for i, s in newer))
    pattern = classify.private_pattern(list(private_topics))
    r.checks["not private"] = not (pattern and pattern.search(r.text))
    return r
