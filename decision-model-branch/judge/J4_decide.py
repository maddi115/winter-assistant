"""J4 - very sure? Then Qwen isn't needed. Not sure? Then he reads the best 6 and picks a number."""
SURE = 0.8                                             # this much of all the votes
GOOD = 0.5                                             # and the reranker has to agree that it answers


def decide(chance, choices):
    """(the lines, best first; is it sure?)"""
    best = sorted(choices, key=lambda h: -chance.get(h.item, 0.0))
    return best, bool(best) and chance.get(best[0].item, 0.0) >= SURE and best[0].judged >= GOOD
