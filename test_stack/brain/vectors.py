"""Keeps the numbers the embedding model made for your notes, so nothing is read twice. Saved after every step.

It holds fingerprints and numbers, not the words.
"""
import sqlite3

import numpy as np


class Vectors:
    def __init__(self, path, model):
        self.db = sqlite3.connect(str(path))
        self.db.executescript("CREATE TABLE IF NOT EXISTS vectors(print TEXT PRIMARY KEY, numbers BLOB); CREATE TABLE IF NOT EXISTS model(name TEXT);")
        was = self.db.execute("SELECT name FROM model").fetchone()
        if was != (model,):                                  # another model: its numbers mean something else
            with self.db:
                self.db.execute("DELETE FROM vectors")
                self.db.execute("DELETE FROM model")
                self.db.execute("INSERT INTO model VALUES(?)", (model,))

    def have(self):
        return {p for p, in self.db.execute("SELECT print FROM vectors")}

    def add(self, prints, vectors):
        with self.db:
            self.db.executemany("INSERT OR REPLACE INTO vectors VALUES(?,?)", [(p, np.asarray(v, dtype=np.float32).tobytes()) for p, v in zip(prints, vectors)])

    def keep(self, prints):
        """Forget everything that isn't in your notes anymore."""
        with self.db:
            self.db.executemany("DELETE FROM vectors WHERE print=?", [(p,) for p in self.have() - set(prints)])

    def all(self):
        return {p: np.frombuffer(b, dtype=np.float32) for p, b in self.db.execute("SELECT print, numbers FROM vectors")}
