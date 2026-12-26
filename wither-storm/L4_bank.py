"""L4 - the bank: every line she kept, every check with its score, every action, and every call you made. One SQLite file: storm_data/storm.db

A check is on_trial, trusted or asleep. That follows from the numbers here, by fixed rules. No AI can move one.
"""
import json
import sqlite3
import time

TRIAL, TRUSTED, ASLEEP = "on_trial", "trusted", "asleep"
TOOL_AT = 3                                                   # so many trusted checks make a topic a tool
TABLES = """
CREATE TABLE IF NOT EXISTS notes(path TEXT PRIMARY KEY, print TEXT, day TEXT, read_at TEXT, about TEXT, ai TEXT DEFAULT '[]', asked TEXT DEFAULT '[]', lines INTEGER,
                                 sample TEXT, yours INTEGER DEFAULT 0, stamp TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS lines(id INTEGER PRIMARY KEY, key TEXT UNIQUE, file TEXT, no INTEGER, text TEXT, head TEXT, day TEXT,
                                 state TEXT, by TEXT, topic INTEGER, addr TEXT DEFAULT '', at INTEGER DEFAULT 0, who TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS topics(id INTEGER PRIMARY KEY, slug TEXT UNIQUE, title TEXT, words TEXT, made TEXT, learned TEXT DEFAULT '[]', unknown TEXT DEFAULT '[]',
                                  done INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS checks(id INTEGER PRIMARY KEY, topic INTEGER, line INTEGER, question TEXT, if_yes TEXT, if_no TEXT, if_unknown TEXT,
                                  proof TEXT DEFAULT '[]', against TEXT DEFAULT '[]', worked INTEGER DEFAULT 0, failed INTEGER DEFAULT 0,
                                  yours TEXT DEFAULT '', made TEXT);
CREATE TABLE IF NOT EXISTS actions(id INTEGER PRIMARY KEY, time TEXT, topic INTEGER, asked TEXT, act TEXT, done_when TEXT, dont_know TEXT, uses TEXT,
                                   checks TEXT, sure INTEGER, state TEXT DEFAULT 'open', by TEXT);
CREATE TABLE IF NOT EXISTS ideas(id INTEGER PRIMARY KEY, time TEXT, kind TEXT, title TEXT, text TEXT, lines TEXT DEFAULT '[]', head TEXT DEFAULT '', ai INTEGER DEFAULT 0,
                                 sure INTEGER DEFAULT 0, state TEXT, why TEXT DEFAULT '', slug TEXT DEFAULT '', by TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS battles(id INTEGER PRIMARY KEY, time TEXT, plain TEXT, games TEXT, lines TEXT, before TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS versions(id INTEGER PRIMARY KEY, battle INTEGER, n INTEGER, way TEXT, title TEXT, text TEXT, elo INTEGER, won INTEGER, played INTEGER, why TEXT);
CREATE TABLE IF NOT EXISTS votes(id INTEGER PRIMARY KEY, time TEXT, battle INTEGER, a INTEGER, b INTEGER, won REAL, better TEXT, worse TEXT);
CREATE TABLE IF NOT EXISTS twins(path TEXT PRIMARY KEY, same TEXT);
CREATE TABLE IF NOT EXISTS nights(id INTEGER PRIMARY KEY, time TEXT, mood TEXT, problem TEXT DEFAULT '', arms INTEGER, made INTEGER DEFAULT 0, kept INTEGER DEFAULT 0, trails TEXT DEFAULT '[]', back INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS trails(src INTEGER, dst INTEGER, heat REAL, PRIMARY KEY(src, dst));
CREATE TABLE IF NOT EXISTS private(key TEXT PRIMARY KEY, stay INTEGER, by TEXT);
CREATE TABLE IF NOT EXISTS visited(line INTEGER PRIMARY KEY, times INTEGER);
CREATE TABLE IF NOT EXISTS calls(id INTEGER PRIMARY KEY, time TEXT, kind TEXT, what TEXT, answer TEXT, why TEXT);
CREATE TABLE IF NOT EXISTS tests(id INTEGER PRIMARY KEY, time TEXT, name TEXT, result TEXT);
CREATE TABLE IF NOT EXISTS questions(question TEXT PRIMARY KEY, yes REAL, no REAL, by TEXT);
"""
# these came later. An older database gets them too, and nothing in it is lost
PASS = 17                                                     # which version of the rules decided to keep a line. Older ones are looked at once more
MORE = {"lines": {"pass": "INTEGER DEFAULT 0", "worth": "INTEGER DEFAULT 0", "worth_by": "TEXT DEFAULT ''", "fresh": "TEXT DEFAULT ''", "newer": "INTEGER DEFAULT 0", "upto": "INTEGER DEFAULT 0"}, "topics": {"away": "INTEGER DEFAULT 0", "deep": "INTEGER DEFAULT 0"}}
LATER = {"battle": "INTEGER DEFAULT 0", "elo": "INTEGER DEFAULT 0", "won": "INTEGER DEFAULT 0", "played": "INTEGER DEFAULT 0", "night": "INTEGER DEFAULT 0", "branch": "TEXT DEFAULT ''", "first": "TEXT DEFAULT ''", "trail": "TEXT DEFAULT '[]'",
         "lasts": "INTEGER DEFAULT 0", "day": "TEXT DEFAULT ''", "upto": "INTEGER DEFAULT 0"}


def now():
    return time.strftime("%Y-%m-%d %H:%M")


def nice(t):
    """2026-12-25 18:01 -> Fri Dec 25 2026, 6:01 PM"""
    try:
        x = time.strptime(t, "%Y-%m-%d %H:%M")
    except (TypeError, ValueError):
        return t or "?"
    return f"{time.strftime('%a %b', x)} {x.tm_mday} {x.tm_year}, {x.tm_hour % 12 or 12}:{x.tm_min:02d} {'AM' if x.tm_hour < 12 else 'PM'}"


def status(c):
    """Where a check belongs. c = a row of checks."""
    proof, against = len(json.loads(c["proof"])), len(json.loads(c["against"]))
    if c["yours"] == "wrong" or c["failed"] - c["worked"] >= 2 or against > proof:
        return ASLEEP
    if against == 0 and (proof >= 1 or c["worked"] - c["failed"] >= 2):
        return TRUSTED
    return TRIAL


def why(c):
    """The same, in words."""
    proof, against = len(json.loads(c["proof"])), len(json.loads(c["against"]))
    if c["yours"] == "wrong":
        return "you said it's wrong"
    bits = [f"{proof} other file{'s' * (proof != 1)} say{'s' * (proof == 1)} the same"] * bool(proof) + [f"{against} say{'s' * (against == 1)} the opposite"] * bool(against)
    bits += [f"worked {c['worked']} time{'s' * (c['worked'] != 1)}"] * bool(c["worked"]) + [f"didn't work {c['failed']} time{'s' * (c['failed'] != 1)}"] * bool(c["failed"])
    return ", ".join(bits) or "nothing has proven it yet"


VERSION = 15
START = [0]                                                   # how a new line starts at filter 3 (F3_worth_it.py): 0 = nobody looked at it yet


def make_room(place):
    """What was learned before v15 still had an AI's words in it. It's put in storm_data/before_v15, not thrown away, and she starts clean."""
    if not place.db.exists():
        return False
    db = sqlite3.connect(place.db, timeout=5)
    version = db.execute("PRAGMA user_version").fetchone()[0]
    db.close()
    if version >= VERSION:
        return False
    old, n = place.data / f"before_v{VERSION}", 2
    while old.exists():
        old, n = place.data / f"before_v{VERSION}-{n}", n + 1
    place.mine(old).mkdir(parents=True)
    for f in [*place.data.glob("storm.db*"), *place.data.glob("storm.lbdb*")]:
        f.replace(place.mine(old / f.name))
    if place.learned.exists() and any(place.learned.iterdir()):
        (old / "what_I_learned").mkdir()
        for f in list(place.learned.iterdir()):
            f.replace(place.mine(old / "what_I_learned" / f.name))
    return True


class Bank:
    def __init__(self, path):
        self.db = sqlite3.connect(path, timeout=5)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(TABLES)
        for table, new in {"ideas": LATER, **MORE}.items():
            have = {r["name"] for r in self.db.execute(f"PRAGMA table_info({table})")}
            for name, kind in new.items():
                if name not in have:
                    self.db.execute(f"ALTER TABLE {table} ADD COLUMN {name} {kind}")
        self.db.execute(f"PRAGMA user_version={VERSION}")

    def all(self, sql, *a):
        return self.db.execute(sql, a).fetchall()

    def one(self, sql, *a):
        return self.db.execute(sql, a).fetchone()

    def do(self, sql, *a):
        with self.db:
            return self.db.execute(sql, a).lastrowid

    # ---------- lines ----------
    def keep(self, line, state, by, who=""):
        """state = kept (yours), dropped, skipped, proof (only used to prove a check), asked (a question or an order of yours) saved (someone else said it, and it's
        worth remembering) or private (stays here, and isn't used). who = who said it: a name, "ai", or "" when nobody knows"""
        self.do("INSERT INTO lines(key, file, no, text, head, day, state, by, addr, at, who, pass, worth) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(key) DO UPDATE SET state=excluded.state, by=excluded.by, "
                "no=excluded.no, at=excluded.at, who=excluded.who, pass=excluded.pass", line.key, line.file, line.no, line.text, line.head, line.day, state, by, line.addr, line.at, who, PASS, START[0])
        return self.one("SELECT id FROM lines WHERE key=?", line.key)["id"]

    def seen(self):
        return {r["key"] for r in self.all("SELECT key FROM lines WHERE state IN ('kept', 'dropped')")}

    def lines_of(self, topic):
        return self.all("SELECT * FROM lines WHERE topic=? AND state='kept' AND worth<>2 ORDER BY day, id", topic)

    def good_of(self, topic):
        """Only the lines that got through all the filters. What she makes something from."""
        return [r for r in self.lines_of(topic) if r["worth"] == 1]

    def curious(self, topic):
        """Things you asked about. They're no proof of what you want or decided."""
        return self.all("SELECT * FROM lines WHERE topic=? AND state='asked' ORDER BY day, id", topic)

    def loose(self):
        """Lines she kept that aren't in a topic yet."""
        return self.all("SELECT * FROM lines WHERE topic IS NULL AND state='kept' AND worth=1 ORDER BY id")

    # ---------- topics and checks ----------
    def topics(self):
        return self.all("SELECT * FROM topics WHERE away=0 ORDER BY id")

    def checks(self, topic, state=None):
        rows = self.all("SELECT * FROM checks WHERE topic=? ORDER BY id", topic)
        return [c for c in rows if state is None or status(c) == state]

    def is_tool(self, topic):
        return len(self.checks(topic, TRUSTED)) >= TOOL_AT

    def score(self, topic):
        """(how often its actions were tried, how often they worked)"""
        r = self.one("SELECT SUM(state IN ('worked','failed')) tried, SUM(state='worked') good FROM actions WHERE topic=?", topic)
        return r["tried"] or 0, r["good"] or 0

    def asleep(self, topic):
        """A tool whose actions keep failing isn't used until something works again."""
        tried, good = self.score(topic)
        return tried >= 3 and good * 3 < tried

    def add_proof(self, check, column, line):
        """One file counts once, however often it says it. column = proof or against"""
        assert column in ("proof", "against")
        have = json.loads(self.one(f"SELECT {column} x FROM checks WHERE id=?", check)["x"])
        file = lambda n: self.origin(self.one("SELECT file FROM lines WHERE id=?", n)["file"])
        if line not in have and file(line) not in {file(n) for n in have}:
            self.do(f"UPDATE checks SET {column}=? WHERE id=?", json.dumps(have + [line]), check)

    def stays(self, text):
        """Private, so it doesn't go to MiniMax: by its words, or because Qwen said so before (F1_private.py)."""
        from F1_private import key, words
        r = self.one("SELECT stay FROM private WHERE key=?", key(text))
        return words(text) or bool(r and r["stay"])

    def origin(self, file):
        """The same chat saved in two notes counts as one place."""
        r = self.one("SELECT same FROM twins WHERE path=?", file)
        return r["same"] if r else file

    def places(self, rows):
        return len({self.origin(r["file"]) for r in rows})

    # ---------- her own ideas ----------
    def throw_out(self, kind, text, why, lines=(), title="", sure=0, head="", ai=0, by=""):
        """An idea of HER OWN that isn't good enough. It's never shown as an insight or as advice, and it's written down with the reason. kind = insight, action or storm"""
        old = self.one("SELECT id FROM ideas WHERE kind=? AND text=?", kind, text)
        if old:                                               # the same one again: once in the list is enough, and what you said about it stays
            return old["id"]
        return self.do("INSERT INTO ideas(time, kind, title, text, lines, head, ai, sure, state, why, by) VALUES(?,?,?,?,?,?,?,?,'out',?,?)", now(), kind, title, text, json.dumps(list(lines)), head, ai, sure, why, by)

    def ideas(self, *states, kind="insight"):
        return self.all(f"SELECT * FROM ideas WHERE kind=? AND state IN ({','.join('?' * len(states))}) ORDER BY id DESC", kind, *states)

    # ---------- what happened to an action ----------
    def happened(self, action, state):
        """state = worked, failed or skipped. The checks behind it go up or down with it. Saying it again replaces what you said before."""
        a = self.one("SELECT * FROM actions WHERE id=?", action)
        with self.db:
            for c in json.loads(a["checks"]):
                for name, step in ((a["state"], -1), (state, 1)):
                    if name in ("worked", "failed"):
                        self.db.execute(f"UPDATE checks SET {name}=MAX(0, {name}+?) WHERE id=?", (step, c))
            self.db.execute("UPDATE actions SET state=? WHERE id=?", (state, action))

    def call(self, kind, what, answer, why=""):
        """You decided something. That's saved as yours, and never as proof."""
        self.do("INSERT INTO calls(time, kind, what, answer, why) VALUES(?,?,?,?,?)", now(), kind, what, answer, why)

    def said_before(self, kind, what):
        r = self.one("SELECT answer FROM calls WHERE kind=? AND what=? ORDER BY id DESC LIMIT 1", kind, what)
        return r["answer"] if r else ""
