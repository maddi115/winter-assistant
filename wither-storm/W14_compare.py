"""W14 - test 6: the rules of v17 against the rules of now. The same 9 places to start and the same moves, so only the rules are different.

  v17   starts anywhere in your lines, makes an idea first, and throws it out as a whole after
  now   the filters first, makes nothing from weak lines, and takes out one bad sentence instead of the whole idea

Nothing from this test is saved as an idea. When both kept one, they play each other, and nobody hears which is which.
"""
import json
from collections import Counter

import F3_worth_it
import L4_bank
import W12_tunnels
import W4_tentacles
import W6_judge
from L9_battle import beats
from W7_pick import reader

PLACES = 9


class Dug:
    """The tunnels, only in memory. Her own graph isn't touched."""
    def __init__(self, bank, rows):
        self.of = {}
        for a, b, kind, strong, why in W12_tunnels.dig(bank, rows):
            self.of.setdefault((a, kind), []).append((b, strong, why))

    def go(self, line, kind):
        return self.of.get((line, kind), [])

    def lines(self):
        return sorted({a for a, _ in self.of})


def run(bank, mind, tell=lambda x: None, slip=lambda e: None):
    """{"places", "old": {made, kept}, "new": {made, kept, stopped}, "won": [now, v17, the same]}"""
    rows = {r["id"]: r for r in W12_tunnels.material(bank, all_=True)}
    good = {r["id"]: r for r in W12_tunnels.material(bank)}
    old, new, read = Dug(bank, list(rows.values())), Dug(bank, list(good.values())), reader(bank)
    origin, warnings = lambda i: bank.origin(rows[i]["file"]), W6_judge.warnings(bank)
    ids = [i for i in old.lines() if i in rows]
    if len(ids) < 4:
        return {"places": 0}
    starts = W4_tentacles.starts("wander", ids, rows, bank, PLACES, 5000 + len(bank.all("SELECT 1 FROM tests WHERE name='test 6'")), subject=F3_worth_it.subjects(bank))
    moves = W4_tentacles.tonight(1, 3)
    door = lambda lines: F3_worth_it.door(bank, mind.near, lines)
    out = {"old": [None] * len(starts), "new": [None] * len(starts)}
    stopped, why = 0, Counter()
    for n, start in enumerate(starts):
        tell(f"v17 against now · place {n + 1} of {len(starts)}")
        for name, tunnels, d in (("old", old, None), ("new", new, door)):
            if name == "new" and start not in good:           # out at the filters: nothing is made from it
                stopped += 1
                why["the first line isn't worth an idea"] += 1
                continue
            t = W4_tentacles.Tentacle(moves[n % 3], tunnels, read, mind, {}, warnings, d)
            try:
                out[name][n] = t.run(start, origin)
                if t.stopped:
                    stopped += 1
                    why[t.stopped] += 1
            except Exception as e:
                slip(e)
    kept = {}
    for name in ("old", "new"):
        W6_judge.judge(bank, mind, [x for x in out[name] if x], tell, mend=name == "new")
        kept[name] = [x and not x["why"] for x in out[name]]
    won = [0, 0, 0]
    for n in range(len(starts)):
        if kept["old"][n] and kept["new"][n]:
            got = beats(mind, out["new"][n]["idea"], out["old"][n]["idea"])
            won[2 if got is None or got == 0.5 else 0 if got > 0.5 else 1] += 1
    d = {"places": len(starts), "old": {"made": sum(bool(x) for x in out["old"]), "kept": sum(bool(k) for k in kept["old"])}, "new": {"made": sum(bool(x) for x in out["new"]), "kept": sum(bool(k) for k in kept["new"]), "stopped": stopped},
         "won": won, "stopped": dict(why), "out": {name: [[x["idea"], x["why"]] for x in out[name] if x and x["why"]] for name in ("old", "new")}, "ideas": {name: [x["idea"] for x, k in zip(out[name], kept[name]) if k] for name in ("old", "new")}}
    bank.do("INSERT INTO tests(time, name, result) VALUES(?,'test 6',?)", L4_bank.now(), json.dumps(d))
    return d
