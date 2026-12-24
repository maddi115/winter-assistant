"""S4 - truth against truth. The two best answers go head to head, each with its own stack of evidence. Rules only.

Lines that say the same thing are one stack: they hold each other up. Each stack fills its own bar.

The bar is filled by your whole stack: see stack/E6_pile.py. With the stack switched off, it's this:

  the first guesses                                      learned (only with truth-test/run.py --all)
  up to 5   how well its best line answers                 the same evidence, but every number comes from
  +2        a second kind of search found it               your own messages. Then a bar of 7 means:
  +1 or 2   you said it on other days too                  "7 of 10 lines like this were right in the test"
  +2        it won the last round, after looking a new way
  -2        a newer message says the opposite

One stack wins clearly -> done. It's close, or the winner is thin -> loop again, looking a new way.
The bar is NOT a % chance of being right. It only decides who wins, and when to keep looking.
"""
import math
from dataclasses import dataclass, field

import S2_find
from settings import Settings
from learning import L1_like
from stack import E6_pile
from test_stack.brain import stasis
from transport.verdict import polarity

FULL, LEAD = 7, 2                          # points a winner needs, and how far ahead it has to be
FAR, REST = 0.9, 0.5                       # one line this good, and no other stack above REST = no need to look further
LEAST = 0.3                                # below this, a line isn't worth showing
ALIKE = 0.7                                # how close two lines have to be to say the same thing
WINS, AGAIN, TIE, WEAK, NOT_SURE = "wins", "look again", "tie", "weak", "not sure"


@dataclass
class Stack:
    hits: list                             # best line first
    points: int = 0
    why: list = field(default_factory=list)
    newer: str = ""                        # address of a newer message that disagrees
    evidence: tuple = ()                   # one number for each piece of evidence, in the order of settings.EVIDENCE
    chance: float = None                   # learned points only: how often a line like this was right

    @property
    def top(self):
        return self.hits[0]

    @property
    def match(self):
        return self.hits[0].judged

    @property
    def trust(self):
        """0 to 1. The learned chance if there is one, else how well its best line answers."""
        return self.match if self.chance is None else self.chance


@dataclass
class Fight:
    stacks: list = field(default_factory=list)       # the best one first
    says: str = NOT_SURE
    far_ahead: bool = False
    names: tuple = ("A", "B")
    about: str = ""                        # "yes against no". Empty = the two best answers

    @property
    def winner(self):
        return self.stacks[0] if self.stacks else None

    @property
    def other(self):
        return self.stacks[1] if len(self.stacks) > 1 else None

    @property
    def lead(self):
        return self.winner.points - (self.other.points if self.other else 0) if self.winner else 0


def together(h, a, b):
    """Do these two lines say the same thing? Alike, and not one yes and one no."""
    p, q = polarity(h.items[a.item]["text"]), polarity(h.items[b.item]["text"])
    return p * q >= 0 and float(h.vectors[a.item] @ h.vectors[b.item]) >= ALIKE


def stack_up(h, best):
    """Put lines that say the same thing on one stack. A line only joins a stack if it fits its best line."""
    stacks = []
    for x in best:
        home = next((s for s in stacks if together(h, s.top, x)), None)
        if home:
            home.hits.append(x)
        else:
            stacks.append(Stack([x]))
    return stacks


# ---------- the evidence, as plain numbers ----------
def measure(brain, t, s, won_before, new, steady):
    """What's behind this stack. Only what the searches, the dates and the graph say, never what the line itself says."""
    h = brain.h
    good = [x for x in s.hits if x.judged >= min(REST, s.match)]
    ways = {S2_find.SOURCE.get(k, k) for x in good for k in x.found}
    days = {int(h.secs[x.item] // 86400) for x in good if h.secs[x.item] > 0 and not h.is_note[x.item]}      # a note's date is only when the file changed
    s.newer = disagrees(brain, t, s.top)
    s.evidence = (s.match, int(len(ways) > 1), min(2, max(0, len(days) - 1)),
                  int(bool(won_before and new)),             # only if there really was something new to fight
                  int(bool(s.newer)), steady)
    s.why = [w for w in (f"match {s.match:.2f}", "found in 2 ways" if len(ways) > 1 else "",
                         f"said on {len(days)} days" if len(days) > 1 else "",
                         "won again after looking a new way" if s.evidence[3] else "",
                         "a newer message says the opposite" if s.newer else "") if w]
    return s


def logit(p):
    p = min(0.99, max(0.01, p))
    return math.log(p / (1 - p))


def as_learned(evidence):
    """The same evidence, the way the learned numbers read it."""
    return (logit(evidence[0]), *evidence[1:])


def fill(brain, t, s):
    """Your whole stack fills the bar (stack/E6_pile.py)."""
    good = [x for x in s.hits if x.judged >= min(REST, s.match)]
    s.points, s.why = E6_pile.points(brain, t, good or s.hits[:1], 1 + s.evidence[2], bool(s.evidence[3]), s.newer)
    return s


def count(s, settings):
    """Turns the evidence into points, 0 to 10."""
    match, ways, days, again, newer, steady = s.evidence
    if settings.learned:
        start, *worth = settings.learned
        total = start + sum(w * x for w, x in zip(worth, as_learned(s.evidence)))
        s.chance = 1 / (1 + math.exp(-max(-30, min(30, total))))
        s.points = round(10 * s.chance)
        return s
    found = round(3 * steady) if settings.stasis else 0 if settings.once else 2 * ways
    if settings.once:
        s.why = [w for w in s.why if w != "found in 2 ways"]
    if settings.stasis:
        s.why = [w for w in s.why if w != "found in 2 ways"] + [f"stasis {steady:.2f}"]
    s.points = max(0, min(10, round(5 * match) + found + days + 2 * again - 2 * newer))
    return s


def hint(brain, t, s, settings):
    """L1: you corrected a question that's nearly the same. That moves the bar a bit, up or down."""
    right, wrong = getattr(t, "liked", ({}, set()))
    said = " ".join(brain.h.items[s.top.item]["text"].split()).lower()
    way = 1 if any(x.addr in right for x in s.hits) else -1 if said in wrong else 0
    if way:
        s.why = s.why + ["you said it's right for a question like this" if way > 0 else "you said it's wrong for a question like this"]
        if settings.learned:
            s.chance = 1 / (1 + math.exp(-(logit(s.chance) + way)))
            s.points = round(10 * s.chance)
        else:
            s.points = max(0, min(10, s.points + way * L1_like.WORTH))


# ---------- the fight ----------
def fight(brain, t, best, new, n, last=None, settings=Settings()):
    """One round. best = the lines that are left, new = what this round found, last = the fight before this one."""
    h = brain.h
    held = h.same[last.winner.top.item] if last and last.winner else None
    steady = steadiness(t, h, best)
    stacks = [measure(brain, t, s, held in {h.same[x.item] for x in s.hits}, new, steady.get(s.top.item, 0.0)) for s in stack_up(h, best)]
    yours = settings.stack and not settings.learned
    stacks = [fill(brain, t, s) if yours else count(s, settings) for s in stacks]
    full = FULL + (yours and not E6_pile.agrees(t))          # your results don't agree with each other: one point more to win
    for s in stacks:
        hint(brain, t, s, settings)
    f = Fight(sorted(stacks, key=lambda s: (-(s.chance if s.chance is not None else s.points), -s.match)))
    more = n < settings.rounds
    unheard = getattr(t, "never_heard", False) and f.winner and f.winner.match < FAR       # you never used that word: only a really good line counts
    if not f.winner or f.winner.trust < LEAST or unheard:
        f.says = AGAIN if more and (n == 1 or new) else NOT_SURE
        return f
    f.far_ahead = f.winner.trust >= FAR and all(s.trust < REST for s in f.stacks[1:]) and not f.winner.newer and not (yours and f.winner.points < FULL - 2)
    if f.far_ahead or (f.winner.points >= full and f.lead >= LEAD):
        f.says = WINS
    elif more and (n == 1 or new):
        f.says = AGAIN
    elif f.other and f.lead < LEAD and f.other.trust >= LEAST:
        f.says = TIE
    else:
        f.says = WINS if f.winner.points >= full else WEAK
    return f


def steadiness(t, h, best):
    """Probability stasis for every line that's left: StasisScore = mean / (1 + variance), over all the searches and the reranker."""
    said = stasis.opinions(t, h, reranker=True)
    return {x.item: stasis.score(said.get(x.item, [])) for x in best}


def challenge(brain, t, f):
    """Rule 1: if a newer message says the opposite of the winner, it has to be in the fight, not only mentioned.
    Returns [the new challenger], or [] if it's already in."""
    i = brain.h.by_addr.get(f.winner.newer) if f.winner and f.winner.newer else None
    if i is None or any(brain.h.same[x] == brain.h.same[i] for x in t.hits):
        return []
    brain.h.vote(t, "graph", [i])
    return [t.hits[i]]


def disagrees(brain, t, top):
    """The address of a newer message where you said the opposite, or ''."""
    try:
        pairs = brain.graph.opposites(t, [top])
    except Exception:
        return ""
    for pair in pairs:
        for addr in pair:
            i = brain.h.by_addr.get(addr)
            if i is not None and addr != top.addr and brain.h.secs[i] > brain.h.secs[top.item]:
                return addr
    return ""


def draw(points):
    return "█" * points + "░" * (10 - points)
