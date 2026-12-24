"""H3 - when she isn't sure, write down why. It goes in the trail of that question, so later she can try those again.

Always what really happened, never "i never said that": not finding something doesn't mean you never said it.
"""
WHY = {                    # what's saved -> what's on screen
    "private": "that's private",
    "corrected": "the lines I found are ones you said are wrong",
    "wrong time": "I found something about it, but not from the time you asked about",
    "wheel": "what I found didn't get past the steering wheel",
    "none fit": "the best ones were read, and none of them answers it",
    "empty": "what I found was only half a sentence, or it didn't say anything",
    "thin": "no line had enough evidence behind it",
    "nothing": "I couldn't find anything you said that answers it",
    "no line fits": "none of your real lines fits as a reply",
}


def reason(engine):
    """Why there's no answer, or "" if there is one."""
    if engine.turn is not None and engine.turn.rows:
        return ""
    if engine.thought is not None and engine.thought.private:
        return "private"
    thrown = {c for c, _ in engine.thrown.values()}
    if engine.drive is not None:                             # an answer was there, and the wheel threw it out
        thrown |= {m.check for _, v in engine.drive.thrown for m in v.all if m.result == "NO MATCH"}
    if "T5" in thrown:
        return "corrected"
    if thrown == {"T2"}:
        return "wrong time"
    if engine.drive is not None and thrown:
        return "wheel"
    if thrown == {"H4"}:
        return "empty"
    if engine.said_none:
        return "none fit"
    last = engine.fights[-1] if engine.fights else None
    return "thin" if last is not None and any(x.trust > 0.05 for x in last.stacks) else "nothing"
