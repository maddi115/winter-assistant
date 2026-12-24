"""K4 - what Maddi talks about most on Twitch. Counted by days, so one long rant isn't a favorite topic."""
import re

ADDRESS, NEEDS = "K4", False
SAYS = "what the owner talks about most on Twitch"

ASK = re.compile(r"\bwhat (?:topics? )?(?:do|did|does) (?:i|you|u|maddi) (?:usually |mostly |always |even |ever )?(?:talk|chat|yap|talked)(?: about)?"
                 r"(?: the)?(?: most| usually| mostly| a lot| all the time| about most| often)(?: on (?:twitch|stream)| about)?$|"
                 r"\bwhat(?: is| are|s)? (?:my|your|ur|maddis) (?:top |favorite |main |most common )?topics?\b|"
                 r"\bwhat (?:topics? )?(?:do|does) (?:i|you|u|maddi) (?:usually|mostly|always) (?:talk|chat|yap)(?: about)?\b")


def match(q, text, before):
    return "" if ASK.search(q) else None


def run(kit, about):
    import words
    from toolbox.box import Out
    days = words.by_day(kit.messages, kit.private)
    top = sorted(days.items(), key=lambda x: (-len(x[1]), x[0]))[:10]
    if not top:
        return Out(("I don't have enough messages to tell.",), source="every message, counted")
    most, total = len(top[0][1]), len({m.day for m in kit.messages})
    names = [words.as_typed(w, kit.messages) for w, _ in top]
    wide = max(map(len, names))
    lines = [f"Out of {words.count(total, 'day')} you chatted:"]
    lines += [f"  {name:{wide}}  {'█' * max(1, round(16 * len(d) / most))} {words.count(len(d), 'day')}" for name, (_, d) in zip(names, top)]
    return Out(tuple(lines), source=f"all {len(kit.messages):,} messages, counted")
