"""Opens the real files. It only reads: nothing here can change a message, a fact or a setting.

From a chat file it keeps the message, the time and the channel. Never the IP, city or user columns.

Two kinds of addresses:   0x01:124C   one of Winter's memories
                          0x01@5430   line 5430 of file 01, for messages Winter doesn't keep, like "hi" or "lol"
"""
import re
from dataclasses import dataclass
from pathlib import Path

from test_stack.brain.callosum import csv_records, fingerprint

BY_LINE = re.compile(r"0x([0-9a-f]{2,4})@(\d{1,9})", re.I)


@dataclass(frozen=True)
class Line:
    words: str = None              # None = it couldn't be opened, and problem says why
    when: str = ""                 # "2025-07-11 12:00:00", or "" if the file has no time for it
    file: str = ""
    line: int = 0
    problem: str = ""
    note: bool = False             # it's from one of your notes, not from a chat


def clean_time(value):
    import pandas as pd
    t = pd.to_datetime(value, errors="coerce")
    return "" if t is None or pd.isna(t) else t.strftime("%Y-%m-%d %H:%M:%S")


class Sources:
    def __init__(self, book, memory="memory"):
        self.book, self.memory = book, Path(memory)
        self.owners = frozenset()                            # your names in the chat file. The wheel fills this in, so nobody else's words are used
        self._files = {}                                    # path -> (stamp, {line number: (words, time, channel)})
        self._times = {}                                    # path -> (stamp, {channel: [(seconds, line number)]}, {line number: its place})

    # ---------- Maddi's messages ----------
    def _chat(self, path):
        """The chat file as it is right now. Read again only if the file changed."""
        s = path.stat()
        stamp = (s.st_mtime_ns, s.st_size)
        old = self._files.get(path)
        if old and old[0] == stamp:
            return old[1]
        records = csv_records(path)
        header = next(records, ([],))[0]
        tcol, dcol, ccol = self.book.columns(header)
        from tools.import_chats import AUTHOR_COLS, pick
        who = pick(header, AUTHOR_COLS)
        at = {c: i for i, c in enumerate(header)}
        get = lambda rec, col: rec[at[col]] if col and at[col] < len(rec) else ""
        lines = {first: (get(rec, tcol).strip(), get(rec, dcol), (get(rec, ccol) or "nan") if ccol else "")
                 for rec, first, _ in records if not who or not self.owners or get(rec, who).lower() in self.owners}
        self._files[path] = (stamp, lines)
        return lines

    def _at_line(self, addr):
        """(path, line number) for an address like 0x01@5430, or None if it isn't one."""
        m = BY_LINE.fullmatch(addr or "")
        path = self.book.file_path(int(m[1], 16)) if m else ""
        return (Path(path), int(m[2])) if path else None

    def everything(self):
        """[(address, words, "2025-07-11 12:00:00", channel)] of every message in your chat files, oldest first. Also the ones Winter doesn't keep."""
        import pandas as pd
        out = []
        for no, path in self.book.files("messages"):
            if Path(path).exists():
                known = self.book.lines(no)
                out += [(known.get(n) or f"0x{no:02X}@{n}", words, when, chat) for n, (words, when, chat) in self._chat(Path(path)).items() if words]
        when = pd.to_datetime(pd.Series([x[2] for x in out], dtype=object), errors="coerce").dt.strftime("%Y-%m-%d %H:%M:%S").fillna("").tolist()
        once = {}                                            # the same message twice in the same second counts once, like in Winter's importer
        for (addr, words, _, chat), t in zip(out, when):
            if (words, t, chat) not in once or "@" not in addr:
                once[words, t, chat] = addr
        return sorted(((addr, words, t, chat) for (words, t, chat), addr in once.items()), key=lambda x: x[2])

    def line(self, addr):
        """The real words and time at this address, straight from the file."""
        spot = self._at_line(addr)
        if spot:
            path, n = spot
            got = self._chat(path).get(n) if path.exists() else None
            if got is None:
                return Line(file=path.name, line=n, problem=f"there's no message of yours at {path.name} line {n}")
            return Line(got[0], clean_time(got[1]) if got[1] else "", path.name, n)
        e = self.book.look_up(addr)
        if not e:
            return Line(problem=f"nothing lives at {addr or 'an empty address'}")
        if not e["file"]:
            return Line(problem="the original file isn't known")
        path = Path(e["file"])
        if not path.exists():
            return Line(file=path.name, problem=f"{path.name} isn't there anymore")
        changed = Line(file=path.name, line=e["first"], problem=f"{path.name} changed since the last setup")
        if e["kind"] != "messages":                          # a note
            words, problem = self.book.words_at(addr)
            return Line(words, "", path.name, e["first"], problem, True)
        got = self._chat(path).get(e["first"])
        if got is None:
            return changed
        words, raw_time, channel = got
        when = clean_time(raw_time) if raw_time else ""
        if channel and e["print"] not in (fingerprint(channel, when, words), fingerprint(channel, "", words)):
            return changed
        return Line(words, when, path.name, e["first"])

    # ---------- what was typed around a line ----------
    def _in_order(self, path):
        """Every chat in this file from old to new. ({channel: [(seconds, line number)]}, {line number: its place in there})"""
        import pandas as pd
        lines, stamp = self._chat(path), self._files[path][0]
        old = self._times.get(path)
        if old and old[0] == stamp:
            return old[1:]
        numbers = list(lines)
        times = pd.to_datetime(pd.Series([lines[n][1] for n in numbers], dtype=object), errors="coerce")
        secs = (times - pd.Timestamp("1970-01-01")).dt.total_seconds().fillna(-1).astype("int64").tolist()
        chats = {}
        for t, n in sorted(zip(secs, numbers)):
            if t >= 0:
                chats.setdefault(lines[n][2], []).append((t, n))
        place = {n: k for chat in chats.values() for k, (_, n) in enumerate(chat)}
        self._times[path] = (stamp, chats, place)
        return chats, place

    def beside(self, addr, step, within, most=3):
        """The lines typed right after (step 1) or right before (step -1) this one in the same chat, nearest first:
        [(words, seconds between, file name, line number, address or "")]. Straight from the file, so also the ones Winter doesn't keep."""
        e, spot = self.book.look_up(addr), self._at_line(addr)
        if self.line(addr).words is None or (not spot and e["kind"] != "messages"):
            return []
        path, here = spot or (Path(e["file"]), e["first"])
        chats, place = self._in_order(path)
        lines = self._chat(path)
        if here not in place:
            return []
        chat, at, out = chats[lines[here][2]], place[here], []
        for k in range(at + step, at + step * (most + 1), step):
            if not 0 <= k < len(chat) or abs(chat[k][0] - chat[at][0]) > within:
                break
            n = chat[k][1]
            out.append((lines[n][0], abs(chat[k][0] - chat[at][0]), path.name, n, self.book.at(path, n)))
        return out

    # ---------- memory.txt and system.txt ----------
    def fact(self, file, name):
        """(value, problem) as the file says right now."""
        path = self.memory / file
        if not path.exists():
            return None, f"{file} isn't there"
        found = re.findall(rf"^\s*(?:vessel|system) \d+: {re.escape(name)} = (.+?)\s*$", path.read_text(encoding="utf-8"), re.M)
        if not found:
            return None, f"{name} isn't in {file} anymore"
        return found[-1], ""                                 # the last one wins, the same as in Winter
