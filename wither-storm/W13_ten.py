"""W13 - test 4: 10 storm ideas against 10 plain-search ideas. Both start at the same line, get the same order and the same writer. Only the way to the other
lines is different: the storm walks through tunnels, plain search takes the lines that look most like the first one.

The judges don't know which is which, and every pair is shown both ways around. Or you judge yourself. She wins only when it can't be luck.
  wins   → 13 tentacles      close or loses   → she stays at 3
"""
import json

import L4_bank
import W12_tunnels
import W4_tentacles
import W6_judge
from L1_past import luck
from L9_battle import beats
from W7_pick import reader

TEN = 10


def make(bank, mind, place, tell=lambda x: None, slip=lambda e: None):
    """[{"start", "storm": idea or None, "plain": idea or None}] or [] when there's too little to walk through"""
    rows = {r["id"]: r for r in W12_tunnels.material(bank)}
    words, read, tunnels, pairs = W12_tunnels.Words(list(rows.values())), reader(bank), W12_tunnels.Tunnels(bank, place), []
    origin, warnings = lambda i: bank.origin(rows[i]["file"]), W6_judge.warnings(bank)
    try:
        ids = [i for i in tunnels.lines() if i in rows]
        if len(ids) < TEN:
            return []
        for n, start in enumerate(W4_tentacles.starts("wander", ids, rows, bank, TEN, 1000 + len(bank.all("SELECT 1 FROM tests WHERE name='test 4'")))):
            move = W4_tentacles.MOVES[n % len(W4_tentacles.MOVES)]
            tell(f"storm against plain search · {n + 1} of {TEN}")
            two = {"start": rows[start]["text"], "storm": None, "plain": None}
            alike = sorted((i for i in rows if i != start), key=lambda i: (-words.alike(start, i), i))[:W4_tentacles.PLACES]
            for name, go in (("storm", lambda: W4_tentacles.Tentacle(move, tunnels, read, mind, {}, warnings).run(start, origin)),
                             ("plain", lambda: W4_tentacles.write(mind, move, [r for r in map(read, [start, *alike]) if r], warnings))):
                try:
                    x = go()
                    if x and not W6_judge.why_not(bank, x, (), 2 if name == "storm" else 1):          # the same rules for both, but plain search may stay in one note
                        two[name] = x["idea"] + (f" First step: {x['first']}" if x["first"] else "")
                except Exception as e:
                    slip(e)
            pairs.append(two)
    finally:
        tunnels.close()
    return pairs


def judged(bank, mind, pairs, tell=lambda x: None):
    """[1 = the storm, 0 = plain search, 0.5 = the same, None = nobody had one]"""
    out = []
    for n, p in enumerate(pairs, 1):
        tell(f"who's better? · {n} of {len(pairs)}")
        if not p["storm"] or not p["plain"]:                  # one of them had nothing good: then the other one wins
            out.append(None if not p["storm"] and not p["plain"] else float(bool(p["storm"])))
            continue
        got = beats(mind, p["storm"], p["plain"])
        out.append(None if got is None else 1.0 if got > 0.5 else 0.0 if got < 0.5 else 0.5)
    return out


def save(bank, results, by):
    """Counts it, saves it, and says who won."""
    won, lost = sum(r == 1 for r in results), sum(r == 0 for r in results)
    d = {"won": won, "lost": lost, "same": sum(r == 0.5 for r in results), "nothing": sum(r is None for r in results), "luck": round(luck(won, lost), 3), "by": by}
    d["verdict"] = "can't" if won + lost < 5 else "wins" if won > lost and d["luck"] <= 0.1 else "loses" if lost > won else "close"
    bank.do("INSERT INTO tests(time, name, result) VALUES(?,'test 4',?)", L4_bank.now(), json.dumps(d))
    return d
