"""Anterior cingulate: the conflict alarm. Did the two databases find the same thing on their own?

They agree      -> easy path: show your own words, no LLM
They don't      -> hard path: the LLM may add one short sentence
The reranker checks both kinds.
"""


def compare(t, h, graph_ready=True):
    if not t.on("conflict alarm"):
        t.path = "hard"
        return t
    if not graph_ready:
        t.path = "hard"
        t.flag("no graph, so I can't compare")
        return t
    graph = {h.same[i] for i in t.by_graph[:10]}                       # compare the words: you may have said it twice
    both = [i for i in t.by_meaning[:5] if h.same[i] in graph]
    top = max(t.hits.values(), key=lambda x: x.score, default=None)
    agree = len(both) >= 2 or (top is not None and h.same[top.item] in {h.same[i] for i in both})
    t.path = "easy" if agree else "hard"
    if not agree and t.only == "note":
        t.flag("notes aren't in the graph, so check these yourself")
    elif not agree:
        t.flag("the two databases disagree, so check these yourself" if t.by_graph else
               "the graph found nothing on its own, so check these yourself")
    return t
