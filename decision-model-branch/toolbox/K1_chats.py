"""K1 - what Maddi and Winter talk about most. Counted from the saved chats."""
import re
from collections import Counter, defaultdict

ADDRESS, NEEDS = "K1", False
SAYS = "what we (the user and Winter) talk about most in our past chats"

WE = re.compile(r"\b(?:what|which)\b.*\b(?:we|our)\b.*\b(?:talk|talked|talking|chat|chatted|chats|discuss|discussed|conversations?|convos?)\b")
MOST = re.compile(r"\b(?:most|mostly|usually|usual|often|about|topics?|always|main|mainly)\b")
THEY = re.compile(r"^(?:so )?what (?:are|were) (?:they|those|the chats|our chats|most of them)(?: mostly| usually| mainly)?(?: about)?(?: mostly| usually)?$")


def match(q, text, before):
    if THEY.match(q) and ("chats" in q or before in ("winter", "K1")):
        return ""
    return "" if WE.search(q) and MOST.search(q) and " did we " not in f" {q} " else None


def run(kit, about):
    import words
    from toolbox.box import Out
    from transport.classify import private_pattern
    rows = [r for r in kit.storage._rows().to_dict("records") if str(r.get("user", "")).strip()]
    if not rows:
        return Out(("We don't have any saved chats yet.",), source="saved chats")
    hidden = private_pattern(kit.private)
    rows = [r for r in rows if not (hidden and hidden.search(r["user"]))]
    chats = {r["conversation_id"] for r in rows}
    said = Counter(" ".join(re.findall(r"[\w']+", r["user"].lower())) for r in rows)
    where = defaultdict(set)
    for r in rows:
        for w in set(words.topics(r["user"])):
            where[w].add(r["conversation_id"])
    top = sorted(where.items(), key=lambda x: (-len(x[1]), x[0]))
    top = [(w, len(c)) for w, c in top if len(c) > 1][:6] or [(w, len(c)) for w, c in top][:4]
    lines = [f"{words.count(len(chats), 'chat')}, {words.count(len(rows), 'message')} from you."]
    again = [(s, n) for s, n in said.most_common(3) if n > 2 and s]
    if again:
        lines.append("You say this the most: " + ", ".join(f'"{s[:40]}" ({n} times)' for s, n in again))
    if top:
        lines.append("Topics: " + ", ".join(f"{w} ({words.count(n, 'chat')})" for w, n in top))
    return Out(tuple(lines), source="our saved chats, counted")
