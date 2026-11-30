"""Step 1: chat (+ localjev's cabinet) -> Messages, Sessions, People, Facts, Things. Rules only, no LLM.

Episodes: every non-private message (yours, and viewers' near yours) with its session.
Facts: things YOU said about yourself (below), with slots, typed links and moment/lasting.

A message becomes a Fact when it's something you said about yourself:
  - first person ("i", "my", "we") or a "fav ..." / "ew ..." line   (same test as Winter's search)
  - not a question (doesn't end with "?")
  - not a private topic (config private_topics)
  - has at least one real word (content_terms, same words Winter's gradient search uses)

The same thing said again ("my main camera is the a7iii" / "the a7iii is my main camera")
becomes ONE fact with support 2, not two facts.

Things = the words a fact is about (stemmed: games -> game), plus cabinet drawers as topics.
"""
import bisect
import glob
import json
import math
import os
import re
from collections import Counter
from datetime import datetime, timezone
from typing import Dict, List

from retrieval.gradient import STOP_WORDS, content_terms, stem, tokenize
from retrieval.evidence_search import FIRST_PERSON, REACTION, FAVORITE
from transport import classify
from transport.verdict import polarity

PAST = re.compile(r"\b(used to|use to|no longer|not anymore|dont anymore|quit|stopped|back in the day|"
                  r"when i was)\b")
MAX_TERMS = 12          # words linked per fact (the rest are noise in long messages)
MAX_WORDS = 40          # longer than this = a paste (email, ad, copypasta), not something you said
MENTION = re.compile(r"'?@\w+")
# chat filler: real words, but never what a fact is ABOUT (they made junk links like "cuz" -> "cuz")
FILLER = {
    "cuz", "cause", "because", "becuz", "bc", "mostly", "made", "make", "making", "gonna", "ima", "imma", "wanna",
    "gotta", "kinda", "sorta", "shit", "fuck", "fucking", "fuckin", "fucked", "lmao", "lmfao", "lmaoo", "lmaooo",
    "bro", "bruh", "dude", "man", "yeah", "yea", "ok", "okay", "tho", "though", "btw", "idk", "dont", "didnt",
    "cant", "wont", "thats", "its", "ive", "alot", "wtf", "omg", "haha", "hahaha", "xd", "xdd", "xddd", "ngl",
    "tbh", "fr", "lowkey", "deadass", "damn", "hell", "god", "gosh", "holy", "ass", "guy", "guys", "people",
    "today", "tonight", "tomorrow", "tommorow", "yesterday", "right", "well", "even", "always", "anyways", "anyway",
    "never", "every", "something", "anything", "everything", "nothing", "someone", "everyone", "feel", "felt",
    "think", "thought", "said", "say", "saying", "look", "looking", "gotten", "getting", "came", "come", "went",
    "doing", "done", "bad", "good", "great", "nice", "cool", "awesome", "best", "worst", "big", "little",
    "eww", "ewww", "ew", "wow", "yo", "hey", "hi", "hello", "thank", "thanks", "pls", "please", "sure",
    # change words: they say a fact CHANGED, they're never what it's about
    "now", "new", "anymore", "switched", "switching", "switch", "instead", "nowaday", "nowadays", "longer",
    "upgraded", "upgrade", "changed", "replaced", "moved", "ditched", "stopped", "quit", "finally",
}


def to_secs(ts: str, date: str = "") -> int:
    for value in (ts, date):
        if not value:
            continue
        try:
            dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return int(dt.timestamp())
        except Exception:
            continue
    return -1


def is_about_me(text: str) -> bool:
    toks = set(tokenize(text))
    return bool(toks & FIRST_PERSON) or bool(REACTION.search(text)) or bool(FAVORITE.search(text))


def fact_key(terms: List[str], pol: int, past: bool) -> str:
    return f"{' '.join(sorted(set(terms)))}|{pol}|{int(past)}"


# ---------------------------------------------------------------- slots, typed links, moments
# words that name a slot when they end a "i got a new ..." phrase
SLOT_NOUNS = {   # the ONLY words "my X is ..." / "i got a new X" can make a slot from
    "camera", "cam", "phone", "car", "bike", "bicycle", "job", "pc", "laptop", "computer", "lens", "mic",
    "keyboard", "mouse", "headset", "headphones", "monitor", "tv", "console", "dog", "cat", "apartment",
    "setup", "gpu", "drone", "tripod", "channel", "truck", "gym", "shoes", "glasses", "router", "controller",
}
ARTICLES = {"a", "an", "the", "my", "some", "this", "that", "these", "those", "me", "myself", "his", "her"}
CLAUSE_END = re.compile(r"\b(and|but|with|for|because|cuz|cause|bc|lol|lmao|lmfao|when|while|so|tho|though|if|"
                        r"that|which|since|or|rn|right now|today|tonight|now|again|too|also|btw|ngl|tbh|fr|"
                        r"i|im|is|are|was|were|to|of|in|on|at|by|from|just|like|not|anyways|anyway|this|"
                        r"cant|dont|didnt|but|every|everyday|always|usually|daily|all the time)\b")
BAD_VALUE_START = {"to", "it", "that", "this", "them", "him", "her", "like", "my", "u", "you", "ur", "what",
                   "how", "who", "when", "why", "where", "all", "some", "any"}
SINGLE = "single"     # one value at a time (camera, phone, job): a new value is SAID_LATER than the old
MULTI = "multi"       # many at once (play, drink, watch): values just stack
SLOT_PATTERNS = [
    (re.compile(r"\bmy (?:main |new |current |fav |fave |favorite |favourite |daily |go to |only )?"
                r"(?P<slot>[a-z0-9]+) (?:is|was|=)(?: now| currently| still| prob| probably)? (?P<value>.+)"), SINGLE),
    (re.compile(r"\bi (?:switched|switching|moved|upgraded|changed)(?: my (?P<slot>[a-z0-9]+))?(?: over)? to "
                r"(?P<value>.+)"), SINGLE),
    (re.compile(r"\bi (?:just |finally )?(?:got|bought|copped|picked up|ordered) (?:me |myself )?(?P<value>.+)"), SINGLE),
    (re.compile(r"\bi (?:always |usually |mostly |only |still |really |mainly |just )?"
                r"(?P<verb>use|main|play|drink|eat|watch|work at|work for|work as|live in|shoot with|stream on|"
                r"listen to|ride|drive) (?P<value>.+)"), MULTI),
]
MEDIA = r"(?:photos?|pics?|pictures?|videos?|vids?|clips?|footage|shots|a pic|a photo|a video)"
NOT_PLACE = {"see", "take", "check", "visit", "get", "buy", "eat", "sleep", "bed", "play", "watch", "go", "make",
             "do", "talk", "work", "protest", "chill", "pick", "grab", "meet", "help", "find", "try", "use",
             "night", "morning", "noon", "midnight", "first", "least", "all", "once", "home", "it", "that"}
REL_PATTERNS = [
    # "i shot the game with my a7iv" / "took pics of the game with my phone" - never "took a taxi with..."
    ("shot_with", re.compile(r"\b(?:shot|shoot|shooting|filmed|film|filming|recorded|record|recording)\b "
                             r"(?P<a>[a-z0-9 ]{1,40}?) (?:with|on) (?:my |the |a |an )?(?P<b>[a-z0-9 ]{2,30})")),
    ("shot_with", re.compile(r"\btook " + MEDIA + r" (?:of )?(?:the |my |a )?(?P<a>[a-z0-9 ]{1,30}?) (?:with|on) "
                             r"(?:my |the |a |an )?(?P<b>[a-z0-9 ]{2,30})")),
    ("from", re.compile(r"\b(?P<a>" + MEDIA + r")\b (?:from|of|at) (?:the |my |that |this |last )?(?P<b>[a-z0-9 ]{2,30})")),
    ("used_for", re.compile(r"\bi (?:use|used) (?:my |the |a )?(?P<a>[a-z0-9 ]{2,25}?) for (?:the |my |a )?"
                            r"(?P<b>[a-z0-9 ]{2,30})")),
    # places: "i was at the coliseum", "i went to the punk bar" - never "i went to take a nap"
    ("at", re.compile(r"\bi (?:was|am|im|work|worked|shot|shoot|went|go|be) at (?:the |a |this |that )?(?P<b>[a-z0-9 ]{2,30})")),
    ("at", re.compile(r"\bi (?:went|go|going|drove|rode|biked|walked) to (?:the |a |this |that )(?P<b>[a-z0-9 ]{2,30})")),
]
MOMENT = re.compile(r"\b(right now|rn|atm|at the moment|today|tonight|this morning|this afternoon|currently|"
                    r"just now|real quick|at this moment)\b")
PROGRESSIVE = re.compile(r"\b(?:im|i am)\s+(?:\w+\s+)?\w+ing\b")
HABIT = re.compile(r"\b(always|every|usually|daily|everyday|all the time|often|mostly|never|whenever|each)\b")


def norm_text(text: str) -> str:
    return re.sub(r"\s+", " ", MENTION.sub(" ", text.lower().replace("'", "").replace("’", ""))).strip()


def clean_phrase(phrase: str, max_words: int = 4) -> str:
    """'the a7iv for the coliseum games lol' -> 'a7iv'"""
    phrase = re.split(r"[.,!?;:()\[\]\"]", phrase)[0]
    m = CLAUSE_END.search(phrase)
    if m:
        phrase = phrase[:m.start()]
    toks = [t for t in re.findall(r"[a-z0-9]+", phrase)]
    while toks and toks[0] in ARTICLES:
        toks = toks[1:]
    toks = [t for t in toks if t not in FILLER][:max_words]
    return " ".join(toks)


def find_slot(low: str):
    """-> (slot, value, kind) or None. Pure patterns.
    One-value slots only for SLOT_NOUNS words (camera, phone, job...): "my body is..." never becomes a slot."""
    for pat, kind in SLOT_PATTERNS:
        m = pat.search(low)
        if not m:
            continue
        raw = m.group("value").strip()
        if not raw or raw.split()[0] in BAD_VALUE_START:      # "i use to...", "i use it for..."
            continue
        value = clean_phrase(raw)
        slot = (m.groupdict().get("slot") or m.groupdict().get("verb") or "").replace(" ", "_")
        toks = value.split()
        if not slot:                                  # "i got a new camera" / "i got the a7iv camera"
            nouns = [t for t in toks if stem(t) in SLOT_NOUNS or t in SLOT_NOUNS]
            if not nouns:
                continue
            slot = nouns[-1]
            toks = [t for t in toks if t != slot and t != "new"]
            value = " ".join(toks) or "(new)"
        if not value or not [t for t in value.split() if t not in STOP_WORDS and t not in FILLER] and value != "(new)":
            continue
        if kind == SINGLE and stem(slot) not in SLOT_NOUNS and slot not in SLOT_NOUNS:
            continue
        return stem(slot), value, kind
    return None


def find_rels(low: str) -> List[tuple]:
    """-> [(kind, a_terms, b_terms)]. 'at' links from 'me'."""
    out = []
    for kind, pat in REL_PATTERNS:
        for m in pat.finditer(low):
            braw = m.group("b").strip()
            if not braw or braw.split()[0] in BAD_VALUE_START or (kind == "at" and braw.split()[0] in NOT_PLACE):
                continue
            a = ["me"] if kind == "at" else fact_terms(clean_phrase(m.group("a")))[:2]
            b = fact_terms(clean_phrase(braw))[:2]
            if a and b and (kind, a, b) not in out:
                out.append((kind, a, b))
    return out


REACTION_ONLY = re.compile(r"^[\W_]*(?:x+d+|l+o+l+|l+m+a+o+|e+w+|w+t+f+|o+m+g+|h+a+h+a+|i+m+ dying|bruh+|"
                           r"no+|ye+s+|ya+|ok+)[\W\w]{0,12}$", re.I)


def is_reaction(text: str) -> bool:
    """'XDDD IM DYING', 'EWW WTFFF', 'lmaooo' - a reaction, never a core fact."""
    t = text.strip()
    letters = [c for c in t if c.isalpha()]
    shouty = letters and sum(c.isupper() for c in letters) / len(letters) > 0.8 and len(t.split()) <= 5
    return bool(REACTION_ONLY.match(t)) or bool(shouty) or len(fact_terms(t)) < 2


def is_moment(low: str) -> bool:
    """'im eating right now' = a moment. 'i always eat...' / 'i love X' = lasting."""
    return bool(MOMENT.search(low) or PROGRESSIVE.search(low)) and not HABIT.search(low)


def fact_terms(text: str) -> List[str]:
    """The words a fact is about: Winter's content_terms, minus @mentions and chat filler."""
    return [t for t in content_terms(MENTION.sub(" ", text)) if t not in FILLER][:MAX_TERMS]


def extract_messages(rows: List[Dict], private_topics=None, own_names=None) -> Dict:
    """rows: YOUR evidence messages {id, text, ts, date, channel}.
    own_names: your name/handles - a message that says your own name is someone else's text you pasted.
    Returns {"messages": [...], "facts": [...]} - facts still without links."""
    pat = classify.private_pattern(private_topics or [])
    names = [n.lower() for n in (own_names or []) if n and n.strip()]
    own = re.compile(r"\b(?:" + "|".join(map(re.escape, names)) + r")\b", re.I) if names else None
    messages, groups = [], {}
    for r in rows:
        text = str(r.get("text", "")).strip()
        if not text or (pat is not None and re.search(pat, text)):
            continue
        if text.endswith("?") or not is_about_me(text):     # same test as Winter's search
            continue
        if len(text.split()) > MAX_WORDS or (own is not None and own.search(text)):
            continue                                        # a paste / someone else's words
        terms = fact_terms(text)
        if not terms:
            continue
        secs = to_secs(str(r.get("ts", "") or ""), str(r.get("date", "") or ""))
        msg = {"id": int(r["id"]), "text": text, "channel": str(r.get("channel", "") or ""), "said_at": secs}
        messages.append(msg)
        low = norm_text(text)
        pol, past = polarity(text), bool(PAST.search(low))
        slot = find_slot(low)
        key = fact_key(terms, pol, past) + (f"|{slot[0]}={slot[1]}" if slot else "")
        g = groups.setdefault(key, {"terms": terms, "polarity": pol, "past": past, "slot": slot, "msgs": [],
                                    "rels": [], "moment": True, "habit": False, "reaction": True})
        g["msgs"].append(msg)
        g["rels"] += find_rels(low)
        g["moment"] = g["moment"] and is_moment(low)        # one lasting way of saying it is enough
        g["habit"] = g["habit"] or bool(HABIT.search(low))
        g["reaction"] = g["reaction"] and is_reaction(text)

    facts = []
    for g in groups.values():
        msgs = sorted(g["msgs"], key=lambda m: m["said_at"])
        known = [m["said_at"] for m in msgs if m["said_at"] >= 0]
        slot = g["slot"]
        days = len({k // 86400 for k in known})
        facts.append({
            "text": msgs[-1]["text"], "source": "chat", "terms": g["terms"], "polarity": g["polarity"],
            "past": g["past"], "said_at": min(known) if known else -1, "last_said": max(known) if known else -1,
            "slot": slot[0] if slot else "", "value": slot[1] if slot else "", "slot_kind": slot[2] if slot else "",
            "lasting": (not g["moment"]) or days >= 2, "rels": g["rels"], "habit": g["habit"],
            "reaction": g["reaction"],
            "support": len(msgs), "days": days, "stasis": 0.0, "msg_ids": [m["id"] for m in msgs],
        })
    return {"messages": messages, "facts": facts}


def extract_episodes(all_rows: List[Dict], private_topics=None, gap_min: int = 30, context_sec: int = 300,
                     reply_sec: int = 180, own_names=None) -> Dict:
    """Every non-private message, yours and viewers', grouped into sessions.
    Viewer messages are kept only when they're within context_sec of one of yours (the conversation around you).
    REPLIED_TO: your message -> the viewer message right before it (within reply_sec) that you were answering:
    it asked something ("?"), said your name, or shares a word with your message."""
    pat = classify.private_pattern(private_topics or [])
    names = [n.lower() for n in (own_names or []) if n and n.strip()]
    own = re.compile(r"\b(?:" + "|".join(map(re.escape, names)) + r")\b", re.I) if names else None
    by_ch = {}
    for r in all_rows:
        text = str(r.get("text", "")).strip()
        if not text or (pat is not None and re.search(pat, text)):
            continue
        secs = to_secs(str(r.get("ts", "") or ""), str(r.get("date", "") or ""))
        if secs < 0:
            continue
        by_ch.setdefault(str(r.get("channel", "") or ""), []).append({
            "id": int(r["id"]), "text": text, "author": str(r.get("author", "") or "").lower().lstrip("@"),
            "is_owner": bool(r.get("is_owner")), "channel": str(r.get("channel", "") or ""), "said_at": secs})

    messages, sessions, replies, session_of = [], [], [], {}
    for ch, msgs in by_ch.items():
        msgs.sort(key=lambda m: (m["said_at"], m["id"]))
        mine = [m["said_at"] for m in msgs if m["is_owner"]]
        if not mine:
            continue
        # sessions: split where chat goes quiet for gap_min
        cur, n = [], 0
        groups = []
        for m in msgs:
            if cur and m["said_at"] - cur[-1]["said_at"] > gap_min * 60:
                groups.append(cur)
                cur = []
            cur.append(m)
        if cur:
            groups.append(cur)

        for grp in groups:
            if not any(m["is_owner"] for m in grp):
                continue
            n += 1
            day = datetime.fromtimestamp(grp[0]["said_at"], tz=timezone.utc).strftime("%Y-%m-%d")
            sid = f"{ch}:{day}:{n}"
            kept = []
            for m in grp:
                if not m["is_owner"]:
                    i = bisect.bisect_left(mine, m["said_at"] - context_sec)
                    if i >= len(mine) or mine[i] > m["said_at"] + context_sec:
                        continue
                kept.append(m)
                session_of[m["id"]] = sid
            sessions.append({"id": sid, "channel": ch, "started": grp[0]["said_at"], "ended": grp[-1]["said_at"],
                             "yours": sum(m["is_owner"] for m in kept),
                             "viewers": len({m["author"] for m in kept if not m["is_owner"]})})
            messages += kept
            # replies
            for idx, m in enumerate(kept):
                if not m["is_owner"]:
                    continue
                mine_terms = set(fact_terms(m["text"]))
                for j in range(idx - 1, -1, -1):
                    v = kept[j]
                    if m["said_at"] - v["said_at"] > reply_sec:
                        break
                    if v["is_owner"]:
                        continue
                    asked = v["text"].strip().endswith("?") or (own is not None and own.search(v["text"]))
                    if asked or (mine_terms & set(fact_terms(v["text"]))):
                        replies.append((m["id"], v["id"], m["said_at"] - v["said_at"]))
                        break
    people = {}
    for m in messages:
        if not m["is_owner"] and m["author"]:
            people[m["author"]] = people.get(m["author"], 0) + 1
    return {"messages": messages, "sessions": sessions, "replies": replies, "session_of": session_of,
            "people": [{"id": a, "messages": c} for a, c in people.items()]}


def extract_cabinet(path: str, private_topics=None) -> List[Dict]:
    """localjev's drawers -> facts (source=cabinet). Old facts are kept as no-longer-true."""
    path = os.path.expanduser(path or "")
    if not path or not os.path.isdir(path):
        return []
    pat = classify.private_pattern(private_topics or [])
    ok = lambda t: bool(t.strip()) and not (pat is not None and re.search(pat, t))
    out = []
    for p in sorted(glob.glob(os.path.join(path, "*.json"))):
        name = os.path.basename(p)[:-5]
        if name.startswith("_"):                  # _unsure.json / _private stay closed
            continue
        try:
            with open(p, encoding="utf-8") as f:
                d = json.load(f)
        except Exception:
            continue
        topic = "topic:" + name
        items = []
        if ok(d.get("typed_by_you", "")):
            items.append((d["typed_by_you"], 1.0, 1, 1, False, "cabinet_typed"))
        for r in d.get("facts", []):
            if ok(r.get("fact", "")):
                items.append((r["fact"], float(r.get("stasis", 0)), int(r.get("mentions", 1) or 1),
                              int(r.get("days", 1) or 1), bool(r.get("old")), "cabinet"))
        for text, st, mentions, days, old, src in items:
            terms = fact_terms(text)
            low = norm_text(text)
            slot = find_slot(low) or find_slot("i " + low)       # cabinet facts often drop the "i"
            out.append({
                "text": text, "source": src, "terms": terms, "topic": topic, "polarity": polarity(text),
                "past": old, "said_at": -1, "last_said": -1,
                "slot": slot[0] if slot else "", "value": slot[1] if slot else "",
                "slot_kind": slot[2] if slot else "", "lasting": True, "rels": find_rels(low),
                "habit": bool(HABIT.search(low)), "reaction": False,
                "support": mentions, "days": days, "stasis": st, "msg_ids": [],
            })
    return out


def things_for(facts: List[Dict], max_df_share: float = 0.3) -> Dict[str, Dict]:
    """Every word facts are about, with how many facts use it.
    Words in more than max_df_share of all facts (once there are 50+) say nothing and are dropped."""
    df = Counter()
    for f in facts:
        df.update(set(f["terms"]))
    n = len(facts)
    things = {}
    for t, c in df.items():
        if n >= 50 and c / n > max_df_share:
            continue
        things[t] = {"id": t, "kind": "word", "df": c}
    for f in facts:
        if f.get("topic"):
            things[f["topic"]] = {"id": f["topic"], "kind": "topic",
                                  "df": things.get(f["topic"], {}).get("df", 0) + 1}
    return things


def idf(df: int, n: int) -> float:
    return math.log((n + 1) / (df + 1)) + 1.0
