"""W9 - the morning page: one page, only with your real lines and what she already made. No AI, so it's free.

  what you keep coming back to · what you said you'd do · where you changed your mind · the ideas of the last night · one thing to do
"""
import json
from collections import defaultdict

import L4_bank
import L11_age
from L2_diamonds import terms
from L5_learned import where
from L8_insights import page as insight
from W7_pick import kept, page as idea

PLANS = L11_age.PLANS


def back_to(bank, most=3):
    """[(subject, how many notes or days, your newest line)], by counting."""
    by, out, used = defaultdict(list), [], set()
    for t in bank.topics():
        rows = bank.good_of(t["id"])
        if t["title"] and bank.places(rows) >= 3:
            out.append((bank.places(rows), t["title"], max(rows, key=lambda r: (r["day"], r["id"]))))
            used |= {r["id"] for r in rows}
    if not out:                                               # no big topics yet: the words that come back
        rows = [r for r in bank.all("SELECT * FROM lines WHERE state='kept' AND worth=1") if r["id"] not in used]
        for r in rows:
            for w in set(terms(r["text"])):
                by[w].append(r)
        out = [(bank.places(v), w, max(v, key=lambda r: (r["day"], r["id"]))) for w, v in by.items() if bank.places(v) >= 3]
    return [(name, n, r) for n, name, r in sorted(out, key=lambda t: (-t[0], t[1]))[:most]]


def said(bank, most=3):
    """What you said you'd do, the newest first, every plan once."""
    out, have = [], []
    for r in bank.all("SELECT * FROM lines WHERE state='kept' AND worth=1 AND newer=0 ORDER BY day DESC, id DESC LIMIT 3000"):
        if L11_age.is_old(L11_age.day_of(r)):                 # that's a question now: STILL WANT THIS?
            continue
        words = set(terms(r["text"]))
        if PLANS.search(r["text"]) and len(words) >= 2 and not any(len(words & h) >= 0.6 * min(len(words), len(h)) for h in have):
            out.append(r)
            have.append(words)
        if len(out) == most:
            break
    return out


def changed(bank, most=2):
    """[(a line, the line that says the opposite)]"""
    out = []
    for c in bank.all("SELECT * FROM checks WHERE against<>'[]' ORDER BY id DESC"):
        a, b = (bank.one("SELECT * FROM lines WHERE id=?", i) for i in (c["line"], json.loads(c["against"])[0]))
        if a and b and a["id"] != b["id"]:
            out.append(tuple(sorted((a, b), key=lambda r: (r["day"], r["id"]))))
    return out[:most]


def page(bank):
    """The page as lines. A part with nothing in it isn't there."""
    line = lambda r: f"  \"{r['text']}\"  {where(r)}"
    out = [f"Good morning · {L4_bank.nice(L4_bank.now())}", ""]
    got = back_to(bank)
    if got:
        out += ["YOU KEEP COMING BACK TO"] + [x for name, n, r in got for x in (f"  {name} · in {n} notes or days", "  " + line(r))] + [""]
    got = said(bank)
    if got:
        out += ["YOU SAID YOU'D DO THIS"] + [line(r) for r in got] + [""]
    got = L11_age.to_ask(bank, 3)
    if got:
        out += ["STILL WANT THIS?  (say so: /witherstorm > Still true?)"] + [line(r) for r in got] + [""]
    got = changed(bank)
    if got:
        out += ["YOU CHANGED YOUR MIND"] + [x for a, b in got for x in ("  first:" + line(a)[1:], "  then: " + line(b)[1:])] + [""]
    n = bank.one("SELECT * FROM nights WHERE made>0 ORDER BY id DESC LIMIT 1")
    if n:
        ideas = kept(bank, n["id"])
        out += [f"FROM THE STORM · night {n['id']}"] + ([x for i in ideas for x in [*("  " + y for y in idea(bank, i)), ""]] or ["  nothing good enough that night", ""])
    got = bank.ideas("new")[:2]
    if got:
        out += ["NEW INSIGHTS"] + [x for i in got for x in [*("  " + y for y in insight(i).rstrip().split("\n")), ""]]
    a = bank.one("SELECT * FROM actions WHERE state='open' ORDER BY sure DESC, id DESC LIMIT 1")
    if a:
        out += ["ONE THING TO DO", f"  {a['act']}", f"  done when: {a['done_when']}", ""]
    return out if len(out) > 2 else out + ["Nothing yet. Let her learn from your notes or chats first.", ""]


def write(bank, place):
    place.write(place.learned / "MORNING.txt", "\n".join(page(bank)))
