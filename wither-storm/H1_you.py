"""H1 - you, if you want to. The normal setting is: she works alone and asks nothing.

  alone       she never asks
  close       only when they aren't sure
  everything  every line, check and action

Your answer wins and is remembered. It's saved as "you decided", never as proof. Skip is always fine, and "decide without me" stops the questions.
"""
from L4_bank import now

ALONE, CLOSE, EVERYTHING = "alone", "close", "everything"
MODES = [(ALONE, "No, work alone", "She decides everything by herself."), (CLOSE, "Only when you're not sure", "At most 10 short questions a day."),
         (EVERYTHING, "Ask me about everything", "Every line, check and action. You can stop anytime.")]
A_DAY = 10


class You:
    """ask(kind, title, text, says) -> keep, drop, skip or stop. It lives in Winter's window, not in the locked part."""
    def __init__(self, mode, ask, bank):
        self.mode, self.ask, self.bank = mode if mode in (CLOSE, EVERYTHING) else ALONE, ask, bank
        self.asked = bank.one("SELECT COUNT(*) n FROM calls WHERE time LIKE ?", now()[:10] + "%")["n"]

    def _wants(self, clear):
        return self.mode == EVERYTHING or self.mode == CLOSE and not clear and self.asked < A_DAY

    def _decide(self, kind, what, text, says, clear):
        before = self.bank.said_before(kind, what)
        if before in ("keep", "drop"):                        # you already decided this one, also when she works alone now
            return before
        if not self._wants(clear):
            return ""
        self.asked += 1
        got = self.ask(kind, text, says)
        answer, why = got if isinstance(got, tuple) else (got, "")
        if answer == "stop":
            self.mode = ALONE
            return ""
        self.bank.call(kind, what, answer, why)
        return answer

    def about_line(self, line, clear, qwen="", minimax=""):
        says = "    ".join([f"Qwen: {qwen}"] * bool(qwen) + [f"MiniMax: {minimax}"] * bool(minimax))
        return self._decide("line", line.key, f'"{line.text}"   {line.where}', says, clear)

    def about_check(self, question, line):
        return self._decide("check", question, f"{question}\nfrom: \"{line}\"", "", True)

    def about_insight(self, said, head):
        return self._decide("insight", said, f"{said}\n{head}", "", True)

    def about_action(self, act, why):
        return self._decide("action", act, act, why, True)
