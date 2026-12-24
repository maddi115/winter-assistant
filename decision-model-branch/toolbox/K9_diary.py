"""K9 - what Winter did on her own. Read from her diary."""
import re

ADDRESS, NEEDS = "K9", False
SAYS = "what Winter did on her own while the user was away (her diary)"

ASK = re.compile(r"\bwhat (?:did|have) (?:you|u) (?:do|done|been doing|been up to|find|found)\b.*\b(?:while i|when i was|on your own|alone|without me)\b|"
                 r"^(?:(?:show|read|open)(?: me)? )?(?:your|ur|the|her|winters)? ?diary$|\bwhat(?: is|s) in (?:your|ur) diary\b")


def match(q, text, before):
    return "" if ASK.search(q) else None


def run(kit, about):
    from toolbox.box import Out
    notes = (kit.diary() if kit.diary else [])[-3:]
    if not notes:
        return Out(("My diary is empty. Type /auto and I start my own time.",), source="her diary")
    lines, picks = [], []
    for n in notes:
        lines.append(f"{n['time']}  {n['title']}")
        lines += [f"  {x}" for x in n["lines"]]
        picks += [tuple(q) for q in n.get("quotes", [])]
    return Out(tuple(lines), tuple(picks), "her diary")
