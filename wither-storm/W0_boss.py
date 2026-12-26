"""W0 - the boss. Give her a problem, and she says who does it. Rules first, by counting your lines. An AI may only make it harder, never easier.

  easy          she has a tool for it: Winter answers, that costs almost nothing
  hard          there are lines about it, but no answer yet: the storm goes out
  really hard   your lines don't have it, or it's about the world outside: she writes a question you can paste to Claude
"""
import re

import L4_bank
from L2_diamonds import terms
from W5_writer import num, shape

EASY, HARD, REALLY = "easy", "hard", "really hard"
WHO = {EASY: "Winter answers it herself", HARD: "the storm goes out", REALLY: "she writes a question you can paste to Claude"}
OUTSIDE = re.compile(r"\b(?:law|legal|illegal|licen[cs]es?|permits?|tax(?:es)?|visa|latest|news|right now|this year|how much (?:does|do|is|are)|market size|competitors?|who else|statistics|average|"
                     r"api|error|bug|code|install|medical|doctor|insurance|lawsuit|patent|trademark)\b", re.I)
ASK = ("Someone asks something, and you get the lines from his own notes about it. How hard is it with only these lines?\n1 = the lines answer it\n2 = the lines don't answer it, but putting them together could give him an idea\n"
       "3 = it needs facts from the outside world, or the lines are about something else\nReply ONLY as JSON: {\"hard\": 2}")


def lines_about(rows, problem, most=12):
    """Your lines that share words with the problem, the best first."""
    want = set(terms(problem))
    found = sorted(((-len(want & set(terms(f"{r['head']} {r['text']}"))), r["state"] != "kept", -r["id"], r) for r in rows if want & set(terms(f"{r['head']} {r['text']}"))), key=lambda t: t[:3])
    return [r for *_, r in found][:most]


def sort(bank, mind, problem, rows):
    """(easy, hard or really hard, why, your lines about it)"""
    from L7_tools import shortlist
    about = lines_about(rows, problem)
    if OUTSIDE.search(problem):
        return REALLY, "it's about the world outside, and your notes don't know that", about
    if len(about) < 3 or bank.places(about) < 2:
        return REALLY, f"you only have {len(about)} line{'s' * (len(about) != 1)} about it", about
    n = num(mind.json([{"role": "system", "content": ASK}, {"role": "user", "content": f"He asks: {problem}\n\nHis lines:\n" + "\n".join("- " + r["text"] for r in about)}], shape(hard="int"), 20, "how hard is it?").get("hard"))
    if n == 3:
        return REALLY, "the lines you have are about something else, or it needs facts from outside", about
    tool = next((t for t in shortlist(bank, problem, 3) if bank.is_tool(t["id"]) and not bank.asleep(t["id"])), None)
    if n == 1 and tool:
        return EASY, f"she has a tool for it: {tool['title']}", about
    return HARD, f"you have {len(about)} lines about it from {bank.places(about)} places, but no answer yet", about


def to_paste(bank, problem, about, why):
    """The question for Claude. Only your own lines and fixed words, so nothing in it is made up."""
    from L5_learned import where
    from L7_tools import shortlist
    import json
    t = next(iter(shortlist(bank, problem, 1)), None)
    unknown = [u for u in json.loads(t["unknown"])][:3] if t else []
    mine = [r for r in about if r["state"] == "kept"][:8]
    return "\n".join([f"My problem: {problem}", ""] + (["What I wrote about it myself:"] + [f"- \"{r['text']}\" ({r['day'] or where(r)})" for r in mine] + [""] if mine else ["I haven't written anything about this yet.", ""])
                     + (["What I don't know:"] + [f"- {u}" for u in unknown] + [""] if unknown else [])
                     + ["Please:", "1. Say in one sentence what the real problem is. If I'm looking at the wrong one, say so.", "2. Give the most likely answer, and look up what you're not sure about.",
                        "3. Say what would prove that answer wrong.", "4. Give the smallest first step that shows if it works.", "No general advice. If you miss something important, ask me first.", "", f"(Winter made this, because {why}.)"])
