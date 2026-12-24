"""What's true right now. A fact has one value at a time: a new one closes the old one, and the old one is kept with its dates.

Facts only come from you:
  you type       remember my favorite yogurt is greek yogurt        forget my favorite yogurt
  your notes     a file called facts.txt (or facts.md), one per line:   favorite yogurt = greek yogurt

Nothing is ever guessed from a chat. Every fact keeps the address it came from.
"""
import re
import sqlite3
from datetime import datetime
from pathlib import Path

from paths import WHEEL
from retrieval.gradient import stem
from transport import classify
from transport.verdict import _tokens

FILE = WHEEL / "answer_key" / "facts.db"
SMALL = set("my your ur the a an is are was what whats which who whos where wheres when tell me do you u i of s it now right still again please "
            "im am we our so yo hey and".split())
LONGEST = 6                        # words in a fact's name
REMEMBER = re.compile(r"^remember,?:?\s+(?:that\s+)?(.+?)\s*(?:=|:|\bis\b|\bare\b)\s*(\S.*)$", re.I | re.S)
FORGET = re.compile(r"^forget\s+(?:about\s+|that\s+)?(.+)$", re.I)
LINE = re.compile(r"^\s*(?:[-*•]\s*)?([^=:\n]{2,60}?)\s*[=:]\s*(\S.*?)\s*$")


def clean(name):
    """'My favorite yogurt' -> 'favorite yogurt'"""
    return re.sub(r"^(?:my|the|your|our)\s+", "", " ".join(name.split()).strip(" .?!"), flags=re.I).lower()


def key(text):
    """The words that say which fact it is, so "what's your favorite yogurt??" fits "favorite yogurt"."""
    return frozenset(stem(w) for w in _tokens(classify.unslang(text)) if w not in SMALL)


class Facts:
    def __init__(self, path=FILE):
        self.path, self._db = Path(path), None

    @property
    def db(self):
        if self._db is None:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self._db = sqlite3.connect(self.path, timeout=2, check_same_thread=False)
            self._db.execute("CREATE TABLE IF NOT EXISTS facts(id INTEGER PRIMARY KEY, name TEXT, value TEXT, address TEXT, by TEXT, since TEXT, until TEXT)")
        return self._db

    def _rows(self, where="until IS NULL", args=()):
        if self._db is None and not self.path.exists():      # looking never makes a file
            return []
        try:
            return self.db.execute(f"SELECT name, value, address, since, until, by FROM facts WHERE {where} ORDER BY id", args).fetchall()
        except (OSError, sqlite3.Error):
            return []

    def now(self):
        """[(name, value, address, since, until, by)] of everything that's true now"""
        return self._rows()

    def history(self, name):
        return self._rows("name=?", (name,))

    def asked(self, text):
        """The fact this question is about, or None. Every word of its name has to be in there, and nothing else that means something."""
        want = key(text)
        return next((r for r in self.now() if want and key(r[0]) == want), None)

    # ---------- writing ----------
    def put(self, name, value, address="", by="you"):
        """The value it had before, or None. The old one is closed, not deleted."""
        name, value, t = clean(name), value.strip().rstrip("."), f"{datetime.now():%Y-%m-%d %H:%M}"
        old = next((r for r in self.now() if key(r[0]) == key(name)), None)
        if old and old[1].lower() == value.lower():
            return old[1]
        with self.db as db:
            if old:
                db.execute("UPDATE facts SET until=? WHERE name=? AND until IS NULL", (t, old[0]))
            db.execute("INSERT INTO facts(name, value, address, by, since) VALUES(?,?,?,?,?)", (old[0] if old else name, value, address, by, t))
        return old[1] if old else None

    def close(self, name):
        old = next((r for r in self.now() if key(r[0]) == key(name)), None)
        if old:
            with self.db as db:
                db.execute("UPDATE facts SET until=? WHERE name=? AND until IS NULL", (f"{datetime.now():%Y-%m-%d %H:%M}", old[0]))
        return old

    def from_notes(self, pieces):
        """pieces = [(address, words, file name)]. Only a new line in facts.txt changes something, so what you told her later isn't undone by an old line."""
        said = {}
        for address, text, file in pieces:
            if Path(file).stem.lower() == "facts":
                for line in text.split("\n"):
                    m = LINE.match(line)
                    if m and len(m[1].split()) <= LONGEST and key(m[1]):
                        said[clean(m[1])] = (m[2], address)
        had = {}
        for name, value, *_ in self._rows("by='notes'"):
            had[name] = value
        for name, (value, address) in said.items():
            real = next((n for n in had if key(n) == key(name)), name)
            if had.get(real, "").lower() != value.strip().rstrip(".").lower():
                self.put(name, value, address, "notes")
        for name, value, _, _, _, by in self.now():          # you took it out of the file
            if by == "notes" and not any(key(n) == key(name) for n in said):
                self.close(name)
        return len(said)


def wants(text):
    """("remember", name, value), ("forget", name) or None, for something you typed."""
    text = " ".join(text.split())
    m = REMEMBER.match(text)
    if m and not text.endswith("?") and 1 <= len(clean(m[1]).split()) <= LONGEST and key(m[1]) and _tokens(m[2]):
        return "remember", clean(m[1]), m[2]
    m = FORGET.match(text)
    return ("forget", clean(m[1])) if m and not text.endswith("?") and key(m[1]) else None
