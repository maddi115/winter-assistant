"""K5 - what Maddi said on a day or in a week. The real lines, in order."""
import re

ADDRESS, NEEDS, TRY = "K5", True, "k5 july 2025"
SAYS = "what the owner said on a certain day, week or month (needs the date)"

ASK = re.compile(r"\b(?:what|show|anything|which)\b.*\b(?:say|said|saying|talk|talked|talking|wrote|write|chat|chatting|messages?|do|did|doing|happen|happened|happening|up to)\b")
SHOW, FITS = 6, 130                                 # lines, and letters in a line


def match(q, text, before):
    from test_stack.brain.thalamus import META, time_range
    span = time_range(text)
    if not span or not ASK.search(q):
        return None
    rest = META.sub(" ", " " + re.sub(re.escape(span[2]), " ", text.lower()) + " ")
    rest = re.sub(r"[^\w\s]|\b(?:doing|happen|happened|happening|up|to|on|in|the|chatting|twitch|stream|all|back|like|around|during)\b", " ", rest)
    return span[2] if not rest.split() else None             # "what did you eat in july" is a real question, not this


def run(kit, about):
    import words
    from test_stack.brain.thalamus import last_time, time_range
    from toolbox.box import Out
    from toolbox.K3_count import quote, secs
    span = time_range(about, kit.now()) or time_range(f"in {about}", kit.now())
    if not span:
        return Out((f'I don\'t know when "{about}" is.',), source="")
    find = lambda a, b: [m for m in kit.messages if m.when and a <= secs(m.when) < b]
    a, b, _ = last_time((span[0] or 0, *span[1:]), find)
    there = find(a, b)
    about = re.sub(r"^(?:back in|in|on|during|from) ", "", about)
    if there and a != (span[0] or 0):                        # nothing from this july, so it's the last one you did say something in
        about = f"{about} {there[0].day[:4]}"
    if not there:
        newest = kit.messages[-1].day if kit.messages else "never"
        return Out((f'Nothing from "{about}". The newest message I have is from {newest}.',), source="every message")
    one_day, seen, best, more = len({m.day for m in there}) == 1, set(), [], []
    long, whole = lambda m: min(30, len(words.clean(m.text).split())), lambda m: len(m.text) <= FITS
    for m in sorted(there, key=lambda m: (not whole(m), -long(m))):          # the ones that say the most, and fit on the screen
        key = words.clean(m.text).lower()
        if key not in seen and len(key.split()) > 3:
            seen.add(key)
            (more if not one_day and m.day in {x.day for x in best} else best).append(m)       # from different days, if you can
    best = sorted((best + more)[:SHOW] or there[:SHOW], key=lambda m: m.when)
    lines = [f"{words.count(len(there), 'message')} from {there[0].day if one_day else about}. " + ("A few of them:" if len(there) > len(best) else "")]
    lines += [f'  {m.when[11:16] if one_day else m.day}  {quote(m.text)}' for m in best]
    return Out(tuple(x.rstrip() for x in lines), tuple((m.addr, m.text) for m in best), "the real messages")
