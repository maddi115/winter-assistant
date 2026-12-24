"""Remembers what the models already said. So you can stop the test and go on later, and nothing is done twice.

One file: results/saved.db. It only holds codes and numbers, never your messages.
"""
import hashlib
import json
import sqlite3
import threading
import time
from collections import Counter
from pathlib import Path


class Stopped(BaseException):
    """The model is really gone. Not an Exception on purpose: the engine would answer without it, and that would spoil the test."""


class Book:
    def __init__(self, path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(str(path), check_same_thread=False)
        self.db.execute("CREATE TABLE IF NOT EXISTS said(code TEXT PRIMARY KEY, answer TEXT)")
        self.new, self.lock = 0, threading.RLock()           # two pickers can answer at the same time

    @staticmethod
    def code(*what):
        return hashlib.sha1(json.dumps(what, sort_keys=True).encode("utf-8", "replace")).hexdigest()

    def get(self, code):
        with self.lock:
            r = self.db.execute("SELECT answer FROM said WHERE code=?", (code,)).fetchone()
        return json.loads(r[0]) if r else None

    def put(self, code, answer):
        with self.lock:
            self.db.execute("INSERT OR REPLACE INTO said VALUES(?, ?)", (code, json.dumps(answer)))
            self.new += 1

    def keep(self):
        with self.lock:
            self.db.commit()


class Reader:
    """The reranker, but it never reads the same line for the same question twice."""
    def __init__(self, real, book, name="reranker"):
        self.real, self.book, self.name = real, book, name

    @property
    def device(self):
        return getattr(self.real, "device", "cpu")

    def scores(self, question, texts):
        codes = [self.book.code(self.name, question, x) for x in texts]
        got = {c: self.book.get(c) for c in codes}
        new = {c: x for c, x in zip(codes, texts) if got[c] is None}
        if new:
            for c, s in zip(new, self.real.scores(question, list(new.values()))):
                got[c] = float(s)
                self.book.put(c, got[c])
        return [got[c] for c in codes]


class Asked:
    """Qwen, but the same question with the same lines is only asked once. asked = how often he was needed."""
    def __init__(self, llm, book, tries=3, wait=3):
        self.llm, self.book, self.tries, self.wait = llm, book, tries, wait
        self.name, self.asked, self.turn = getattr(llm, "model_name", "stand-in"), 0, Counter()

    def fresh(self):
        """A new version starts. Its first vote is vote 1 again, so every version gets the same luck."""
        self.turn, self.asked = Counter(), 0

    def chat_json(self, messages, schema, max_tokens=60, temperature=0.0):
        self.asked += 1
        code = self.book.code(self.name, messages, schema, temperature)
        n = self.turn[code] if temperature else 0            # with votes, the 2nd and 3rd vote are really new votes
        self.turn[code] += 1
        got = self.book.get(f"{code}:{n}")
        if got is None:
            got = self._ask(messages, schema, max_tokens, temperature)
            self.book.put(f"{code}:{n}", got)
            self.book.keep()
        return got

    def _ask(self, messages, schema, max_tokens, temperature):
        for attempt in range(self.tries):
            try:
                return self.llm.chat_json(messages, schema, max_tokens=max_tokens, temperature=temperature)
            except Exception as e:
                problem = f"{type(e).__name__}: {str(e)[:80]}"
                time.sleep(self.wait * attempt)
        raise Stopped(f"{self.name} stopped answering ({problem})")

    def __getattr__(self, name):
        return getattr(self.llm, name)


def remember_vectors(embedder):
    """The same words are only turned into numbers once. Everything that shares this embedder gets it."""
    real, seen = embedder.encode_query, {}

    def encode_query(text):
        if text not in seen:
            seen[text] = real(text)
        return seen[text]
    embedder.encode_query = encode_query
    return embedder
