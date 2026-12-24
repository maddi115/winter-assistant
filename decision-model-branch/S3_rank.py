"""S3 - read what was found and keep the best 6. The reranker reads, the wheel throws out what can't be used."""
from marks import NO_MATCH, Claim, Pick
from settings import Settings
from test_stack.brain import stasis

FIRST, MORE, KEEP, CHECK = 20, 12, 6, 14


def ready(brain):
    r = brain.lazy.get() if hasattr(brain.lazy, "get") else brain.lazy
    brain.focus.reranker = r
    return r is not None


def rank(brain, t, new, n, wheel, thrown, settings=Settings()):
    """The best 6 so far that the wheel lets through. thrown collects {address: (check, why)}."""
    if settings.stasis:                                    # probability stasis picks which ones get read
        stasis.merge(t, brain.h)
        new = sorted(new, key=lambda h: -h.score)
    todo = [h for h in (brain.h.ranked(t) if n == 1 else new) if h.judged is None][:FIRST if n == 1 else MORE]
    brain.focus._judge(t, todo)
    best = sorted((h for h in t.hits.values() if h.judged is not None), key=lambda h: (-h.judged, -h.score))
    out, seen = [], set()
    for h in best[:CHECK * n]:
        x = brain.h.items[h.item]
        if x["kind"] != "message" or x["text"].strip().endswith("?") or brain.h.same[h.item] in seen:
            continue                                       # a question you asked someone isn't an answer
        seen.add(brain.h.same[h.item])
        v = wheel.check(Claim(t.question, (Pick(x["addr"], x["text"]),)))
        if v.result == NO_MATCH:
            m = next(m for m in v.all if m.result == NO_MATCH)
            thrown.setdefault(x["addr"], (m.check, m.why))
            continue
        out.append(h)
        if len(out) == KEEP:
            break
    return out
