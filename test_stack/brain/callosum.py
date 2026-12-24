"""Corpus callosum: the address book.

  0x01:1A2F   01 = which file, 1A2F = which piece of it

Both databases use the same address. The book knows the file, the line, and a fingerprint of the words,
so an address keeps pointing at the same memory after you import again or edit the file.
Stored: address, line numbers, fingerprint, message number. Never the text, IPs or anything else from the file.
"""
import csv
import hashlib
import re
import sqlite3
from pathlib import Path

ADDRESS = re.compile(r"\b0x([0-9a-f]{2,4}):([0-9a-f]{4,6})\b", re.I)
UNKNOWN = 0          # file 0x00: messages whose original file isn't known
csv.field_size_limit(10 ** 9)


def name(file: int, piece: int) -> str:
    return f"0x{file:02X}:{piece:04X}"


def parse(text: str):
    m = ADDRESS.search(text or "")
    return (int(m.group(1), 16), int(m.group(2), 16)) if m else None


def fingerprint(*parts) -> str:
    return hashlib.sha1("|".join(str(p) for p in parts).encode("utf-8", "replace")).hexdigest()[:16]


def csv_records(path):
    """(record, first line, last line) - a message with line breaks in it covers several lines."""
    with open(path, encoding="utf-8-sig", errors="replace", newline="") as f:
        reader, start = csv.reader(f), 1
        for rec in reader:
            if rec:
                yield rec, start, reader.line_num
            start = reader.line_num + 1


class AddressBook:
    def __init__(self, path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(str(path), check_same_thread=False)
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS files(no INTEGER PRIMARY KEY, path TEXT UNIQUE, kind TEXT);
            CREATE TABLE IF NOT EXISTS pieces(file INTEGER, piece INTEGER, print TEXT, message INTEGER,
                first INTEGER, last INTEGER, alive INTEGER, PRIMARY KEY(file, piece), UNIQUE(file, print));
            CREATE TABLE IF NOT EXISTS links(a TEXT, b TEXT, why TEXT, PRIMARY KEY(a, b));
            CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);
        """)
        self.db.execute("INSERT OR IGNORE INTO files VALUES(0, '', 'unknown')")
        self.db.commit()

    # ---------- settings ----------
    def get(self, key, default=""):
        r = self.db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return r[0] if r else default

    def set(self, key, value):
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO settings VALUES(?, ?)", (key, str(value)))

    # ---------- files ----------
    def missing(self, kind, there):
        """{number: path} of the files that aren't where they were. there = every file that was found, so the disk isn't asked again."""
        there = {str(x) for x in there}
        return {no: old for no, old in self.files(kind) if old not in there}

    def file_no(self, path, kind, prints=(), gone=None) -> int:
        """prints = the fingerprints of what's in it, so a file that got another name keeps its number.
        gone = what missing() said. Without it, every file is looked up on the disk."""
        path = str(Path(path).expanduser().resolve())
        r = self.db.execute("SELECT no FROM files WHERE path=?", (path,)).fetchone()
        if r:
            return r[0]
        lost = gone if gone is not None else {no: old for no, old in self.files(kind) if no > 0 and not Path(old).exists()}
        for no, old in list(lost.items()):
            if Path(old).name == Path(path).name:            # you moved the file
                lost.pop(no)
                return self._moved(no, path)
        best = max(((len(set(prints) & self._prints(no)), no) for no in lost if prints), default=(0, 0))
        if best[0] * 2 > max(len(set(prints)), len(self._prints(best[1]))) or (best[0] and best[0] == len(set(prints))):      # more than half of it is the same
            lost.pop(best[1])
            return self._moved(best[1], path)
        no = self.db.execute("SELECT MAX(no) FROM files").fetchone()[0] + 1
        if no > 0xFFFF:
            raise SystemExit("The address book holds 65,535 files. Point it at a smaller folder.")
        with self.db:
            self.db.execute("INSERT INTO files VALUES(?, ?, ?)", (no, path, kind))
        return no

    def _moved(self, no, path):
        with self.db:
            self.db.execute("UPDATE files SET path=? WHERE no=?", (path, no))
        return no

    def _prints(self, no):
        return {p.split("#")[0] for p, in self.db.execute("SELECT print FROM pieces WHERE file=?", (no,))}

    def only(self, kind, numbers):
        """These are all the files of this kind that are left. Addresses in the others open nothing anymore, until the file is back."""
        gone = [no for no, _ in self.files(kind) if no not in set(numbers)]
        with self.db:
            self.db.executemany("UPDATE pieces SET alive=0 WHERE file=?", [(no,) for no in gone])

    def file_path(self, no) -> str:
        r = self.db.execute("SELECT path FROM files WHERE no=?", (no,)).fetchone()
        return r[0] if r else ""

    # ---------- pieces ----------
    def write(self, file: int, pieces):
        """pieces = [(fingerprint, message number or None, first line, last line)] in file order.
        Known fingerprints keep their address. New ones get the next number. Gone ones are kept, marked not alive."""
        known = dict(self.db.execute("SELECT print, piece FROM pieces WHERE file=?", (file,)))
        nxt = (self.db.execute("SELECT MAX(piece) FROM pieces WHERE file=?", (file,)).fetchone()[0] or 0) + 1
        seen, out = {}, []
        with self.db:
            self.db.execute("UPDATE pieces SET alive=0 WHERE file=?", (file,))
            for fp, msg, first, last in pieces:
                seen[fp] = seen.get(fp, 0) + 1
                if seen[fp] > 1:                       # the same words twice in one file
                    fp = f"{fp}#{seen[fp]}"
                piece = known.get(fp)
                if piece is None:
                    piece, nxt = nxt, nxt + 1
                self.db.execute("INSERT OR REPLACE INTO pieces VALUES(?,?,?,?,?,?,1)", (file, piece, fp, msg, first, last))
                out.append(name(file, piece))
        return out

    def add_messages(self, csv_path, rows, columns):
        """rows = Winter's evidence rows (private topics already removed). Returns how many were found in the file."""
        import pandas as pd
        tcol, dcol, ccol = columns
        df = pd.read_csv(csv_path)
        records = list(csv_records(csv_path))[1:]            # without the header
        if len(records) != len(df):
            raise SystemExit(f"❌ {Path(csv_path).name}: counted {len(records)} rows one way and {len(df)} another, "
                             "so the line numbers can't be trusted. Nothing was changed.")
        text = df[tcol].astype(str).str.strip()
        ts = (pd.to_datetime(df[dcol], errors="coerce").dt.strftime("%Y-%m-%d %H:%M:%S").fillna("")
              if dcol else pd.Series([""] * len(df)))
        chan = df[ccol].astype(str) if ccol else None
        where = {}
        for i, (t, s) in enumerate(zip(text, ts)):
            where.setdefault((t, s, chan[i] if chan is not None else None), i)
        found = []
        for r in rows:
            i = where.get((r["text"], r.get("ts") or "", (r.get("channel") or "") if chan is not None else None))
            if i is not None:
                found.append((records[i][1], records[i][2], r))
        found.sort(key=lambda x: x[0])
        self.write(self.file_no(csv_path, "messages"),
                   [(self.message_print(r), int(r["id"]), a, b) for a, b, r in found])
        return len(found)

    @staticmethod
    def message_print(r):
        return fingerprint(r.get("channel") or "", r.get("ts") or "", r["text"])

    def add_unknown(self, rows):
        """Messages found in no file still get an address, just without a file and line."""
        self.write(UNKNOWN, [(self.message_print(r), int(r["id"]), 0, 0) for r in rows])

    def by_message(self):
        """{message number: address}, preferring one with a real file."""
        out = {}
        for f, p, m in self.db.execute("SELECT file, piece, message FROM pieces WHERE alive=1 AND message IS NOT NULL "
                                       "ORDER BY file"):
            if m not in out or parse(out[m])[0] == UNKNOWN:
                out[m] = name(f, p)
        return out

    def count(self):
        """How many messages have an address."""
        return self.db.execute("SELECT COUNT(*) FROM pieces WHERE alive=1 AND message IS NOT NULL").fetchone()[0]

    def look_up(self, addr: str):
        p = parse(addr)
        if not p:
            return None
        r = self.db.execute("SELECT print, message, first, last, alive FROM pieces WHERE file=? AND piece=?", p).fetchone()
        if not r:
            return None
        return {"addr": name(*p), "file": self.file_path(p[0]), "print": r[0].split("#")[0], "message": r[1],
                "first": r[2], "last": r[3], "alive": bool(r[4]), "kind": self.kind(p[0])}

    def at(self, path, line):
        """The address of what starts at this line of this file, or ''."""
        r = self.db.execute("SELECT p.file, p.piece FROM pieces p JOIN files f ON f.no = p.file WHERE f.path=? AND p.first=? AND p.alive=1",
                            (str(path), line)).fetchone()
        return name(*r) if r else ""

    def files(self, kind):
        """[(file number, path)] of every file of this kind."""
        return self.db.execute("SELECT no, path FROM files WHERE kind=? ORDER BY no", (kind,)).fetchall()

    def lines(self, no):
        """{line number: address} for everything in this file that has an address."""
        return {first: name(no, piece) for piece, first in self.db.execute("SELECT piece, first FROM pieces WHERE file=? AND alive=1", (no,))}

    def kind(self, no):
        r = self.db.execute("SELECT kind FROM files WHERE no=?", (no,)).fetchone()
        return r[0] if r else ""

    # ---------- links between notes and messages ----------
    def set_links(self, links):
        with self.db:
            self.db.execute("DELETE FROM links")
            self.db.executemany("INSERT OR IGNORE INTO links VALUES(?,?,?)", links)

    def links(self):
        out = {}
        for a, b, why in self.db.execute("SELECT a, b, why FROM links"):
            out.setdefault(a, []).append((b, why))
            out.setdefault(b, []).append((a, why))
        return out

    # ---------- opening the real file ----------
    def verify(self):
        """Opens every address and checks its words against the file. Returns (right, total, [bad addresses])."""
        from test_stack.brain.notes import cut
        right, total, bad = 0, 0, []
        for no, path, kind in self.db.execute("SELECT no, path, kind FROM files WHERE no>0").fetchall():
            mine = self.db.execute("SELECT piece, print, first FROM pieces WHERE file=? AND alive=1", (no,)).fetchall()
            total += len(mine)
            there = {}
            if Path(path).exists() and kind == "messages":
                import pandas as pd
                recs = list(csv_records(path))
                header = recs[0][0]
                tcol, dcol, ccol = self.columns(header)
                col = {c: i for i, c in enumerate(header)}
                ts = (pd.to_datetime(pd.Series([r[col[dcol]] for r, _, _ in recs[1:]]), errors="coerce")
                      .dt.strftime("%Y-%m-%d %H:%M:%S").fillna("") if dcol else [""] * len(recs))
                for (r, first, _), when in zip(recs[1:], ts):
                    there[first] = fingerprint((r[col[ccol]] or "nan") if ccol else "", when, r[col[tcol]].strip())
                if not ccol:                       # no channel column: the importer used its own label, so only check the line
                    there = {f: None for f in there}
            elif Path(path).exists():
                for p in cut(path):         # two pieces can share a line (a long line cut at sentences)
                    there.setdefault(p["first"], set()).add(fingerprint(p["text"]))
            for piece, fp, first in mine:
                got = there.get(first, "missing")
                fp = fp.split("#")[0]
                if got is None or got == fp or (isinstance(got, set) and fp in got):
                    right += 1
                else:
                    bad.append(name(no, piece))
        return right, total, bad

    def words_at(self, addr: str, columns=None):
        """The words in the real file right now. Returns (text or None, why not).
        For chat files only the message, time and channel are read. Never the IP or city columns."""
        e = self.look_up(addr)
        if not e:
            return None, "no such address"
        if not e["file"]:
            return None, "the original file isn't known"
        path = Path(e["file"])
        if not path.exists():
            return None, f"{path.name} isn't there anymore"
        if e["kind"] == "messages":
            header = next(csv_records(path), ([],))[0]
            tcol, dcol, ccol = columns or self.columns(header)
            for rec, first, _ in csv_records(path):
                if first == e["first"]:
                    r = dict(zip(header, rec))
                    text = (r.get(tcol) or "").strip()
                    import pandas as pd
                    ts = pd.to_datetime(r.get(dcol), errors="coerce") if dcol else None
                    ts = ts.strftime("%Y-%m-%d %H:%M:%S") if ts is not None and not pd.isna(ts) else ""
                    chan = (r.get(ccol) or "nan") if ccol else ""          # the importer stores an empty channel as "nan"
                    ok = not ccol or e["print"] in (fingerprint(chan, ts, text), fingerprint(chan, "", text))
                    return (text, "") if ok else (None, f"{path.name} changed since the last setup")
            return None, f"{path.name} changed since the last setup"
        from test_stack.brain.notes import cut
        for p in cut(path):                    # two pieces can share a line, so check the words too
            if p["first"] == e["first"] and fingerprint(p["text"]) == e["print"]:
                return p["text"], ""
        return None, f"{path.name} changed since the last setup"

    @staticmethod
    def columns(header):
        """Same choice of columns as Winter's importer."""
        from tools.import_chats import CHANNEL_COLS, DATE_COLS, TEXT_COLS, pick
        return pick(header, TEXT_COLS), pick(header, DATE_COLS), pick(header, CHANNEL_COLS)
