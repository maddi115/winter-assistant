"""P4 - the pick history: who picked, from how many lines, which address, how many tokens, and what it cost. No words of your messages.

It's in question_pick_history.db, next to the step log. Type  k13  to see it.
"""
import json
from datetime import datetime

GRADE = {2: "half a sentence", 3: "says nothing", 4: "about something else"}      # what H4 found (S5_pick.GRADES), short
TABLE = """CREATE TABLE IF NOT EXISTS picks(no INTEGER PRIMARY KEY, time TEXT, who TEXT, job TEXT, question TEXT, offer TEXT, picked TEXT,
    tokens_in INTEGER, tokens_out INTEGER, cost REAL, secs REAL, why TEXT)"""


def save(db, who, job, question, offer, picked, used, cost, secs, why, now=None):
    db.execute("INSERT INTO picks(time, who, job, question, offer, picked, tokens_in, tokens_out, cost, secs, why) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
               (f"{now or datetime.now():%Y-%m-%d %H:%M:%S}", who, job, question[:200], json.dumps(list(offer)), json.dumps(list(picked)), used[0], used[1], cost, round(secs, 2), why))


def last(db, most=10):
    """[dict], newest last. address = what the picked numbers stood for"""
    out = []
    for time, who, job, q, offer, picked, a, b, cost, secs, why in db.execute(
            "SELECT time, who, job, question, offer, picked, tokens_in, tokens_out, cost, secs, why FROM picks ORDER BY no DESC LIMIT ?", (most,)):
        offer, picked = json.loads(offer), json.loads(picked)
        at = [f"K{n}" for n in picked] if job == "tool" else [a + ("" if n == 1 else f" ✗ {GRADE.get(n, '?')}") for a, n in zip(offer, picked)] if job == "check" \
            else [offer[n - 1] for n in picked if 1 <= n <= len(offer)]
        out.append({"time": time, "who": who, "job": job, "question": q, "offered": len(offer), "addresses": at, "tokens": a + b, "cost": cost, "secs": secs, "why": why})
    return out[::-1]


def total(db, since=""):
    """{who: (picks, tokens, dollars)}"""
    return {w: (n, t or 0, c or 0.0) for w, n, t, c in db.execute("SELECT who, COUNT(*), SUM(tokens_in + tokens_out), SUM(cost) FROM picks WHERE time >= ? GROUP BY who", (since,))}
