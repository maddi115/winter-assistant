"""Step 3: what kind of question is this, and what hops does it need? Rules only.

  current   "what camera do you use?"           -> latest true fact
  history   "what camera did you use before?"   -> walk REPLACES back to the older fact
  yes_no    "do you like sushi?"                -> latest fact + its feeling (polarity)
  related   "what do you shoot the coliseum games with?" (2+ things joined) -> facts linking both, or a path

Anchors = the question's real words (same content_terms Winter's searches use).
Weak anchors ("use", "main", "still"...) help find facts but don't count as missing when absent.
"""
import re
from typing import Dict

from retrieval.gradient import content_terms
from transport import classify

HISTORY = re.compile(r"\b(used to|use to|before|previously|back then|originally|at first|first|old|older|"
                     r"last year|anymore|ago|did you use|was your|were you into|in the past)\b")
JOINERS = re.compile(r"\b(and|with|for|at|from|during|while)\b")
WEAK = {"use", "using", "used", "usual", "usually", "main", "current", "currently", "new", "old", "first",
        "still", "anymore", "before", "previously", "ago", "last", "year", "right", "fan", "play", "playing",
        "rn", "these", "day", "days", "nowaday", "time", "doe", "does", "whats", "what", "thing", "been"}

HOPS = {
    "current": ["find things", "spread", "latest version", "proof"],
    "yes_no": ["find things", "spread", "latest version", "proof"],
    "history": ["find things", "spread", "older version", "proof"],
    "related": ["find thing A", "find thing B", "connect A-B", "proof"],
}


def plan(question: str) -> Dict:
    q = classify.unslang(question)
    low = classify.norm(q)
    anchors = content_terms(q)
    strong = [a for a in anchors if a not in WEAK]
    if HISTORY.search(low):
        kind = "history"
    elif len(strong) >= 2 and JOINERS.search(low):
        kind = "related"
    elif classify.question_type(q) == "yes_no":
        kind = "yes_no"
    else:
        kind = "current"
    return {"type": kind, "anchors": anchors, "strong": strong, "hops": list(HOPS[kind])}
