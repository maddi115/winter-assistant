"""S2 - find messages. Round 1 is your whole stack, on one pile. Every next round looks in a new way.

  round 1   your stack: vector, gradient, 60/40, PageRank, Hopscotch, cabinet (stack/), and lines where you did what's asked (buy -> "i bought")
  round 2   what your graph links to the lines that were found
  round 3   what was said around it, and a wider search
"""
import deeds
from settings import Settings
from stack import E6_pile
from test_stack.brain import amygdala, thalamus
from test_stack.brain.thought import Thought

ROUNDS = 3
SAYS = {1: "your whole stack", 2: "what your graph links to it", 3: "nearby messages, wider"}
WITHOUT = {1: "vector, gradient", 2: "cabinet, graph", 3: "nearby messages, wider"}       # with the stack switched off
# searches that use the same model or the same links aren't two separate pieces of evidence
SOURCE = {"meaning": "meaning", "moment": "meaning", "rare words": "rare words", "graph": "graph", "links": "graph", "you did it": "rare words", "60/40": "60/40", "PageRank": "graph", "Hopscotch": "graph", "cabinet": "localjev",
          "your corrections": "meaning"}


def start(brain, question, now=None):
    t = Thought(question)
    thalamus.route(t, now)
    amygdala.feel(t, brain.c.private_topics)
    if not t.private:
        brain.senses.sense(t)
    return t


def look(brain, t, n, settings=Settings()):
    """One round. Returns the lines that are new, best first."""
    before, h = set(t.hits), brain.h
    if n == 1:
        t.off = {"context keys"} | ({"rare words"} if "gradient" in settings.off else set())
        h.recall(t)
        t.never_heard = settings.fixes and deeds.never_heard(h, t, settings.notes)
        if settings.fixes:
            h.vote(t, "you did it", deeds.find(h, t), weight=2.0)
        if settings.stack:
            E6_pile.look(brain, t, settings.off)
    elif n == 2:
        if brain.cabinet.ready and not settings.stack:       # with your stack, the cabinet was already there in round 1
            brain.cabinet.link(t)
        if "PageRank" not in settings.off:
            brain.graph.link(t)
    else:
        if h.has_keys:
            t.sims["moment"] = h.key_vectors @ t.vector
            h.vote(t, "moment", h._top(t.sims["moment"], h.allowed(t), 30))
        wide = h._top(t.sims["meaning"], h.allowed(t), 60)
        h.vote(t, "meaning", [i for i in wide if i not in t.hits])
    new = [x for i, x in t.hits.items() if i not in before]
    # in round 2 and 3, first the ones the new searches put highest
    return sorted(new, key=lambda x: (min(x.found.values(), default=99), -x.score) if n > 1 else -x.score)
