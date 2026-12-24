"""Thalamus: the switchboard. What kind of question is this, and which time is it about? Rules only."""
import calendar
import re
from datetime import datetime, timedelta, timezone

from transport import classify

MONTHS = {m.lower(): i for i, m in enumerate(calendar.month_name) if m}
MONTHS |= {m.lower(): i for i, m in enumerate(calendar.month_abbr) if m} | {"sept": 9}
MON = "|".join(sorted(MONTHS, key=len, reverse=True))
COUNT = {"a": 1, "an": 1, "one": 1, "two": 2, "couple": 2, "three": 3, "few": 3, "four": 4, "five": 5, "six": 6}
SEASONS = {"spring": 3, "summer": 6, "fall": 9, "autumn": 9, "winter": 12}

# "what did i say about", "in my notes" - these words say WHERE to look, not WHAT to look for
META = re.compile(r"\b(what|when|where|who|why|how|which|did|do|does|have|has|was|were|am|is|are|ever|i|you|u|we|me|my|your|"
                  r"say|said|says|saying|talk|talked|talking|mention|mentioned|write|wrote|written|note|notes|file|files|"
                  r"message|messages|chat|chats|remember|recall|anything|something|about|there|any|"
                  r"whats|whens|wheres|whos|whys|hows|ur)\b"
                  r"|^(?:please )?(?:show|find|tell)\b|\b(?:show|find|tell|told)(?= (?:me|you|u|us|him|her|them)\b)")      # "show me", but not "the show"
# "how do you feel about soda", "your opinion on soda": that's how you ask it. The topic is only soda
ASKING = re.compile(r"\b(?:(?:feel|feeling|think|thinking) (?=about\b)|think of\b|(?:opinions?|thoughts?) (?=(?:on|of|about)\b)|"
                    r"(?:(?<=\byour )|(?<=\bur )|(?<=\bmy ))(?:take|views?) (?=(?:on|of|about)\b))")
PERSONAL = r"(?! (?:really |usually |even )?(?:feel|like|take|sleep|spend|relax)\b)"          # "how do you feel about soda" isn't a how-to question
NOT_MEMORY = re.compile(rf"^(how (do|can|should|would) (i|you|u|we)\b{PERSONAL}|how to|can (you|u)|could (you|u)|will (you|u)|please|write|make|"
                        r"give me|tell me a|explain|recommend|what should i|should i|guess what|(?:you|u) (?:wont|will never|not gonna|arent gonna|are not gonna) (?:guess|believe))\b")
MY_PAST = re.compile(r"\b(did i|have i|was i|do i|am i|i (said|say|wrote|write|told|mentioned|talked|decided|planned|thought)|"
                     r"my (notes?|files?|plans?|messages?|chats?|ideas?)|in my|remember when|what happened)\b")


def _day(y, m=1, d=1):
    return int(datetime(y, m, d, tzinfo=timezone.utc).timestamp())


def _month(y, m):
    return _day(y, m), _day(y + (m == 12), m % 12 + 1)


def time_range(question: str, now: datetime = None):
    """(from, to, the words that said so) or None. 'to' is not included."""
    now = now or datetime.now()
    q = question.lower()
    today = _day(now.year, now.month, now.day)
    DAY = 86400

    def hit(pattern):
        return re.search(pattern, q)

    m = hit(r"\b(?:on |from )?(20\d\d)-(\d\d)-(\d\d)\b")
    if m:
        try:
            d = _day(*map(int, m.groups()))
            return d, d + DAY, m.group(0)
        except ValueError:
            pass
    m = hit(r"\btoday\b")
    if m:
        return today, today + DAY, m.group(0)
    m = hit(r"\byesterday\b")
    if m:
        return today - DAY, today, m.group(0)
    m = hit(r"\b(?:the )?(last|past|this) (week|month|year)\b")
    if m:
        which, unit = m.groups()
        if unit == "week":
            monday = today - now.weekday() * DAY
            r = (monday - 7 * DAY, monday) if which == "last" else (today - 7 * DAY, today + DAY) if which == "past" \
                else (monday, today + DAY)
        elif unit == "month":
            y, mo = (now.year, now.month - 1) if now.month > 1 else (now.year - 1, 12)
            r = _month(y, mo) if which == "last" else (today - 30 * DAY, today + DAY) if which == "past" \
                else _month(now.year, now.month)
        else:
            r = (_day(now.year - 1), _day(now.year)) if which == "last" else (today - 365 * DAY, today + DAY) \
                if which == "past" else (_day(now.year), _day(now.year + 1))
        return *r, m.group(0)
    m = hit(r"\b(?:in )?(?:the )?(?:last|past) (\d+|" + "|".join(COUNT) + r")(?: of)? (day|week|month|year)s?\b")
    if m:
        n = int(m.group(1)) if m.group(1).isdigit() else COUNT[m.group(1)]
        return today - n * {"day": 1, "week": 7, "month": 30, "year": 365}[m.group(2)] * DAY, today + DAY, m.group(0)
    m = hit(r"\b(?:about |like )?(\d+|" + "|".join(COUNT) + r")(?: of)? (day|week|month|year)s? ago\b")
    if m:
        n = int(m.group(1)) if m.group(1).isdigit() else COUNT[m.group(1)]
        size = {"day": 1, "week": 7, "month": 30, "year": 365}[m.group(2)]
        mid = today - n * size * DAY
        return mid - (size // 2) * DAY, mid + (size // 2 + 1) * DAY, m.group(0)
    m = hit(r"\b(recently|lately|these days)\b")
    if m:
        return today - 60 * DAY, today + DAY, m.group(0)
    m = hit(r"\blast (" + "|".join(SEASONS) + r")\b")
    if m:
        start = SEASONS[m.group(1)]
        y = now.year if now.month >= start + 3 else now.year - 1        # the last one that's over
        end_m = (start + 2) % 12 + 1
        return _day(y, start), _day(y + (start + 3 > 12), end_m), m.group(0)
    m = hit(rf"\b(before|after|since|until|by) (?:({MON}) )?(20\d\d)\b") or hit(rf"\b(before|after|since|until|by) ({MON})()\b")
    if m:
        word, mon, year = m.groups()
        mo = MONTHS[mon] if mon else None
        y = int(year) if year else now.year if (mo or 1) <= now.month else now.year - 1
        a, b = _month(y, mo) if mo else (_day(y), _day(y + 1))
        if word in ("before", "until", "by"):
            return None if word == "by" and not year else (0, a if word == "before" else b, m.group(0))
        return (b if word == "after" else a), today + DAY, m.group(0)
    m = hit(rf"\b(on )?(?:the )?(?:({MON})(?: the)? (\d{{1,2}})(st|nd|rd|th)?|(\d{{1,2}})(st|nd|rd|th)?(?: of)? ({MON}))(?:,? (20\d\d))?\b")
    if m:                                                                # "july 15", "on the 15th of july 2025"
        on, mon1, d1, th1, d2, th2, mon2, year = m.groups()
        mo, d = MONTHS[mon1 or mon2], int(d1 or d2)
        if on or year or th1 or th2 or (mon1 or mon2) not in ("may", "march", "mar"):      # "i may 2 times..." isn't a date
            try:
                start = _day(int(year) if year else now.year, mo, d)
                return (start, start + DAY, m.group(0)) if year or start <= today else (_day(now.year - 1, mo, d), _day(now.year - 1, mo, d) + DAY, m.group(0))
            except ValueError:
                pass                                                     # "july 45"
    m = hit(rf"\b(?:in |during |back in |last |this )?({MON}) (?:of )?(20\d\d)\b")
    if m:
        return *_month(int(m.group(2)), MONTHS[m.group(1)]), m.group(0)
    m = hit(rf"\b(in|during|back in|last|this) ({MON})\b")               # "in march", never "march" by itself
    if m:
        mo = MONTHS[m.group(2)]
        over = mo < now.month or (mo == now.month and m.group(1) != "last")
        return *_month(now.year if over else now.year - 1, mo), m.group(0)
    m = hit(r"\b(?:in|during|back in) (20\d\d)\b")
    if m:
        y = int(m.group(1))
        return _day(y), _day(y + 1), m.group(0)
    return None


def last_time(span, has):
    """"in july" without a year means the last july there's something from. span = (from, to, words), has(from, to) = is there anything?"""
    since, until, said = span
    if re.search(r"20\d\d|^(?:before|after|since|until|by)\b", said) or not re.search(rf"\b(?:{MON})\b", said) or has(since, until):
        return span

    def back(secs, years):
        d = datetime.fromtimestamp(secs, timezone.utc)
        return int(d.replace(year=d.year - years, day=min(d.day, 28) if d.month == 2 else d.day).timestamp())
    for n in range(1, 6):
        a, b = back(since, n), back(until, n)
        if has(a, b):
            return a, b, said
    return span


def wants_memory(question: str, persona="", handles=()) -> bool:
    """Is this about your messages or notes? (small talk and how-to questions aren't)"""
    q = classify.norm(question)
    if NOT_MEMORY.search(q) or not (classify.is_question(question) or MY_PAST.search(q)):
        return False
    return bool(MY_PAST.search(q)) or classify.about_me(question, persona or "\0", handles)


def route(t, now=None):
    q = classify.unslang(t.question)
    if t.on("time search"):
        r = time_range(q, now)
        if r:
            t.since, t.until, t.time_words = r
            q = re.sub(re.escape(t.time_words), " ", q, flags=re.I)
    t.clean = re.sub(r"\s+", " ", q).strip()
    topic = lambda text: re.sub(r"\s+", " ", META.sub(" ", text)).strip()
    asked = classify.norm(t.clean).rstrip("?")
    t.words = topic(ASKING.sub(" ", asked)) or topic(asked)
    t.yes_no = classify.question_type(t.clean) == "yes_no"
    low = classify.norm(t.question)
    if re.search(r"\b(my|the|in) (notes?|files?)\b", low):
        t.only = "note"
    elif re.search(r"\b(my|the|in) (chats?|messages?)\b|\btwitch\b", low):
        t.only = "message"
    return t
