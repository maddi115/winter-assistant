"""The Thought: what gets passed from one brain part to the next."""
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set

# parts you can switch off, to see what gets worse without them
SWITCHES = ("context keys", "rare words", "time search", "graph vote", "graph tune-up", "note links",
            "conflict alarm", "reranker")
# parts of Winter's own design being tested. Off until the test shows they help.
EXTRAS = ("cabinet", "stasis merge", "stasis final", "3 votes")


@dataclass
class Hit:
    item: int                                  # place in the hippocampus
    addr: str
    score: float = 0.0
    found: Dict[str, int] = field(default_factory=dict)      # how it was found -> its rank there
    why: str = ""                              # graph: how it's connected
    judged: Optional[float] = None             # the reranker's 0..1


@dataclass
class Thought:
    question: str
    off: Set[str] = field(default_factory=set)
    add: Set[str] = field(default_factory=set)
    # thalamus
    clean: str = ""                            # the question without slang and time words
    words: str = ""                            # ...and without "what did i say about"
    yes_no: bool = False
    only: str = ""                             # "note" / "message" when you asked for one kind
    since: Optional[int] = None
    until: Optional[int] = None
    time_words: str = ""
    # the rest
    private: bool = False
    vector: object = None
    hits: Dict[int, Hit] = field(default_factory=dict)
    by_meaning: List[int] = field(default_factory=list)      # what the vector search alone found
    by_graph: List[int] = field(default_factory=list)        # what the graph alone found
    sims: Dict[str, object] = field(default_factory=dict)            # searches that score everything
    scores: Dict[str, Dict[int, float]] = field(default_factory=dict)  # searches that only score what they find
    picked: List[Hit] = field(default_factory=list)                  # what the 3 votes chose
    path: str = ""                             # easy | hard
    order: List[Hit] = field(default_factory=list)           # best first
    shown: List[Hit] = field(default_factory=list)
    sure: bool = False
    flags: List[str] = field(default_factory=list)
    opposite: List[tuple] = field(default_factory=list)      # (address, address) that say opposite things
    summary: str = ""
    tokens: int = 0
    trace: List[str] = field(default_factory=list)
    started: float = field(default_factory=time.time)

    def on(self, switch: str) -> bool:
        return switch not in self.off

    def flag(self, text: str):
        if text not in self.flags:
            self.flags.append(text)

    @property
    def secs(self) -> float:
        return time.time() - self.started
