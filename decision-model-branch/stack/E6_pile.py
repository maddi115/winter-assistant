"""E6 - the pile and the evidence bar. Every part of your stack puts its results on one pile, and every part fills the bar.

  up to 5   how well it answers       the small reading model (match 0.91)
  +1        vector and gradient both found it
  +1        it's in the top 3 of your 60/40 ranker
  +1        your graph (PageRank, Hopscotch) or your cabinet found it too
  +1        you wrote it down in a note (the ranker, the graph and the cabinet can't see notes, so this keeps it fair)
  +1        you said it on other days too
  +1        it won again after looking a new way
  -2        it's about someone else, and you asked about yourself
  -2        a newer message says the opposite

Stasis stands above the pile: if your best results don't agree with each other, a line needs one point more to win.
The bar isn't a % chance of being right. It says how much stands behind a line.
"""
from stack import E1_search, E2_graph, E3_cabinet, E4_stasis, E5_about

# how a search is called inside  ->  what it's called on screen. The names are yours
NAMES = {"meaning": "vector", "rare words": "gradient", "60/40": "60/40", "PageRank": "PageRank", "graph": "PageRank", "links": "graph links", "Hopscotch": "Hopscotch",
         "cabinet": "cabinet", "moment": "nearby messages", "you did it": "you did it", "your corrections": "your corrections"}
ORDER = list(dict.fromkeys(NAMES.values()))
PARTS = ("gradient", "60/40", "PageRank", "Hopscotch", "cabinet", "stasis", "about you")       # what the truth test can switch off, one at a time
MOST = 10


def look(brain, t, off=()):
    """The whole stack, on one pile. A part that breaks leaves the others alone."""
    t.broke = {}
    for name, part in (("search", E1_search), ("graph", E2_graph), ("cabinet", E3_cabinet), ("stasis", E4_stasis)):
        try:
            part.look(brain, t, off)
        except Exception as e:
            t.broke[name] = f"{type(e).__name__}: {str(e)[:60]}"
    t.for_you = "about you" not in off and E5_about.asks_about_you(t)
    t.yours = E5_about.yours(t) if "about you" not in off else set()


def names(hits):
    """Which searches found these lines, in your words"""
    found = {NAMES.get(k, k) for h in hits for k in h.found}
    return [n for n in ORDER if n in found]


def points(brain, t, hits, days=1, won=False, newer=""):
    """(0 to 10, why) for lines that say the same thing. hits = the best one first"""
    h, found = brain.h, set(names(hits))
    match = hits[0].judged or 0.0
    top3 = getattr(t, "top3", set())
    note = h.is_note[hits[0].item]
    someone_else = getattr(t, "for_you", False) and not note and E5_about.about(h.items[hits[0].item]["text"]) < 0
    both = {"vector", "gradient"} <= found
    more = sorted(found & {"PageRank", "Hopscotch", "cabinet"}, key=ORDER.index)
    pieces = [(round(5 * match), f"match {match:.2f}"),
              (1 if both else 0, "vector and gradient agree"),
              (1 if any(h.same[x.item] in top3 for x in hits) else 0, "top 3 of your 60/40"),
              (1 if more else 0, " and ".join(more) + " found it too"),
              (1 if note else 0, "you wrote it down in a note"),
              (1 if days > 1 else 0, f"said on {days} days"),
              (1 if won else 0, "won again after looking a new way"),
              (-2 if someone_else else 0, "it's about someone else"),
              (-2 if newer else 0, "a newer message says the opposite")]
    return max(0, min(MOST, sum(p for p, _ in pieces))), [w for n, (p, w) in enumerate(pieces) if p or n == 0]


def tag(points, hits):
    """What the pickers see behind a line. Short, because every word costs tokens."""
    n = len(names(hits))
    return f"(evidence {points}/10, found by {n} search{'' if n == 1 else 'es'})"


def agrees(t):
    """Your stasis gate: do the best results agree? True if there's nothing to say about it."""
    s = getattr(t, "stasis", None)
    return s is None or s["passed"]


# ---------- /details: what every part found by itself, like main.py shows it ----------
def show(brain, t, short, dim=lambda x: x, paint=None):
    """The lines for the screen. short(text) cuts a line, paint = {part: how it's colored}"""
    paint, out = paint or {}, []
    label = lambda name, extra="": "   " + paint.get(name, dim)(f" {name} ") + ("  " + dim(extra) if extra else "")
    own = getattr(t, "own", [])
    line = lambda n, score, text: "      " + dim(f"{n}. {score:.2f}  ") + short(text)
    vec = sorted((c for c in own if "vector" in c["found_by"]), key=lambda c: -c["sem"])[:3]
    grad = sorted((c for c in own if "gradient" in c["found_by"]), key=lambda c: -c["grad"])[:3]
    if vec:
        out += [label("vector", "by meaning")] + [line(n, c["sem"], c["text"]) for n, c in enumerate(vec, 1)]
    if grad:
        out += [label("gradient", "from the rarest word")] + [line(n, c["grad"], c["text"]) for n, c in enumerate(grad, 1)]
    if own:
        out += [label("60/40", "your ranker, on both")] + [line(n, c["combo"], c["text"]) for n, c in enumerate(own[:3], 1)]
    s = getattr(t, "stasis", None)
    if s:
        out.append(label("stasis", f"do the best {len(s['top'])} agree? stability {s['stability']:.2f} · confidence {s['confidence']:.2f} · {'yes' if s['passed'] else 'no'}"))
    walk = getattr(t, "walk", None) or {}
    facts = [e for e in walk.get("evidence", []) if e["kind"] == "fact"]
    if facts:
        out += [label("graph", "PageRank")] + ["      " + dim(f"{n}. ") + short(e["text"]) + dim("  " + " · ".join(e["labels"][:2])) for n, e in enumerate(facts[:3], 1)]
    path = walk.get("path")
    if path:
        out.append("      " + dim("Hopscotch: " + f"[{path['steps'][0][0]}]" + "".join(f" {why} → [{n}]" for n, _, why in path["steps"][1:])))
    name, drawer = E3_cabinet.drawer(brain, t.clean or t.question)
    if name:
        out += [label("cabinet", name + ".json")] + ["      " + short(f) for f in drawer[:3]]
    for part, why in getattr(t, "broke", {}).items():
        out.append("      " + dim(f"{part} broke, so it isn't on the pile ({why})"))
    return out
