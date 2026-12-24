"""Cerebellum: remembers what you said was right or wrong, so you're never asked twice. (Learning from it is v4.)"""
import json
from pathlib import Path

from test_stack.brain.callosum import fingerprint


class Judgements:
    def __init__(self, path):
        self.path = Path(path)
        self.data = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {}

    @staticmethod
    def key(question, text):
        return fingerprint(question.lower().strip(), " ".join(text.split()).lower())

    def get(self, question, text):
        """True, False, or None if you never judged it."""
        v = self.data.get(self.key(question, text))
        return v if v is None else v in (True, "yes")

    def final(self, question, text):
        """Did you answer about this one line by itself? Then it's never asked again."""
        return isinstance(self.data.get(self.key(question, text)), str)

    def put_one(self, question, text, right):
        self.data[self.key(question, text)] = "yes" if right else "no"
        self._save()

    def put(self, question, texts, right):
        for n, text in enumerate(texts, 1):
            self.data[self.key(question, text)] = n in right
        self._save()

    def _save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.data), encoding="utf-8")
