"""Winter's own 3-vote picker, on the brain's shortlist. The AI only picks numbers. The majority wins.

One clear winner  -> no vote needed
Votes split       -> show her more lines and vote once more
Still split       -> not sure. That's probability stasis, applied to the AI.
"""
from transport import templates
from transport.picker import build_messages, vote

SHORT, WIDE = 6, 10
SILENT = "the LLM didn't answer the vote"


def ballot(t, h, llm, c, size):
    top = t.order[:size]
    lines = [{"num": n, "display": " ".join(h.items[x.item]["text"].split())[:300]} for n, x in enumerate(top, 1)]
    styles = templates.OPENERS[("FOUND", "casual")]
    msgs = build_messages(t.question, lines, c.persona_name, c.agent_label, [], c.opener_max_words, False, styles)
    r = vote(llm, msgs, len(top), c.votes, styles)
    return r["status"], [top[n - 1] for n in r["picks"]]


def decide(t, h, llm, c):
    if not t.order or llm is None:
        return t
    a, b = t.order[0].judged, t.order[1].judged if len(t.order) > 1 else 0
    if a is not None and a >= 0.9 and (b or 0) < 0.5:
        t.picked = [t.order[0]]
        return t
    status, picked = ballot(t, h, llm, c, SHORT)
    if status == "split":
        t.flag("the votes split, so she looked at more")
        status, picked = ballot(t, h, llm, c, WIDE)
    if status == "ok":
        t.picked = picked
        t.order = picked + [x for x in t.order if x not in picked]
        t.sure = True
    elif status == "error":
        t.flag(SILENT)
    else:                                         # nothing fits, or split twice
        t.sure = False
        t.flag("the votes found no answer")
    return t
