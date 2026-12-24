"""Basal ganglia: picks what to show, and lets go of the rest."""

SHOW = 4


def pick(t, h):
    if not t.order:
        t.sure = False
        return t
    best = t.order[0]
    if t.picked:
        t.shown = t.picked[:SHOW]
    elif best.judged is not None:
        keep = [x for x in t.order if x.judged is not None and x.judged >= max(0.3, best.judged * 0.5)]
        t.shown = (keep or t.order[:2])[:SHOW]
    else:
        graph, near = {h.same[i] for i in t.by_graph[:10]}, {h.same[i] for i in t.by_meaning[:10]}
        t.shown = [x for x in t.order if x.score >= best.score * 0.8 or h.same[x.item] in graph & near][:SHOW]
    if not t.sure:
        t.shown = t.shown[:2]
        t.flag("not sure these answer it")
    return t
