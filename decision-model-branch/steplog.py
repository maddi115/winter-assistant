"""The step log: everything she tried, in order, and if it worked. One small SQLite file, only on this computer.

  session  one time you opened her        LOG:0012
  turn     one thing you asked            LOG:0012:03
  step     one thing she tried for it     LOG:0012:03:S4

Type one of those to open it. The log keeps addresses, not the words behind them: a message or a note is stored in one place only.
Pass or fail comes from fixed rules. Nobody judges the log, and no AI reads it.
(The idea comes from the TrajectoryDB paper, arXiv 2609.07782: session, turn, step, and what every result was based on.)
"""
import hashlib
import json
import re
import sqlite3
from datetime import datetime
from pathlib import Path

from picker import P4_history

ADDRESS = re.compile(r"(?:(?:read|open|show) +)?(?:log|own):?\s*([0-9a-f]{1,6})(?::(\d{1,5}))?(?::([a-z]\d{1,2}))?", re.I)
PASS, FAIL, OPEN = 1, 0, None                      # None = it says nothing about right or wrong
ICON = {PASS: "✓", FAIL: "✗", OPEN: "–"}
FILE, OLD = "question_pick_history.db", "log.db"     # it was called log.db until v8. That one is renamed, nothing is lost
NOTHING = {"private", "no line fits"}              # reasons that aren't a failure: she did what she should


def name(session, turn=None, step="", word="LOG"):
    return f"{word}:{session:04X}" + (f":{turn:02d}" if turn else "") + (f":{step}" if step else "")


def parse(text):
    """(session, turn or None, step or '') for a log address, or None"""
    m = ADDRESS.fullmatch(text.strip())
    return (int(m[1], 16), int(m[2]) if m[2] else None, (m[3] or "").upper()) if m and (":" in text or m[1].isdigit()) else None


def version(folder, *more):
    """Changes when her engine, her switches or what she knows changes. Then an old "not sure" is worth trying again."""
    h = hashlib.sha1()
    files = [*folder.glob("S*.py"), *(folder / "healing").glob("H*.py"), *(folder / "talk").glob("C*.py"), *(folder / "learning").glob("L*.py"), *(folder / "judge").glob("J*.py"), *(folder / "stack").glob("E*.py"), *(folder / "picker").glob("P*.py"), folder / "deeds.py", folder / "engine.py", folder / "settings.json"]
    for f in sorted(files):
        h.update(f.read_bytes() if f.exists() else b"")
    h.update(json.dumps(more, default=str).encode())
    return h.hexdigest()[:10]


def knows(book, corrections, switches):
    """The same, for everything she has right now. Fast: no model is needed for it."""
    return version(Path(__file__).resolve().parent, switches, book.count(), corrections, book.get("notes_stamp"))


def there(folder):
    """Is there a log already? Also the one from before v8."""
    return any((Path(folder) / f).exists() for f in (FILE, OLD))


class StepLog:
    def __init__(self, folder, front="chat"):
        """front = who's writing: her chat with you, or her own time."""
        self.folder, self.front, self.session, self.turn = Path(folder), front, None, 0
        self.word = "LOG" if front == "chat" else "OWN"      # her own time has its own file, because there she can only write in her_space/
        self.version = ""
        self.db = None

    def name(self, session, turn=None, step=""):
        return name(session, turn, step, self.word)

    def _open(self):
        if self.db is None:
            self.folder.mkdir(parents=True, exist_ok=True)
            if not (self.folder / FILE).exists() and (self.folder / OLD).exists():
                (self.folder / OLD).rename(self.folder / FILE)
            db = sqlite3.connect(self.folder / FILE, timeout=2, check_same_thread=False)
            db.executescript("""
                CREATE TABLE IF NOT EXISTS sessions(no INTEGER PRIMARY KEY, started TEXT, who TEXT);
                CREATE TABLE IF NOT EXISTS turns(session INTEGER, turn INTEGER, time TEXT, question TEXT, kind TEXT, passed INTEGER, why TEXT,
                    secs REAL, version TEXT, uses TEXT, more TEXT, you TEXT, PRIMARY KEY(session, turn));
                CREATE TABLE IF NOT EXISTS steps(session INTEGER, turn INTEGER, step INTEGER, address TEXT, passed INTEGER, note TEXT, uses TEXT,
                    PRIMARY KEY(session, turn, step));
                CREATE TABLE IF NOT EXISTS imported(file TEXT PRIMARY KEY);
            """)
            db.execute(P4_history.TABLE)
            self.db = db
            self._import_old()
        return self.db

    # ---------- writing ----------
    def save(self, question, kind, steps, why="", secs=0.0, uses=(), **more):
        """One turn. steps = ["S1", ("S4", passed, "what happened", [addresses]), ...]. Returns its address.
        Never stops an answer: if the disk is full, you still get your answer, and this returns ''."""
        try:
            db = self._open()
            with db:
                if self.session is None:
                    self.session = (db.execute("SELECT MAX(no) FROM sessions").fetchone()[0] or 0) + 1
                    db.execute("INSERT INTO sessions VALUES(?,?,?)", (self.session, f"{datetime.now():%Y-%m-%d %H:%M:%S}", self.front))
                self.turn += 1
                self._turn(db, self.session, self.turn, f"{datetime.now():%Y-%m-%d %H:%M:%S}", question, kind, steps, why, secs, uses, more)
            return self.name(self.session, self.turn)
        except (OSError, sqlite3.Error):
            return ""

    def _turn(self, db, session, turn, when, question, kind, steps, why, secs, uses, more):
        passed = OPEN if kind not in ("maddi", "tool", "job") or why in NOTHING else FAIL if why else PASS
        db.execute("INSERT INTO turns VALUES(?,?,?,?,?,?,?,?,?,?,?,NULL)", (session, turn, when, question, kind, passed, why, secs, self.version,
                                                                            json.dumps(list(uses)), json.dumps(more, ensure_ascii=False)))
        for n, s in enumerate(steps, 1):
            address, ok, note, on = (s, OPEN, "", ()) if isinstance(s, str) else (*s, *("", ())[len(s) - 2:])
            db.execute("INSERT INTO steps VALUES(?,?,?,?,?,?,?)", (session, turn, n, address, None if ok is None else int(ok), note, json.dumps(list(on))))

    # ---------- who picked what (P4) ----------
    def picked(self, *what):
        """One pick. Never stops an answer."""
        try:
            with self._open() as db:
                P4_history.save(db, *what)
        except (OSError, sqlite3.Error):
            pass

    def picks(self, most=10):
        try:
            return P4_history.last(self._open(), most)
        except (OSError, sqlite3.Error):
            return []

    def picks_total(self, since=""):
        try:
            return P4_history.total(self._open(), since)
        except (OSError, sqlite3.Error):
            return {}

    def spent_today(self):
        return sum(c for _, _, c in self.picks_total(f"{datetime.now():%Y-%m-%d}").values())

    def you_said(self, address, what):
        """Your verdict on one answer: right or wrong. what = '' takes it back."""
        at = parse(address or "")
        if not at or not at[1]:
            return
        try:
            with self._open() as db:
                db.execute("UPDATE turns SET you=? WHERE session=? AND turn=?", (what or None, at[0], at[1]))
        except (OSError, sqlite3.Error):
            pass

    def _import_old(self):
        """The trails from before v6 (one text file a day). Each day becomes one session. The old files stay where they are."""
        for f in sorted(self.folder.glob("20*.jsonl")):
            with self.db as db:
                if db.execute("SELECT 1 FROM imported WHERE file=?", (f.name,)).fetchone():
                    continue
                db.execute("INSERT INTO imported VALUES(?)", (f.name,))
                rows = []
                for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
                    try:
                        d = json.loads(line)
                        rows.append((d["question"], d["kind"], [str(x) for x in d["trail"]], str(d.get("why", "")), float(d.get("secs", 0)), list(d.get("picks", [])),
                                     f"{f.stem} {d.get('time', '')}".strip()))
                    except (ValueError, KeyError, TypeError):
                        continue
                if not rows:
                    continue
                no = (db.execute("SELECT MAX(no) FROM sessions").fetchone()[0] or 0) + 1
                db.execute("INSERT INTO sessions VALUES(?,?,?)", (no, f.stem, "before v6"))
                for n, (q, kind, steps, why, secs, picks, when) in enumerate(rows, 1):
                    self._turn(db, no, n, when, q, kind, steps, why, secs, picks, {})

    def _last(self):
        try:
            return self._open().execute("SELECT MAX(no) FROM sessions").fetchone()[0]
        except (OSError, sqlite3.Error):
            return None

    # ---------- reading ----------
    def tried(self, question, same=lambda q: q.strip().lower()):
        """The last time you asked this: {address, passed, why, version, you}, or None."""
        want = same(question)
        try:
            rows = self._open().execute("SELECT session, turn, question, passed, why, version, you FROM turns WHERE kind='maddi' ORDER BY session DESC, turn DESC").fetchall()
        except (OSError, sqlite3.Error):
            return None
        return next(({"address": self.name(s, t), "passed": p, "why": why, "version": v, "you": you} for s, t, q, p, why, v, you in rows if same(q) == want), None)

    def last_tries(self):
        """[(question, passed, what you said)] of every question about you, newest first."""
        try:
            return self._open().execute("SELECT question, passed, you FROM turns WHERE kind='maddi' ORDER BY session DESC, turn DESC").fetchall()
        except (OSError, sqlite3.Error):
            return []

    def weak(self, least=5):
        """[(step, how often it failed, how often it ran)], the weakest first. Only steps with enough behind them."""
        try:
            return self._open().execute("SELECT address, SUM(passed=0), COUNT(*) FROM steps WHERE passed IS NOT NULL GROUP BY address HAVING COUNT(*)>=? "
                                        "AND SUM(passed=0)>0 ORDER BY 1.0*SUM(passed=0)/COUNT(*) DESC, 1", (least,)).fetchall()
        except (OSError, sqlite3.Error):
            return []

    def read(self, text, jobs=None, private=lambda x: False):
        """What's at this address. text = 'log' (this session) or LOG:0012:03:S4. jobs = {address: (file, job)}. None = it isn't a log address."""
        now = text.lower().strip(" .!?") in ("log", "my log", "the log", "step log", "own", "log own")
        at = (self.session, None, "") if now else parse(text)
        if at is None:
            return None
        if at[0] is None and self.word == "OWN":
            at = (self._last(), None, "")
            if at[0] is None:
                return "I haven't done anything on my own yet. Type /auto and I start."
        if at[0] is None:
            return "This chat has no steps yet. Ask me something first."
        session, turn, step = at
        hide = lambda q: "(private)" if private(q) else q
        try:
            db = self._open()
            head = db.execute("SELECT started, who FROM sessions WHERE no=?", (session,)).fetchone()
            if head is None:
                last = db.execute("SELECT MAX(no) FROM sessions").fetchone()[0]
                return f"There's no {self.name(session)}. " + (f"They go up to {self.name(last)}." if last else "The log is still empty.")
            if turn is None:
                rows = db.execute("SELECT turn, question, passed, why, you FROM turns WHERE session=? ORDER BY turn DESC LIMIT 15", (session,)).fetchall()[::-1]
                return "\n".join([f"{self.name(session)}  {head[1]} · {head[0]}"] + [
                    f"   {self.name(session, t)}  {ICON[p]} {short(hide(q))}" + (f"   ({why})" if why else "") + (f"   you said: {you}" if you else "") for t, q, p, why, you in rows])
            r = db.execute("SELECT time, question, kind, passed, why, secs, uses, you FROM turns WHERE session=? AND turn=?", (session, turn)).fetchone()
            if r is None:
                return f"There's no {self.name(session, turn)}."
            steps = db.execute("SELECT step, address, passed, note, uses FROM steps WHERE session=? AND turn=? ORDER BY step", (session, turn)).fetchall()
        except (OSError, sqlite3.Error) as e:
            return f"I can't open the log right now ({type(e).__name__})."
        if step:
            steps = [s for s in steps if s[1] == step]
            if not steps:
                return f"{step} wasn't used in {self.name(session, turn)}."
        out = [f"{self.name(session, turn, step)}  {ICON[r[3]]} {short(hide(r[1]))}", f"   {r[0]} · {r[5]:.1f}s" + (f" · {r[4]}" if r[4] else "") + (f" · you said: {r[7]}" if r[7] else "")]
        for n, address, p, note, uses in steps:
            job = (jobs or {}).get(address, ("", ""))[1]
            out.append(f"   {n:2} {address:3} {ICON[p]} {note or short(job, 60)}" + (f"   {' '.join(json.loads(uses)[:6])}" if json.loads(uses) else ""))
        if not step and json.loads(r[6]):
            out.append(f"   answered with: {' '.join(json.loads(r[6]))}")
        return "\n".join(out)


def short(text, n=80):
    text = " ".join(str(text).split())
    return text if len(text) <= n else text[:n - 3] + "..."


# ---------------------------------------------------------------- what every step did, from what the engine still knows
def of_engine(path, engine):
    """The same steps, each with pass or fail and what happened. Rules only."""
    fights, drive, out = list(engine.fights), engine.drive, []
    marks = {}
    if drive is not None:
        for v in [v for _, v in drive.thrown] + ([drive.verdict] if drive.claim is not None else []):
            for m in v.all:
                marks.setdefault(m.check, []).append(m)
    seen, asked = {}, engine.path.count("S5")
    for s in path:
        n = seen[s] = seen.get(s, 0) + 1
        f = fights[n - 1] if n <= len(fights) else None
        if s == "S2" and f:
            out.append((s, bool(f.stacks), f"round {n}: something found" if f.stacks else f"round {n}: nothing usable", ()))
        elif s == "S3" and f:
            hits = [h.addr for x in f.stacks for h in x.hits]
            out.append((s, bool(hits), f"{len(hits)} kept", hits))
        elif s == "S4" and f:
            ok = {"wins": PASS, "tie": PASS, "weak": OPEN, "look again": OPEN, "not sure": FAIL}.get(f.says, OPEN)
            out.append((s, ok, f"{f.says}, {f.winner.points if f.winner else 0} against {f.other.points if f.other else 0}", [x.top.addr for x in f.stacks[:2]]))
        elif s == "S5" and fights:
            none = engine.said_none and (n < asked or not (engine.turn and engine.turn.rows))
            out.append((s, not none, "none of them fits" if none else getattr(engine, "how", "") if n == asked and getattr(engine, "how", "") else "picked", ()))
        elif s == "H4":
            bad = getattr(engine, "dropped", {})
            out.append((s, not bad, "; ".join(dict.fromkeys(bad.values())) if bad else "it's a good answer", list(bad)))
        elif s == "E7":
            f = fights[0] if fights and fights[0].about else None
            out.append((s, OPEN, f"{f.about}: " + " against ".join(f"{name} {x.points}" for name, x in zip(f.names, f.stacks)) if f else "no line takes a side", ()))
        elif s in marks:
            m = marks[s][min(n, len(marks[s])) - 1]
            out.append((s, {"MATCH": PASS, "NO MATCH": FAIL}.get(m.result, OPEN), m.why, ()))
        elif s == "H3":
            out.append((s, OPEN, engine.why, ()))
        else:
            out.append((s, OPEN, "", ()))
    return out
