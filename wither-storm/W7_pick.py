"""W7 - one night of the storm, from start to end. The boss keeps 3 ideas at most, and none is fine too.

  the tentacles go out, each on its own branch   →   the judge looks at all of it   →   the best 3 get in   →   their trails get warmer

A night is one time you let her out. Every night is saved with its ideas and its trails, so you can go back to it or compare two.
"""
import json

import F3_worth_it
import L4_bank
import L11_age
import W12_tunnels
import W4_tentacles
import W6_judge
from L5_learned import where
from L8_insights import FROM_AI, PARTLY_AI, from_ai, head_of
from W8_check import real

KEEP, TRIES = 3, 4                                            # ideas in one night at most, and how many places she may try for every idea


def arms(bank):
    """3, or 13 after the storm beat plain search the last time it was tested."""
    r = bank.one("SELECT result FROM tests WHERE name='test 4' ORDER BY id DESC LIMIT 1")
    return len(W4_tentacles.MOVES) if r and json.loads(r["result"])["verdict"] == "wins" else 3


def reader(bank):
    """Opens a line, and checks if it's still in your file. Every line is looked up once."""
    known = {}

    def read(i):
        if i not in known:
            r = bank.one("SELECT * FROM lines WHERE id=?", i)
            known[i] = r if r and r["state"] in ("kept", "saved") and real(r) else None
        return known[i]
    return read


def look_back(bank):
    """Ideas from before v17 follow the new rule too: no line of yours in it = out."""
    for i in bank.ideas("new", kind="storm"):
        rows = [bank.one("SELECT state FROM lines WHERE id=?", n) for n in json.loads(i["lines"])]
        if not any(r and r["state"] == "kept" for r in rows):
            bank.do("UPDATE ideas SET state='out', why=? WHERE id=?", "there's no line of yours in it", i["id"])


def out(bank, mind, place, problem="", near=(), tell=lambda x: None, slip=lambda e: None):
    """Lets the storm out. Gives {"night", "made", "kept", "why"}. Her graph has to be made first (W2_body)."""
    rows = {r["id"]: r for r in W12_tunnels.material(bank)}
    tunnels = W12_tunnels.Tunnels(bank, place)
    try:
        ids = tunnels.lines()
        if len(ids) < 4:
            return {"night": 0, "made": 0, "kept": 0, "why": "she needs more to walk through. Let her learn from more notes or chats first"}
        many = arms(bank)
        night = bank.do("INSERT INTO nights(time, mood, problem, arms) VALUES(?,'',?,?)", L4_bank.now(), problem, many)
        mood = "problem" if problem else W4_tentacles.MOODS[(night - 1) % 3]
        bank.do("UPDATE nights SET mood=? WHERE id=?", mood, night)
        read, origin, warnings = reader(bank), lambda i: bank.origin(bank.one("SELECT file FROM lines WHERE id=?", i)["file"]), W6_judge.warnings(bank)
        seen = {r["line"]: r["times"] for r in bank.all("SELECT * FROM visited")}
        moves = W4_tentacles.tonight(night, many)
        each = 3 if many == 3 else 1
        want, tried, stopped, made = each * len(moves), 0, [], 0
        places = W4_tentacles.starts(mood, ids, rows, bank, want * TRIES, night, near, tunnels.back(), F3_worth_it.subjects(bank)) or ids[:1]
        door = lambda lines: F3_worth_it.door(bank, mind.near, lines)
        while made < want and tried < max(want, len(places)):          # a place that has nothing strong costs nothing, so she looks further
            move, start = moves[made % len(moves)], places[tried % len(places)]
            tried += 1
            tell(f"tentacle {made % len(moves) + 1} of {len(moves)} · {move[0]} · idea {made + 1} of {want}" + (f" · {len(stopped)} places had nothing strong" if stopped else ""))
            t = W4_tentacles.Tentacle(move, tunnels, read, mind, seen, (f"He wants to solve this: {problem}\n" if problem else "") + warnings, door)
            try:
                x = t.run(start, origin)
                if t.stopped:
                    stopped.append(t.stopped)
                    continue
                made += 1
            except Exception as e:                            # one tentacle that breaks never stops the others
                slip(e)
                made += 1
                continue
            if x:                                             # on its own branch: nobody sees it yet
                bank.do("INSERT INTO ideas(time, kind, title, text, first, lines, state, night, branch, trail, by, ai, head) VALUES(?,'storm',?,?,?,?,'branch',?,?,?,?,?,?)", L4_bank.now(), x["title"], x["idea"], x["first"],
                        json.dumps([r["id"] for r in x["lines"]]), night, f"night-{night}/{x['branch']}", json.dumps({"steps": x["trail"], "edges": x["edges"]}), x["by"], from_ai(x["lines"]), head_of(x["lines"]))
                for r in x["lines"]:
                    bank.do("INSERT INTO visited VALUES(?,1) ON CONFLICT(line) DO UPDATE SET times=times+1", r["id"])
    finally:
        tunnels.close()
    got = pick(bank, mind, night, tell) | {"stopped": len(stopped)}
    if stopped and not got["made"] and 2 * stopped.count(F3_worth_it.OLD) >= len(stopped):
        return got | {"why": "what's strong is old. Say what you still want first: /witherstorm > Still true?"}
    return got | {"why": "nothing strong enough tonight, so she didn't make anything"} if stopped and not got["made"] else got


def pick(bank, mind, night, tell=lambda x: None):
    """The judge looks at every branch that isn't judged yet, also from a night that was cut off. The best 3 get in."""
    rows = bank.all("SELECT * FROM ideas WHERE kind='storm' AND state='branch' ORDER BY id")
    ideas = [{"id": r["id"], "title": r["title"], "idea": r["text"], "first": r["first"], "edges": json.loads(r["trail"])["edges"], "lines": [bank.one("SELECT * FROM lines WHERE id=?", i) for i in json.loads(r["lines"])]} for r in rows]
    W6_judge.judge(bank, mind, ideas, tell)
    fine = sorted((x for x in ideas if not x["why"]), key=lambda x: (-x["elo"], -x["points"], x["id"]))
    best, had = [], [set(json.loads(i["lines"])) for i in bank.ideas("new", "right", kind="storm")]
    for x in fine:                                            # the same lines again is the same idea in other words
        mine = {r["id"] for r in x["lines"]}
        if any(len(mine & h) >= 0.6 * min(len(mine), len(h)) and len(mine & h) >= 2 for h in had):
            x["why"] = "there's a better one from the same lines"
        elif len(best) >= KEEP:
            x["why"] = f"there were {KEEP} better ones that night"
        else:
            best.append(x)
            had.append(mine)
    for x in ideas:
        bank.do("UPDATE ideas SET state=?, why=?, text=?, sure=?, elo=?, won=?, played=?, night=? WHERE id=?", "out" if x["why"] else "new", x["why"], x["idea"], x["points"], x["elo"], x["won"], x["played"], night, x["id"])
    W12_tunnels.warm(bank, {tuple(e) for x in best for e in x["edges"]})
    trails = [[r["src"], r["dst"], round(r["heat"], 3)] for r in bank.all("SELECT * FROM trails ORDER BY src, dst")]
    bank.do("UPDATE nights SET made=?, kept=?, trails=? WHERE id=?", len(ideas), len(best), json.dumps(trails), night)
    return {"night": night, "made": len(ideas), "kept": len(best), "why": "" if best else "nothing good enough tonight"}


# ---------------------------------------------------------------- your say, and going back
def rate(bank, idea, what):
    """what = right (more like this) or wrong (boring, never again)"""
    i = bank.one("SELECT * FROM ideas WHERE id=?", idea)
    bank.do("UPDATE ideas SET state=?, why=? WHERE id=?", what, "you said it's boring" if what == "wrong" else "", idea)
    if what == "right":                                       # you still want it, so its lines count as new again
        for r in [r for r in (bank.one("SELECT * FROM lines WHERE id=?", n) for n in json.loads(i["lines"])) if r and r["state"] == "kept" and L11_age.is_old(L11_age.day_of(r))]:
            L11_age.say(bank, r["id"], True)
    W12_tunnels.rate(bank, [tuple(e) for e in json.loads(i["trail"])["edges"]], 2 if what == "right" else 0.5)
    bank.call("storm", i["text"], what)


def go_back(bank, night):
    """The trails are again how they were after that night, and she goes on from there. Nothing is thrown away: every night stays in the list."""
    trails = json.loads(bank.one("SELECT trails FROM nights WHERE id=?", night)["trails"])
    with bank.db:
        bank.db.execute("DELETE FROM trails")
        bank.db.executemany("INSERT INTO trails VALUES(?,?,?)", trails)
        bank.db.execute("UPDATE nights SET back=back+1 WHERE id=?", (night,))
    return len(trails)


def kept(bank, night):
    return bank.all("SELECT * FROM ideas WHERE kind='storm' AND night=? AND state IN ('new', 'right') ORDER BY elo DESC, id", night)


def compare(bank, a, b):
    """Two nights next to each other: rows for a table."""
    out = []
    for name, f in (("Mood", lambda n, i: n["mood"]), ("Tentacles", lambda n, i: n["arms"]), ("Ideas made", lambda n, i: n["made"]), ("Kept", lambda n, i: n["kept"]),
                    ("Points, on average", lambda n, i: f"{sum(x['sure'] for x in i) / len(i):.1f} of 10" if i else "-"), ("You liked", lambda n, i: sum(x["state"] == "right" for x in i)),
                    ("Warm trails", lambda n, i: len(json.loads(n["trails"])))):
        out.append((name, *(f(bank.one("SELECT * FROM nights WHERE id=?", n), kept(bank, n)) for n in (a, b))))
    return out


# ---------------------------------------------------------------- what you read
def page(bank, i):
    """One idea of the storm."""
    import textwrap
    wrap = lambda t: textwrap.wrap(t, 72, break_long_words=False, break_on_hyphens=False)
    rows = [r for r in (bank.one("SELECT * FROM lines WHERE id=?", n) for n in json.loads(i["lines"])) if r]
    ai = {0: [], 1: [PARTLY_AI]}.get(i["ai"], [FROM_AI])
    old = L11_age.label(L11_age.newest(rows), wanted=True)
    return [f"@winterStorm [{i['branch']}] {i['title']}", *ai, *([old] if old else []), f"made {L4_bank.nice(i['time'])} · {i['sure']} of 10" + (f" · won {i['won']} of {i['played']} · Elo {i['elo']}" if i["played"] else "")] + wrap(i["text"]) \
        + ["first step: " + wrap(i["first"])[0]] + ["  " + x for x in wrap(i["first"])[1:]] + ["from:"] + [f"  \"{r['text']}\"  {where(r)}" for r in rows]


def write(bank, place):
    """what_I_learned/storm/: a file for every night, and ALL.txt with every idea that's still in."""
    folder, nights = place.learned / "storm", bank.all("SELECT * FROM nights WHERE made>0 ORDER BY id DESC")
    if not nights:
        return
    place.mine(folder).mkdir(parents=True, exist_ok=True)
    top = lambda n: f"Night {n['id']} · {L4_bank.nice(n['time'])} · {n['problem'] or n['mood']} · {n['arms']} tentacles · {n['made']} made, {n['kept']} kept"
    for n in nights:
        said = "\n".join([top(n), ""] + [x for i in kept(bank, n["id"]) for x in [*page(bank, i), ""]] + ["Nothing good enough that night."] * (not kept(bank, n["id"]))) + "\n"
        f = folder / f"night-{n['id']}.txt"
        if not f.exists() or f.read_text(encoding="utf-8") != said:
            place.write(f, said)
    every = bank.ideas("new", "right", kind="storm")
    place.write(folder / "ALL.txt", "\n".join(x for i in every for x in [*page(bank, i), ""]) if every else "Nothing good yet.\n")
