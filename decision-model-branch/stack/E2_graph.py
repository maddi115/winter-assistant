"""E2 - your graph: PageRank flows from the words of the question through every link, and Hopscotch jumps from fact to fact.

The code is yours: graph_memory/graph_walk.py and graph_hop.py. Facts are turned back into the messages they came from.
"""


def walk(brain, question):
    """What your graph says about this question, or {} if there's no graph (or it's from before your newest messages)."""
    g = brain.graph
    if not g.ready or g.old:
        return {}
    kept = brain.__dict__.setdefault("own_walks", {})
    if question not in kept:
        kept[question] = g.w.walk(question)
    return kept[question]


def places(brain, t, evidence):
    """The messages behind these facts, in the same order. Only from the time you asked about."""
    w, h, ok, out = brain.graph.w, brain.h, brain.h.allowed(t), []
    for e in evidence:
        if e["kind"] == "fact":
            mine = [h.by_id.get(int(m)) for m in w.fact_msgs.get(e["id"], [])]
            mine = [i for i in mine if i is not None and ok[i]]
            out += sorted(mine, key=lambda i: -h.secs[i])[:1]                 # said more than once: the newest one
    return h._unique(out, len(out) or 1)


def look(brain, t, off=()):
    t.walk = walk(brain, t.clean or t.question)
    pieces = t.walk.get("evidence", [])
    if "PageRank" not in off:
        found = places(brain, t, pieces)
        brain.h.vote(t, "PageRank", found)
        t.scores["PageRank"] = {i: 1 - 0.5 * n / max(1, len(found)) for n, i in enumerate(found)}
    path = t.walk.get("path")
    if path and "Hopscotch" not in off:
        on = {n for n, _, _ in path["steps"]}
        brain.h.vote(t, "Hopscotch", places(brain, t, [e for e in pieces if e["n"] in on]))
