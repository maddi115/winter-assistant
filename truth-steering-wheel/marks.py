"""The only three things a check can say, and what gets checked."""
from dataclasses import dataclass, field

MATCH, NO_MATCH, CANT = "MATCH", "NO MATCH", "CAN'T CHECK"


@dataclass(frozen=True)
class Mark:
    """What one check said about one thing."""
    check: str                     # T1, T2 ...
    name: str                      # "real words"
    result: str                    # MATCH | NO MATCH | CAN'T CHECK
    why: str = ""                  # always filled for NO MATCH and CAN'T CHECK
    fix: str = ""                  # what the real source says, when that's known


@dataclass(frozen=True)
class Pick:
    """One line that was picked as an answer: its address and the words that were given for it."""
    addr: str
    words: str


@dataclass(frozen=True)
class Claim:
    """What the AI says the answer is. The wheel compares this to the real sources."""
    question: str
    picks: tuple = ()              # (Pick, ...) for answers made of Maddi's messages
    screen: str = ""               # everything that would be shown
    fact: tuple = ()               # (file, name, value) for answers from memory.txt or system.txt
    tool: tuple = ()               # (tool address, what it was asked about, the lines it gave back)
    code: str = ""                 # not built: Dory is on the bench


@dataclass
class Verdict:
    result: str
    picks: list = field(default_factory=list)      # [[Mark, ...], ...] in the same order as claim.picks
    marks: list = field(default_factory=list)      # marks about the whole answer

    @property
    def all(self):
        return [m for one in self.picks for m in one] + self.marks

    @property
    def proven(self):
        return self.result == MATCH

    @property
    def trail(self):
        return list(dict.fromkeys(m.check for m in self.all))

    def passed(self, n):
        """Did pick number n (from 0) get through without a NO MATCH?"""
        return all(m.result != NO_MATCH for m in self.picks[n])

    def why(self):
        """Every reason for a NO MATCH."""
        return [m.why for m in self.all if m.result == NO_MATCH]
