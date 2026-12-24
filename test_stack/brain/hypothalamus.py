"""Hypothalamus: the token budget for one question. (Sleep comes in v4.)"""

LIMIT = 1500


def about(text) -> int:
    return len(str(text)) // 4 + 1              # a rough count: about 4 letters per token


class Budget:
    def __init__(self, limit=LIMIT):
        self.limit, self.used = limit, 0

    def can_spend(self, messages, reply=120) -> bool:
        return self.used + sum(about(m["content"]) for m in messages) + reply <= self.limit

    def spend(self, messages, reply) -> int:
        self.used += sum(about(m["content"]) for m in messages) + about(reply)
        return self.used
