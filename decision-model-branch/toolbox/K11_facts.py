"""K11 - what's true right now: the facts you told her, or put in facts.txt. Every one with where it came from."""
import re

import words

ADDRESS, NEEDS = "K11", False
SAYS = "the facts the user saved, like their favorite yogurt right now"
ASK = re.compile(r"^(?:show |list |what are )?(?:me )?(?:all )?(?:my |your |ur |the )?facts$|^what do you know (?:about me )?for sure$")


def match(q, text, before):
    return "" if ASK.search(q) else None


def from_where(address, by, kit):
    if by == "notes":
        note = next((n for n in kit.notes if n.addr == address), None)
        return f"{address} {note.path.rsplit('/', 1)[-1]}" if note else address
    return f"you told me, {address}" if address else "you told me"


def run(kit, about):
    from toolbox.box import Out
    facts = kit.facts.now() if kit.facts else []
    if about:
        one = kit.facts.asked(about) if kit.facts else None
        if one is None:
            return Out((f'I have no saved fact called "{about}".',), source="your saved facts")
        name, value, address, since, _, by = one
        before = [r for r in kit.facts.history(name) if r[4]]
        lines = [value, f"{name}, since {since[:10]} · {from_where(address, by, kit)}"]
        if before:
            lines.append(f"before that: {before[-1][1]} (until {before[-1][4][:10]})")
        return Out(tuple(lines), source="your saved facts")
    if not facts:
        return Out(("No facts yet. Tell me one, like: remember my favorite yogurt is greek yogurt", "Or put them in a note called facts.txt, one per line: favorite yogurt = greek yogurt"), source="your saved facts")
    lines = [f"{words.count(len(facts), 'fact')}, true right now:"] + [f"  {name}: {value}   ({from_where(address, by, kit)})" for name, value, address, _, _, by in facts[-20:]]
    return Out(tuple(lines), source="your saved facts")
