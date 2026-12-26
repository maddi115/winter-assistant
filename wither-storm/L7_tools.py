"""L7 - what she learned, as tools. She gets the 5 that fit best and picks a number, or none. Then the tool runs its checks.

A tool is only questions with your proof behind them. She never writes code, so there's nothing here that can do something on your PC.
"""
import json

import L4_bank
import L11_age
import L6_actions
from L2_diamonds import terms
from L3_checks import WORDS, run
from L5_learned import limits, where
from W5_writer import num, shape
from W8_check import real

CHOOSE = ("Which of these subjects is the question about? Pick its number. If it's about something else, pick 0. A subject that only shares a word is not enough.\n"
          'Reply ONLY as JSON: {"tool": 0}')


def shortlist(bank, asked, most=5):
    """The topics that share words with the question, the best first."""
    want, out = set(terms(asked)), []
    for t in bank.topics():
        if not t["title"]:
            continue
        name, lines = set(terms(t["title"])) | set(json.loads(t["words"])), {w for r in bank.lines_of(t["id"]) for w in terms(r["text"])}
        score = 3 * len(want & name) + len(want & (lines - name))
        if score:
            out.append((-score, -bank.is_tool(t["id"]), t["id"], t))
    return [x[-1] for x in sorted(out, key=lambda x: x[:3])[:most]]


def choose(bank, near, asked):
    """The topic she uses, or None."""
    offer = shortlist(bank, asked)
    if not offer:
        return None
    n = near.json([{"role": "system", "content": CHOOSE}, {"role": "user", "content": f'The question: "{asked}"\n\n' + "\n".join(f"{n}. {t['title']} ({', '.join(json.loads(t['words']))})" for n, t in enumerate(offer, 1))}],
                  shape(tool="int"), 20, "pick a tool").get("tool")
    n = num(n)
    return offer[n - 1] if n is not None and 1 <= n <= len(offer) else None


def use(bank, mind, you, place, topic, asked, tell=lambda x: None):
    """Runs a topic for a question. Everything that's shown on the screen, as a dict."""
    t = bank.one("SELECT * FROM topics WHERE id=?", topic)
    tool, trusted = bank.is_tool(topic), bank.checks(topic, L4_bank.TRUSTED)
    checks = (trusted or bank.checks(topic, L4_bank.TRIAL))[:5]
    want = set(terms(asked))
    rows = [r for r in sorted(bank.good_of(topic), key=lambda r: (-len(want & set(terms(r["text"]))), -r["id"])) if real(r)][:20]
    out = {"title": t["title"], "tool": tool, "asleep": bank.asleep(topic), "trusted": len(trusted), "tried": bank.score(topic), "checks": [], "action": None, "why_not": ""}
    if not rows:
        return out | {"why_not": "the lines it came from aren't in your files anymore" if bank.good_of(topic) or not bank.lines_of(topic) else "there's no line about it that's worth an idea"}
    out["closest"] = [rows[0]["text"], where(rows[0])]
    rows = L11_age.still(bank, mind.near, rows[:8]) + rows[8:]          # the 8 that fit best: is there something newer about them?
    if not rows or L11_age.all_old(rows):                     # nothing new about it: then no advice is made, and MiniMax isn't asked
        last = L11_age.when(L11_age.newest(rows)) if rows else ""
        return out | {"why_not": f"the last thing you said about it is from {last}, so it may not be true anymore. Still want it? Say so: /witherstorm > Still true?" if rows else "you said something newer, so what she knew is only history"}
    tell("running its checks")
    results = run(mind, asked, checks, rows)
    out["checks"] = [[c["question"], WORDS[a], [line["text"], where(line)] if line else None] for c, a, line in results]
    if out["asleep"]:
        return out | {"why_not": "this tool is asleep, because its last actions didn't work"}
    tell("turning it into one action")
    a, why = L6_actions.make(bank, mind, you, topic, asked, rows, [r for r in results if L4_bank.status(r[0]) == L4_bank.TRUSTED], limits(place, t), tool)
    if a is None:
        return out | {"why_not": why}
    used = [bank.one("SELECT * FROM lines WHERE id=?", i) for i in json.loads(a["uses"])]
    return out | {"action": {"id": a["id"], "act": a["act"], "done_when": a["done_when"], "dont_know": a["dont_know"], "sure": a["sure"], "by": a["by"],
                             "lines": [[r["text"], where(r), "you decided" if r["by"] == "you" else ""] for r in used]}}
