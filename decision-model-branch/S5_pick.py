"""S5 - the pickers pick numbers. That's all they do: they can't write a word (NEVER_FORGET.md, rule 3).

  pick     which lines on the pile answer the question? They see how much evidence is behind every line
  reply    which real line fits as a reply to small talk?
  check    is this line any good as an answer? 1 to 4 (healing/H4_check.py)

"None" is always allowed. The code turns a number back into the real line.
With 3 votes, a number only counts if most of the votes have it. No majority = none, so she looks again.
"""
import json
from collections import Counter

CHECK = {"type": "object", "properties": {"check": {"type": "array", "items": {"type": "integer"}}}, "required": ["check"]}
GRADES = {1: "it answers the question", 2: "it's only half a sentence", 3: "it says nothing, there's no real information in it", 4: "it's about something else"}
SHAPE = {"type": "object", "properties": {"pick": {"type": "array", "items": {"type": "integer"}}}, "required": ["pick"]}
MOST = 3
PICKED, NONE, SILENT = "picked", "none", "no answer"


def _once(messages, lines, llm, heat):
    """(what happened, [places in lines]), or (no answer, None) if he isn't there at all"""
    try:
        said = llm.chat_json(messages, SHAPE, max_tokens=30, temperature=heat)
    except Exception:
        return SILENT, None
    try:
        said = json.loads(said)["pick"]
        numbers = [n - 1 for n in said if isinstance(n, int) and not isinstance(n, bool) and 1 <= n <= len(lines)]
    except (ValueError, KeyError, TypeError):
        return SILENT, []
    if said and not numbers:                                 # only numbers that aren't on the list
        return SILENT, []
    return (PICKED if numbers else NONE), list(dict.fromkeys(numbers))


def _ask(system, user, lines, llm, most, votes=1, tags=()):
    if llm is None or not lines:
        return SILENT, []
    listing = _list(lines, tags)
    messages = [{"role": "system", "content": system}, {"role": "user", "content": f"{user}\n\n{listing}"}]
    if votes == 1:
        what, numbers = _once(messages, lines, llm, 0.0)
        return what, (numbers or [])[:most]
    ballots = []
    for _ in range(votes):
        what, numbers = _once(messages, lines, llm, 0.7)
        if numbers is None:                                  # he's down: don't wait for every vote
            break
        if what != SILENT:
            ballots.append(numbers)
        if len(ballots) > votes / 2 and all(b == ballots[0] for b in ballots):
            break                                            # the last vote can't change it anymore
    if len(ballots) <= votes / 2:
        return SILENT, []
    seen = Counter(n for b in ballots for n in b)
    place = lambda n: sum(b.index(n) if n in b else len(lines) for b in ballots)
    numbers = sorted((n for n, c in seen.items() if c > votes / 2), key=lambda n: (-seen[n], place(n)))
    return (PICKED if numbers else NONE), numbers[:most]


def _list(lines, tags=()):
    return "\n".join(f"[{n}] {' '.join(x.split())[:220]}" + (f"  {tags[n - 1]}" if tags else "") for n, x in enumerate(lines, 1))


def pick(question, lines, llm, persona, votes=1, wins=(), tags=()):
    """tags = what your stack found behind every line: (evidence 8/10, found by 4 searches)"""
    before = "Examples from before:\n" + "\n".join(f"Question: {q}\nRight line: {x}" for q, x in wins) + "\n\nNow this one:\n" if wins else ""
    return _ask(f"{persona} wrote these chat lines. Which ones answer the question about {persona}?\n"
                f"pick: the numbers of the lines that answer it, best first, {MOST} at most.\n"
                "A line that only has the same topic does not answer it. If no line answers it, pick is [].\n"
                + ("evidence says how much was found behind a line. It decides when two lines answer equally well.\n" if tags else "") +
                'Reply ONLY as JSON: {"pick": [2]}', f"{before}Question: {question}", lines, llm, MOST, votes, tags)


def check(question, lines, llm, persona):
    """One number for every line, 1 to 4 (GRADES), or [] if there was no clear answer."""
    if llm is None or not lines:
        return []
    grades = "\n".join(f"{n} = {what}" for n, what in GRADES.items())
    messages = [{"role": "system", "content": f"{persona} wrote these chat lines. Someone will see them as the answer to the question.\n"
                                              f"check: one number for every line, in the same order.\n{grades}\n" 'Reply ONLY as JSON: {"check": [1, 3]}'},
                {"role": "user", "content": f"Question: {question}\n\n{_list(lines)}"}]
    try:
        said = json.loads(llm.chat_json(messages, CHECK, max_tokens=30, temperature=0.0))["check"]
    except Exception:
        return []
    return said if isinstance(said, list) and len(said) == len(lines) and all(isinstance(n, int) and not isinstance(n, bool) and n in GRADES for n in said) else []


def reply(message, lines, llm, persona):
    return _ask(f"Someone is chatting with {persona}. These are chat lines {persona} really wrote before.\n"
                "pick: the ONE line that fits best as a reply to the message. If none of them fits, pick is [].\n"
                'Reply ONLY as JSON: {"pick": [2]}', f"Message: {message}", lines, llm, 1)
