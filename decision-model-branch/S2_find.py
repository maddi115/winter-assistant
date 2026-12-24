"""S2 - find messages. Every round looks in a new way, so a second look can find what the first one missed.

  round 1   same meaning, same rare words
  round 2   localjev's facts and the graph  ("games" can lead to "valorant")
  round 3   what was said around it, and a wider search
"""
from test_stack.brain import amygdala, thalamus
from test_stack.brain.thought import Thought

ROUNDS = 3
SAYS = {1: "meaning, rare words", 2: "localjev facts, graph", 3: "nearby messages, wider"}
# searches that use the same model or the same links aren't two separate pieces of evidence
SOURCE = {"meaning": "meaning", "moment": "meaning", "rare words": "rare words", "graph": "graph", "links": "graph", "cabinet": "localjev"}


def start(brain, question, now=None):
    t = Thought(question)
    thalamus.route(t, now)
    amygdala.feel(t, brain.c.private_topics)
    if not t.private:
        brain.senses.sense(t)
    return t


def look(brain, t, n):
    """One round. Returns the lines that are new, best first."""
    before, h = set(t.hits), brain.h
    if n == 1:
        t.off = {"context keys"}
        h.recall(t)
    elif n == 2:
        if brain.cabinet.ready:
            brain.cabinet.link(t)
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
