"""Step 1: your messages (+ localjev's cabinet) -> Facts and Things. Rules only, no LLM.

A message becomes a Fact when it's something you said about yourself:
  - first person ("i", "my", "we") or a "fav ..." / "ew ..." line   (same test as Winter's search)
  - not a question (doesn't end with "?")
  - not a private topic (config private_topics)
  - has at least one real word (content_terms, same words Winter's gradient search uses)

The same thing said again ("my main camera is the a7iii" / "the a7iii is my main camera")
becomes ONE fact with support 2, not two facts.

Things = the words a fact is about (stemmed: games -> game), plus cabinet drawers as topics.
"""
import glob
import json
import math
import os
import re
from collections import Counter
from datetime import datetime, timezone
from typing import Dict, List

from retrieval.gradient import content_terms, tokenize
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
    "today", "tonight", "tomorrow", "tommorow", "yesterday", "night", "morning", "right", "well", "even", "always",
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


def fact_terms(text: str) -> List[str]:
    """The words a fact is about: Winter's content_terms, minus @mentions and chat filler."""
    return [t for t in content_terms(MENTION.sub(" ", text)) if t not in FILLER][:MAX_TERMS]


def extract_messages(rows: List[Dict], private_topics=None, own_names=None) -> Dict:
    """rows: your evidence messages {id, text, ts, date, channel}.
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
        low = text.lower().replace("'", "")
        pol, past = polarity(text), bool(PAST.search(low))
        key = fact_key(terms, pol, past)
        g = groups.setdefault(key, {"terms": terms, "polarity": pol, "past": past, "msgs": []})
        g["msgs"].append(msg)

    facts = []
    for g in groups.values():
        msgs = sorted(g["msgs"], key=lambda m: m["said_at"])
        known = [m["said_at"] for m in msgs if m["said_at"] >= 0]
        first = min(known) if known else -1
        last = max(known) if known else -1
        days = len({k // 86400 for k in known})
        facts.append({
            "text": msgs[-1]["text"], "source": "chat", "terms": g["terms"], "polarity": g["polarity"],
            "past": g["past"], "said_at": first, "last_said": last, "valid_from": first,
            "valid_to": first if g["past"] else -1,       # "i used to..." stopped being true
            "support": len(msgs), "days": days, "stasis": 0.0, "msg_ids": [m["id"] for m in msgs],
        })
    return {"messages": messages, "facts": facts}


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
            out.append({
                "text": text, "source": src, "terms": terms, "topic": topic, "polarity": polarity(text),
                "past": old, "said_at": -1, "last_said": -1, "valid_from": -1,
                "valid_to": 0 if old else -1, "support": mentions, "days": days, "stasis": st, "msg_ids": [],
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
