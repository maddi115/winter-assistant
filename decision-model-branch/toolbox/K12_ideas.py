"""K12 - the idea list: your chat messages that look like an idea, each with its address. Your notes aren't used here."""
import re

import ideas
import words

ADDRESS, NEEDS = "K12", False
SAYS = "the user's ideas, collected from their chat messages"
MOST = 8
ASK = re.compile(r"^(?:show |list |what are |what were |tell me )?(?:me )?(?:all )?(?:of )?(?:my |ur |your )?(?:idea list|ideas)(?: so far| do i have| did i have)?$|^what ideas (?:do|did) (?:i|you|u) have$")
ABOUT = re.compile(r"^(?:show |list |what |any )?(?:me )?(?:my |ur |your )?ideas (?:about|for|on|with) (.+)$|^what ideas (?:do|did) (?:i|you|u) have (?:about|for|on) (.+)$")


def match(q, text, before):
    m = ABOUT.search(q)
    return (m[1] or m[2]).strip() if m else "" if ASK.search(q) else None


def run(kit, about):
    from toolbox.box import Out
    found = ideas.find(kit.messages, about)
    source = f"your {len(kit.messages):,} chat messages, not your notes"
    if not found:
        return Out((f'No message of yours looks like an idea{f" about {about}" if about else ""}.',), source=source)
    lines = [f"{words.count(len(found), 'message')} that {'looks' if len(found) == 1 else 'look'} like an idea{f' about {about}' if about else ''}, newest first:"]
    for m in found[:MOST]:
        lines.append(f"  {m.day}  {' '.join(m.text.split())}   ({m.addr})")
    if len(found) > MOST:
        lines.append(f"  and {len(found) - MOST} more. Look for one: k12 app")
    return Out(tuple(lines), tuple((m.addr, m.text) for m in found[:MOST]), source)
