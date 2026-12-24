"""Lets Winter's local model do the picking in test_brain.py, so you don't have to.

It judges every memory in two different ways:
  1. one at a time:  "does this message answer the question? yes or no"
  2. as a list:      "which of these lines answer it?"
Then it corrects itself:
  3. every yes, and every line where 1 and 2 didn't match, has to be PROVEN: it writes down the answer the message
     gives. No answer to write down = no. It sees a few of your own picks from OTHER questions, to learn how strict you are.
  4. the correction is only kept if it agrees with your picks at least as well as before.

It never sees which brain part found a memory. Your own picks always win over the AI's.
"""
import json
from pathlib import Path

from test_stack.brain.cerebellum import Judgements

ONE = {"type": "object", "properties": {"answers": {"type": "string", "enum": ["yes", "no"]}}, "required": ["answers"]}
MANY = {"type": "object", "properties": {"lines": {"type": "array", "items": {"type": "integer"}}}, "required": ["lines"]}
RULE = ("yes = it tells you something about {p} that answers the question, fully or partly.\n"
        "no = it only mentions the same topic, or it's about someone else, or it's a question, "
        "or it tells someone else what to do.")


def line(text, before):
    text = " ".join(text.split())[:300]
    return f'"{text}"' + (f' (the message before it: "{" ".join(before.split())[:100]}")' if before else "")


def one(llm, persona, question, text, before):
    raw = llm.chat_json([
        {"role": "system", "content": f"You check search results. {persona} wrote chat messages. Decide if ONE message answers "
                                      f"a question about {persona}.\n{RULE.format(p=persona)}\n"
                                      'Reply ONLY as JSON: {"answers": "yes"} or {"answers": "no"}'},
        {"role": "user", "content": f"Question to {persona}: {question}\nMessage {persona} wrote: {line(text, before)}"}],
        ONE, max_tokens=12, temperature=0.0)
    return json.loads(raw)["answers"] == "yes"


PROOF = {"type": "object", "properties": {"answer": {"type": "string"},
                                          "verdict": {"type": "string", "enum": ["yes", "no"]}}, "required": ["answer", "verdict"]}


def prove(llm, persona, question, text, before, examples=()):
    """(yes or no, the answer in a few words). examples = [(question, message, True / False)] that you picked."""
    shown = "".join(f'\nQuestion: {q}\nMessage: "{" ".join(t.split())[:160]}"\nverdict: {"yes" if ok else "no"}' for q, t, ok in examples)
    raw = llm.chat_json([
        {"role": "system", "content":
            f"You double-check search results about {persona}, and you are strict.\n"
            f"answer: in 8 words or less, what does this message by {persona} say the answer is? If it doesn't say, write none.\n"
            "verdict: yes only if the message itself gives a real answer to THIS question. If the question asks about a certain time, "
            "place or thing, the message has to be about that too. Same topic isn't enough. Questions, jokes, orders and wishes are no.\n"
            + (f"These were already decided by {persona}:{shown}\n" if shown else "")
            + 'Reply ONLY as JSON: {"answer": "...", "verdict": "yes"} or {"answer": "none", "verdict": "no"}'},
        {"role": "user", "content": f"Question: {question}\nMessage: {line(text, before)}"}],
        PROOF, max_tokens=60, temperature=0.0)
    d = json.loads(raw)
    said = " ".join(str(d["answer"]).split())[:80]
    empty = said.lower().strip(" .\"'") in ("", "none", "no", "n/a", "unknown", "not stated")
    return d["verdict"] == "yes" and not empty, "" if empty else said


def many(llm, persona, question, items):
    listing = "\n".join(f"[{n}] {line(t, b)}" for n, (t, b) in enumerate(items, 1))
    raw = llm.chat_json([
        {"role": "system", "content": f"You check search results. {persona} wrote all of these chat messages. Pick every line "
                                      f"that answers the question.\nFor each line:\n{RULE.format(p=persona)}\n"
                                      'Reply ONLY as JSON with the numbers of the yes lines: {"lines": [2, 5]}. '
                                      'If there are none: {"lines": []}'},
        {"role": "user", "content": f"Question to {persona}: {question}\n\n{listing}"}],
        MANY, max_tokens=80, temperature=0.0)
    return {n for n in json.loads(raw)["lines"] if isinstance(n, int) and 1 <= n <= len(items)}


class Opinions:
    """The AI's picks, saved apart from yours: yes / no / split."""
    def __init__(self, path):
        self.path = Path(path)
        self.data = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {}

    def get(self, question, text):
        return self.data.get(Judgements.key(question, text))

    def judge(self, llm, persona, question, items):
        """items = [(text, the message before it)]. Anything already judged is skipped."""
        new = [x for x in items if self.get(question, x[0]) is None]
        if not new:
            return
        singles = [one(llm, persona, question, t, b) for t, b in new]
        listed = many(llm, persona, question, new)
        for n, ((t, _), yes) in enumerate(zip(new, singles), 1):
            self.data[Judgements.key(question, t)] = ("yes" if yes else "no") if yes == (n in listed) else "split"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.data), encoding="utf-8")


class Corrections:
    """What the AI decided after proving it. Saved apart, so the first opinion is never lost."""
    def __init__(self, path):
        self.path = Path(path)
        self.data = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {}
        self.keep = True                                      # False = the first opinions were closer to yours

    def get(self, question, text):
        v = self.data.get(Judgements.key(question, text))
        return None if v is None else v["yes"]

    def words(self, question, text):
        return (self.data.get(Judgements.key(question, text)) or {}).get("answer", "")

    def check(self, llm, persona, question, items, examples):
        for text, before in items:
            if self.get(question, text) is None:
                yes, said = prove(llm, persona, question, text, before, examples)
                self.data[Judgements.key(question, text)] = {"yes": yes, "answer": said}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.data), encoding="utf-8")


def settle(mine, ai, question, text, fixed=None):
    """True / False / None (nobody knows). Yours first, then the AI's corrected answer, then its first one.
    A line you just didn't pick (while picking the best one) isn't a no from you: the AI decides that one."""
    v = mine.get(question, text)
    if v is not None and (v or fixed is None or mine.final(question, text)):
        return v
    if fixed is not None and fixed.keep and fixed.get(question, text) is not None:
        return fixed.get(question, text)
    return {"yes": True, "no": False}.get(ai.get(question, text)) if ai else None
