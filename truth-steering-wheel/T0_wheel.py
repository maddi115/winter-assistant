"""T0 - the steering wheel. It picks the right checks, compares, and steers. There is no AI in here.

  MATCH         it's the same as the real source, and the source settles it      -> proven
  NO MATCH      the source says something else                                   -> try again, with the reason
  CAN'T CHECK   there's no source that settles it                                -> best pick, not proven

Real words alone never make an answer "proven": they prove you said it, not that it answers the question.
Only your own correction (T5), a saved fact (T3) or a tool that counted or looked it up (T7) can do that.
"""
from dataclasses import dataclass, field

import T1_quote
import T2_date
import T3_fact
import T5_answer_key
import T6_private
import T7_tool
from marks import CANT, MATCH, NO_MATCH, Mark, Verdict

TRIES = 2                          # the first answer, and one more


class Wheel:
    def __init__(self, sources, key, config, now=None):      # config is needed: without it, nothing would be private
        self.sources, self.key, self.config, self.now = sources, key, config, now
        self.topics = list(config.private_topics)
        sources.owners = frozenset(h.lower() for h in config.owner_handles)

    def _safe(self, check, name, work):
        """A check that breaks is a CAN'T CHECK. It can never turn into a match."""
        try:
            return work()
        except Exception as e:
            return Mark(check, name, CANT, f"this check broke ({type(e).__name__}: {str(e)[:60]})")

    def _pick(self, claim, pick):
        out = [self._safe("T1", "real words", lambda: T1_quote.check(pick, self.sources, claim.screen))]
        mine = self._safe("T5", "your correction", lambda: T5_answer_key.check(claim.question, pick, self.key))
        if mine.result != MATCH:                             # you know better than a date does
            date = self._safe("T2", "right time", lambda: T2_date.check(claim.question, pick, self.sources, self.now))
            out += [date] if date else []
        out.append(mine)
        out.append(self._safe("T6", "nothing private", lambda: T6_private.check(pick.words, self.topics)))
        return out

    def check(self, claim) -> Verdict:
        picks = [self._pick(claim, p) for p in claim.picks]
        marks = []
        if claim.fact:
            marks.append(self._safe("T3", "saved fact", lambda: T3_fact.check(claim.fact, self.sources, self.config)))
        if claim.code:
            marks.append(Mark("T4", "code", CANT, "there's no check for code yet"))
        if claim.tool:
            marks.append(self._safe("T7", "straight from the tool", lambda: T7_tool.check(claim.tool, claim.question, claim.screen)))
        if claim.screen:
            marks.append(self._safe("T6", "nothing private", lambda: T6_private.check(claim.screen, self.topics)))
        v = Verdict(CANT, picks, marks)
        if any(m.result == NO_MATCH for m in v.all):
            v.result = NO_MATCH
        elif self._settled(claim, v):
            v.result = MATCH
        return v

    @staticmethod
    def _settled(claim, v):
        """Is there a source that settles this answer, and does nothing stay open?"""
        ok = lambda marks, name: any(m.check == name and m.result == MATCH for m in marks)
        private = [m for m in v.all if m.check == "T6"]
        if not private or any(m.result != MATCH for m in private) or claim.code:
            return False
        if claim.fact and not ok(v.marks, "T3"):
            return False
        if claim.tool and not ok(v.marks, "T7"):
            return False
        # a tool that looked something up doesn't need you to say it's right, but its quotes still have to be real
        if claim.picks and not all(ok(one, "T1") and (claim.tool or ok(one, "T5")) for one in v.picks):
            return False
        return bool(claim.fact or claim.picks or claim.tool)


@dataclass
class Drive:
    """What came out of steering."""
    claim: object = None                                     # None = nothing got through
    verdict: Verdict = None
    thrown: list = field(default_factory=list)               # [(claim, verdict)] that didn't match


def steer(wheel, suggest, tries=TRIES) -> Drive:
    """suggest(None) gives the first answer. suggest(verdict) gives the next one, knowing what was wrong with the last.
    It stops at the first answer without a NO MATCH, when there's nothing new, or when the tries are used up."""
    out, seen, verdict = Drive(), [], None
    for _ in range(tries):
        claim = suggest(verdict)
        if claim is None or claim in seen:
            break
        seen.append(claim)
        verdict = out.verdict = wheel.check(claim)
        if verdict.result != NO_MATCH:
            out.claim = claim
            break
        out.thrown.append((claim, verdict))
    return out
