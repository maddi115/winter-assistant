"""W3 - your chat messages, and the addresses. Straight from the chat file that Winter uses, only for reading.

One day of chatting counts as one note, called "chat:2025-07-11". So "another note says it too" means: you said it on another day.
Every line has Winter's own address, like 0x01:124C. Type that in Winter, and she opens the real line.
"""
import hashlib
import sqlite3
from pathlib import Path

from W1_files import Part, usable

FRONT = "chat:"


class _Book:
    """Winter's address book, opened so that nothing in it can change."""
    def __new__(cls, path):
        from test_stack.brain.callosum import AddressBook
        book = AddressBook.__new__(AddressBook)
        book.db = sqlite3.connect(f"file:{Path(path).resolve()}?mode=ro", uri=True, check_same_thread=False)
        return book


class Chats:
    """book = where Winter's address book is, owners = your names in the chat file, topics = your private topics"""
    def __init__(self, book, owners=(), topics=()):
        self.topics = tuple(topics)                           # what never leaves your chats, whatever the switch in Settings says
        self.at, self.owners, self.trouble, self._days, self._book, self._files = Path(book), frozenset(o.lower() for o in owners), "", None, None, {}

    @property
    def book(self):
        if self._book is None and self.at.exists():
            try:
                self._book = _Book(self.at)
                self._book.db.execute("SELECT 1 FROM files LIMIT 1")
            except sqlite3.Error as e:
                self._book, self.trouble = None, f"{type(e).__name__}: {str(e)[:80]}"
        return self._book

    @property
    def days(self):
        """{"chat:2025-07-11": [Part]} of all your messages. Read once, when it's needed."""
        if self._days is None:
            self._days = {}
            if self.book is not None:
                from sources import Sources
                src = Sources(self.book)
                src.owners = self.owners
                try:
                    for addr, words, when, _ in src.everything():
                        text = " ".join(words.split())
                        if text and when:
                            day = self._days.setdefault(FRONT + when[:10], [])
                            day.append(Part(len(day) + 1, len(day) + 1, text[:600], "", usable(text[:600]), addr))
                except (OSError, ValueError, KeyError, SystemExit) as e:
                    self.trouble = f"{type(e).__name__}: {str(e)[:80]}"
        return self._days

    def files(self):
        """The same as W1_files.look gives: [(name, size, day)]"""
        return [(k, sum(len(p.text) for p in v), k[len(FRONT):]) for k, v in sorted(self.days.items())]

    def print_of(self, day):
        return hashlib.sha1("\n".join(p.text for p in self.days.get(day, ())).encode()).hexdigest()

    def all_text(self):
        return [p.text for v in self.days.values() for p in v]

    def address(self, file, no):
        """Winter's address for a line of a note, or "" if she doesn't know that note."""
        if self.book is None:
            return ""
        if file not in self._files:
            r = self.book.db.execute("SELECT no FROM files WHERE path=? AND kind='notes'", (str(file),)).fetchone()
            self._files[file] = (r[0], self.book.db.execute("SELECT piece, first, last FROM pieces WHERE file=? AND alive=1", (r[0],)).fetchall()) if r else (0, [])
        n, pieces = self._files[file]
        piece = next((p for p, first, last in pieces if first <= no <= last), None)
        return f"0x{n:02X}:{piece:04X}" if piece is not None else ""
