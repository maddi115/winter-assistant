"""H2 - no real line fits as a reply? Look once more before giving up: the same words, and further down the list."""
from itertools import zip_longest

from marks import Pick
from retrieval.gradient import tokenize

FAR = 48                                   # how far down each list


def in_turns(*lists):
    """The best of each list first, then the second of each..."""
    return [x for row in zip_longest(*lists) for x in row if x is not None]


def fits(brain, ok, places, seen, most, words):
    """The first `most` lines that may be used as a reply. ok(pick) says if this one may. seen = lines he already said no to, and it's kept up to date."""
    out, h = [], brain.h
    for i in places:
        x = h.items[i]
        if x["kind"] != "message" or not h.same[i] or h.same[i] in seen or not 1 <= len(x["text"].split()) <= words:
            continue
        seen.add(h.same[i])
        pick = Pick(x["addr"], x["text"])
        if ok(pick):
            out.append(pick)
        if len(out) == most:
            break
    return out


def more(brain, t, message, ok):
    """New places to look: lines with the same words first ("meow" -> "meow meow"), then further down what was found before."""
    h = brain.h
    mine = set(tokenize(message))
    same = sorted((i for i in range(h.n_messages) if ok[i] and mine and mine & set(h.same[i].split())),
                  key=lambda i: (-len(mine & set(h.same[i].split())) / len(set(h.same[i].split()) | mine), i))[:FAR]
    near = h._top(h.key_vectors @ t.vector, ok, FAR) if h.has_keys else []
    return in_turns(same, near, h._top(h.vectors @ t.vector, ok, FAR))
