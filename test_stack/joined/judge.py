"""A stricter judge. The old one counted "i think it looks great" as an opinion on Linux AND on Red Bull.

A line now has to pass two separate questions from the local model:
  1. same thing?  what is the message about, and is that the thing asked? ("it" with nothing to explain it = no)
  2. proof        what answer does it give, in a few words? (the v3.3 judge)
It never sees who found the line. Your own picks always win. Saved apart from the old judge's answers.
"""
import json
from pathlib import Path

from test_stack.ai_judge import line, prove
from test_stack.brain.cerebellum import Judgements

ABOUT = {"type": "object", "properties": {"about": {"type": "string"}, "same_thing": {"type": "string", "enum": ["yes", "no"]}},
         "required": ["about", "same_thing"]}


def same_thing(llm, persona, question, text, before):
    raw = llm.chat_json([
        {"role": "system", "content":
            f"{persona} wrote a chat message. Decide what it is about. Don't assume it's about the question.\n"
            "about: the thing the message talks about, in 4 words or less. If it only says it / this / that, look at the message "
            "before it. If that doesn't explain it either, write unknown.\n"
            "same_thing: yes only if that is the thing the question asks about, or an example of it (Valorant is a game). "
            "unknown is always no.\n"
            'Reply ONLY as JSON: {"about": "...", "same_thing": "yes"} or {"about": "...", "same_thing": "no"}'},
        {"role": "user", "content": f"Question to {persona}: {question}\nMessage {persona} wrote: {line(text, before)}"}],
        ABOUT, max_tokens=50, temperature=0.0)
    d = json.loads(raw)
    return d["same_thing"] == "yes" and str(d["about"]).strip().lower() not in ("", "unknown", "none")


class Judge:
    def __init__(self, path, llm, persona, mine=None):
        self.path, self.llm, self.persona, self.mine = Path(path), llm, persona, mine
        self.data = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {}

    def alone(self, question, text, before=""):
        """What the judge says without looking at your picks."""
        key = Judgements.key(question, text)
        if key not in self.data:
            ok, said = same_thing(self.llm, self.persona, question, text, before), ""
            if ok:
                ok, said = prove(self.llm, self.persona, question, text, before)
            self.data[key] = {"yes": bool(ok), "answer": said}
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(self.data), encoding="utf-8")
        return self.data[key]["yes"]

    def right(self, question, text, before=""):
        if self.mine is not None and (self.mine.get(question, text) or self.mine.final(question, text)):
            return bool(self.mine.get(question, text))
        return self.alone(question, text, before)


def your_lines(items, questions, mine):
    """Every line you judged yourself: [(question, place, True / False)]"""
    return [(q, i, bool(mine.get(q, x["text"]))) for q in questions for i, x in enumerate(items)
            if mine.get(q, x["text"]) or mine.final(q, x["text"])]
