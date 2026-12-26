"""W12 - the tunnels: which lines are linked. By counting words only, no AI. They live in her own LadybugDB (W2_body.py), and the tentacles walk through them.

  near   nearly the same thing, in another note or on another day
  far    another corner of your notes that only shares one rare word
  old    the same thing, from at least a month ago

Trails: a tunnel that led to an idea she kept gets warmer, and warm tunnels come first. All the others cool down a bit every night.
"""
import math
from collections import Counter, defaultdict
from datetime import date

from L2_diamonds import terms

KEEP, MOST, OLD_DAYS = 6, 4000, 30                            # tunnels of each kind from every line, lines she looks at, and how old "old" is
KINDS = ("near", "far", "old")


def material(bank, all_=False):
    """Your lines and the lessons you saved that got through the filters, every text once, the newest first. all_ = also what's not worth an idea (only for the test of old against new)."""
    have, out = set(), []
    for r in bank.all("SELECT * FROM lines WHERE state IN ('kept', 'saved')" + ("" if all_ else " AND worth=1") + " ORDER BY day DESC, id DESC"):
        same = tuple(sorted(set(terms(r["text"]))))
        if same and same not in have:
            have.add(same)
            out.append(r)
    return out[:MOST]


def days(a, b):
    try:
        return abs((date.fromisoformat(a) - date.fromisoformat(b)).days)
    except ValueError:
        return 0


class Words:
    """How special every word is, and how alike two lines are: 0 to 1."""
    def __init__(self, rows):
        self.of = {r["id"]: set(terms(f"{r['head']} {r['text']}")) for r in rows}
        self.df = Counter(w for ws in self.of.values() for w in ws)
        self.n = max(1, len(rows))
        self.size = {i: math.sqrt(sum(self.worth(w) ** 2 for w in ws)) or 1.0 for i, ws in self.of.items()}

    def worth(self, w):
        return math.log(1 + self.n / self.df[w]) if self.df[w] else math.log(1 + self.n)

    def alike(self, a, b):
        return sum(self.worth(w) ** 2 for w in self.of[a] & self.of[b]) / (self.size[a] * self.size[b])


def dig(bank, rows):
    """[(from, to, kind, how strong, why)]"""
    words, by, info = Words(rows), defaultdict(list), {r["id"]: r for r in rows}
    origin = {r["id"]: bank.origin(r["file"]) for r in rows}
    limit, rare = max(12, len(rows) // 20), max(4, len(rows) // 60)
    for i, ws in words.of.items():
        for w in ws:
            if 2 <= words.df[w] <= limit:
                by[w].append(i)
    shared = defaultdict(set)
    for w, ids in by.items():
        for n, a in enumerate(ids):
            for b in ids[n + 1:]:
                if origin[a] != origin[b]:
                    shared[(a, b)].add(w)
    out = defaultdict(list)
    for (a, b), ws in shared.items():
        same, gap = words.alike(a, b), days(info[a]["day"], info[b]["day"])
        some = " + ".join(sorted(ws, key=lambda w: (words.df[w], w))[:2])
        for x, y in ((a, b), (b, a)):
            if same >= 0.22:
                out[(x, "near")].append((same, y, f"both about {some}"))
            if same >= 0.12 and gap >= OLD_DAYS:
                out[(x, "old")].append((same * min(2.0, 1 + gap / 365), y, f"{gap} days apart, both about {some}"))
            if same < 0.22 and any(words.df[w] <= rare for w in ws) and (info[a]["topic"] is None or info[a]["topic"] != info[b]["topic"]):
                out[(x, "far")].append((max(words.worth(w) for w in ws) * (1 - same) / 10, y, f"only share {some}"))
    return [(x, y, kind, round(s, 4), why) for (x, kind), v in sorted(out.items()) for s, y, why in sorted(v, key=lambda t: (-t[0], t[1]))[:KEEP]]


class Tunnels:
    """Only looks things up, in her own graph."""
    def __init__(self, bank, place):
        import ladybug as lb
        from W2_body import NAME
        self.db = lb.Database(str(place.data / NAME), read_only=True)
        self.c = lb.Connection(self.db)
        self.heat = {(r["src"], r["dst"]): r["heat"] for r in bank.all("SELECT * FROM trails")}

    def go(self, line, kind):
        """[(to, how strong, why)], the best first. A warm trail is up to twice as strong."""
        got = self.c.execute("MATCH (a:Line {id: $x})-[t:TUNNEL]->(b:Line) WHERE t.kind = $k RETURN b.id, t.strong, t.why", {"x": line, "k": kind})
        rows = []
        while got.has_next():
            to, strong, why = got.get_next()
            rows.append((to, strong * (1 + min(1.0, self.heat.get((line, to), 0) / 4)), why))
        return sorted(rows, key=lambda t: (-t[1], t[0]))

    def lines(self):
        """The lines that have a tunnel."""
        got, out = self.c.execute("MATCH (a:Line)-[:TUNNEL]->(:Line) RETURN DISTINCT a.id"), []
        while got.has_next():
            out.append(got.get_next()[0])
        return sorted(out)

    def back(self):
        """{line: how many other notes or days say nearly the same}: how often you came back to it."""
        got, out = self.c.execute("MATCH (a:Line)-[t:TUNNEL]->(:Line) WHERE t.kind = 'near' RETURN a.id, COUNT(*)"), {}
        while got.has_next():
            i, n = got.get_next()
            out[i] = n
        return out

    def close(self):
        self.c.close()
        self.db.close()


def warm(bank, edges):
    """The tunnels behind tonight's best ideas get stronger. The rest fades, and what's cold is forgotten."""
    with bank.db:
        bank.db.execute("UPDATE trails SET heat=heat*0.8")
        bank.db.execute("DELETE FROM trails WHERE heat<0.15")
        for a, b in edges:
            bank.db.execute("INSERT INTO trails VALUES(?,?,1) ON CONFLICT(src, dst) DO UPDATE SET heat=MIN(8, heat+1)", (a, b))


def rate(bank, edges, by):
    """You said "more like this" (by 2) or "boring" (by 0.5: half as warm)."""
    with bank.db:
        for a, b in edges:
            if by > 1:
                bank.db.execute("INSERT INTO trails VALUES(?,?,2) ON CONFLICT(src, dst) DO UPDATE SET heat=MIN(8, heat+2)", (a, b))
            else:
                bank.db.execute("UPDATE trails SET heat=heat*? WHERE src=? AND dst=?", (by, a, b))
