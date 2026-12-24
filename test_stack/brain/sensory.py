"""Sensory cortex: turns the question into numbers, with Winter's own embedding model."""


class Senses:
    def __init__(self, embedder):
        self.embedder = embedder
        self.seen = {}

    def sense(self, t):
        q = t.clean or t.question
        if q not in self.seen:
            self.seen[q] = self.embedder.encode_query(q)
        t.vector = self.seen[q]
        return t
