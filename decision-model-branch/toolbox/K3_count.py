"""K3 - how many times Maddi said something, and when it was first and last. Counted, not guessed."""
import re
from collections import Counter

ADDRESS, NEEDS, TRY = "K3", True, "k3 coffee"
SAYS = "how many times the owner said a word on Twitch, and the first and last time (needs the word)"

WHO = r"(?:i|you|u|maddi|we)"
TALK = r"(?:say|said|saying|mention|mentioned|talk about|talked about|bring up|brought up|use the word|type|typed|talk|talked)"
TIMES = re.compile(rf"\bhow (?:many times|often|much) (?:did|do|have|has|does) {WHO} (?:ever |even |really )?{TALK}(?: about)? (?P<x>.+)$")
WHEN = re.compile(rf"\bwhen (?:did|was) (?:the )?(?:{WHO} )?(?:first|last)(?: time)?(?: {WHO})? (?:ever )?{TALK}(?: about)? (?P<x>.+)$|"
                  rf"\bwhen was the (?:first|last) time {WHO} (?:ever )?{TALK}(?: about)? (?P<y>.+)$")
COUNT = re.compile(rf"^count (?:how many times {WHO} {TALK}(?: about)? |the word )?(?P<x>.+)$")
TAIL = re.compile(r"\s+(?:on (?:twitch|stream|chat)|in (?:chat|total|my messages|your messages)|the most|ever|before|so far|again|lol|bro)$")


def match(q, text, before):
    for rule in (TIMES, WHEN, COUNT):
        m = rule.search(q)
        if m:
            x = next(v for v in m.groupdict().values() if v)
            while TAIL.search(x):
                x = TAIL.sub("", x)
            x = re.sub(r"^(?:the |a |an |my |your |ur )", "", x).strip()
            return x or None
    return None


def run(kit, about):
    import words
    from test_stack.brain.thalamus import last_time, time_range
    from toolbox.box import Out
    from transport.classify import is_private
    if is_private(about, kit.private):
        return Out(("That's private.",), source="private topics")
    span = time_range(about, kit.now())
    what = re.sub(re.escape(span[2]), " ", about, flags=re.I).strip() if span else about
    said, during = words.says(what, kit.messages), ""
    if span and what:
        first = span[0] or 0
        a, b, during = last_time((first, *span[1:]), lambda a, b: any(a <= secs(m.when) < b for m in kit.messages if m.when))
        said = [m for m in said if m.when and a <= secs(m.when) < b]
        during = f" {during}" + (f" {year(a)}" if a != first else "")       # nothing from this july: then it's the last one you did say something in
    if not said:
        return Out((f'0 times{during}. I looked for "{what}" in all {len(kit.messages):,} messages.',), source="every message, counted")
    days = sorted({m.day for m in said})
    lines = [f'"{what}": {words.count(len(said), "message")} on {words.count(len(days), "day")}{during}.']
    months = Counter(m.when[:7] for m in said)
    if len(months) > 1:
        most = max(months.values())
        lines += [f"  {month}  {'█' * max(1, round(12 * n / most))} {n}" for month, n in sorted(months.items())[-8:]]
    first, last = said[0], said[-1]
    lines.append(f"First: {first.day}  {quote(first.text, what)}")
    picks = [(first.addr, first.text)]
    if last is not first:
        lines.append(f"Last:  {last.day}  {quote(last.text, what)}")
        picks.append((last.addr, last.text))
    return Out(tuple(lines), tuple(picks), "every message, counted")


def year(secs):
    from datetime import datetime, timezone
    return datetime.fromtimestamp(secs, timezone.utc).year


def secs(when):
    from datetime import datetime, timezone
    return datetime.strptime(when[:19] if len(when) > 10 else when + " 00:00:00", "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).timestamp()


def quote(text, word="", n=130):
    """The whole message if it's short, else one whole sentence of it (the one with the word), with [...] behind it.
    Never half a sentence: that can flip the meaning, and the wheel doesn't accept it."""
    from transport.packer import split_sentences
    text = " ".join(text.split())
    parts = [x for x in split_sentences(text) if len(x) <= n and len(x.split()) > 2]
    if len(text) <= n or not parts:
        return f'"{text}"'
    return f'"{max(parts, key=lambda x: (word.lower() in x.lower(), len(x)))}" [...]'
