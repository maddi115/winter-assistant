"""S3 - read what was found and keep the best 6. The reranker reads, the wheel throws out what can't be used.

The best of EVERY part of your stack gets read, also if no other part found it. Then the best of the whole pile.

A note is longer than a message, so the reranker also picks which line of it answers best (t.quotes).
"""
from marks import CANT, NO_MATCH, Claim, Pick
from judge import J2_judge
from settings import Settings
from stack import E5_about
from test_stack.brain import notes, stasis

FIRST, MORE, KEEP, CHECK = 20, 12, 6, 14
EACH, PILE, NEXT = 5, 26, 18               # with your whole stack: the best 5 of every part, 26 lines in round 1, 18 in every next round
SAYS_IT = 0.4                              # enough to be read by the picker, not enough to win alone
MOST, LONG = 12, 60                        # lines of one note that are read, and words in the longest line she quotes


def quote(brain, t, h):
    """The line of a note that answers best: (line, what it hangs under), kept in t.quotes. None = there's only questions in it."""
    kept = t.__dict__.setdefault("quotes", {})
    if h.item not in kept:
        said = [(s, above) for s, above in notes.sentences(brain.h.items[h.item]["text"]) if not s.endswith("?") and len(s.split()) <= LONG][:MOST]
        scores = brain.focus.reranker.scores(t.question, [f"{above}: {s}" if above else s for s, above in said]) if len(said) > 1 else [1.0] * len(said)
        kept[h.item] = max(zip(scores, range(0, -len(said), -1), said))[2] if said else None
    return kept[h.item]


def ready(brain):
    r = brain.lazy.get() if hasattr(brain.lazy, "get") else brain.lazy
    brain.focus.reranker = r
    return r is not None


def _order(brain, t, h, settings):
    """The best answer first. Nearly the same match? Then your 60/40 ranker decides."""
    if not settings.stack:
        return -h.judged, -h.score
    mine = t.scores.get("60/40", {})
    return -round(h.judged, 1), -mine.get(h.item, 0.0), -h.judged, -h.score


def lets_through(brain, t, i, wheel, thrown, settings=Settings()):
    """May this line be used at all? If not, thrown says why: {address: (check, why)}"""
    x = brain.h.items[i]
    note = x["kind"] == "note"
    if note and (not settings.notes or t.since is not None):
        return False                                       # a note has no date you said it on, so it can't answer "in july"
    if x["text"].strip().endswith("?") or brain.h.same[i] in getattr(t, "seen", ()):
        return False                                       # a question you asked someone isn't an answer. seen = "anything else?" never repeats a line
    if thrown.get(x["addr"], ("",))[0] == "H4":
        return False                                       # she looked at this one already: half a sentence, or it says nothing
    if note and settings.stack and E5_about.saved_from_elsewhere(brain, i):
        thrown.setdefault(x["addr"], ("E5", "that's a saved AI chat or code, not your own words"))
        return False
    if not note and E5_about.whose(x["text"], getattr(t, "yours", ())) == "their":
        thrown.setdefault(x["addr"], ("E5", "that's about someone else's, and you asked about yours"))
        return False
    v = wheel.check(Claim(t.question, (Pick(x["addr"], x["text"]),)))
    gone = next((m for m in v.all if note and m.check == "T1" and m.result == CANT), None)
    if gone:                                               # you changed that note, and she hasn't read it again yet
        thrown.setdefault(x["addr"], ("T1", gone.why))
        return False
    if v.result == NO_MATCH:
        m = next(m for m in v.all if m.result == NO_MATCH)
        thrown.setdefault(x["addr"], (m.check, m.why))
        return False
    return True


def to_read(brain, t, new, n, settings=Settings()):
    """Which lines get read now? Reading takes time, so not all of them."""
    unread = [h for h in brain.h.ranked(t) if h.judged is None]
    if not settings.stack:
        return unread[:FIRST] if n == 1 else [h for h in new if h.judged is None][:MORE]
    if n == 1:
        best = [h for h in unread if min(h.found.values(), default=99) <= EACH]
        return (best + [h for h in unread if h not in best])[:PILE]
    fresh = [h for h in new if h.judged is None][:MORE]      # a new round: what's new, and then what was found before but never read
    return (fresh + [h for h in unread if h not in fresh])[:NEXT]


def rank(brain, t, new, n, wheel, thrown, settings=Settings(), read=True):
    """The best 6 so far that the wheel lets through. thrown collects {address: (check, why)}."""
    if settings.stasis:                                    # probability stasis picks which ones get read
        stasis.merge(t, brain.h)
        new = sorted(new, key=lambda h: -h.score)
    todo = to_read(brain, t, new, n, settings) if read else []       # read = False: H4 threw one out, the rest is read already
    brain.focus._judge(t, todo)
    for h in todo:                                         # you ask where you went, and it says "i went to": worth a look, whatever the reranker thinks
        if brain.h.same[h.item] in getattr(t, "did", ()):
            h.judged = max(h.judged, SAYS_IT)
    t.chance = J2_judge.order(brain, t, settings.judge, settings.notes) if settings.judge else {}       # {} = no judge, the reranker's order counts
    best = sorted((h for h in t.hits.values() if h.judged is not None), key=lambda h: (-t.chance.get(h.item, 0.0), *_order(brain, t, h, settings)))
    out, seen = [], set()
    for h in best[:CHECK * n]:
        if brain.h.same[h.item] in seen or not lets_through(brain, t, h.item, wheel, thrown, settings):
            continue
        seen.add(brain.h.same[h.item])
        if brain.h.is_note[h.item] and not quote(brain, t, h):
            continue
        out.append(h)
        if len(out) == KEEP:
            break
    return out
