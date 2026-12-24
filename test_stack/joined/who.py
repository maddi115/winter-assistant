"""Step 1: who is the question about, Maddi or Winter? Rules only, no AI.

Winter normally reads every "you" as Maddi. "do you remember past conversations?" is about Winter herself, so
her own real facts answer it, not an old chat message.
"""
import re

from transport.classify import norm

YOU = r"(?:you|u|ya)"
CHATS = r"(?:conversations?|chats|(?:past|last|old|previous|earlier|our) (?:chats?|talks?|messages?|sessions?)|what (?:i|we) (?:just )?(?:said|told|talked|asked)|me)"
ELSEWHERE = re.compile(r"\b(twitch|streams?|streamers?|viewers?|discord|kick|youtube)\b")      # that's Maddi's life

TAIL = re.compile(r"(?: (?:or what|or nah|or not|or no|bro|bruh|dude|lol|tho|though|then|huh|right|at all|yet))+$")      # "...or what"

RULES = [
    ("memory", re.compile(rf"\b(?:do|can|could|will|did) {YOU} (?:still |even |actually )?"
                          rf"(?:remember|recall|save|store|keep|forget|see|read|have access to)\b.{{0,20}}\b{CHATS}$")),
    ("memory", re.compile(rf"\bdo {YOU} have (?:a |any )?memory$|\bhow does your memory work$")),
    ("who", re.compile(rf"^(?:so )?(?:who|what) (?:are|r) {YOU}$|\b(?:are|r) {YOU} (?:an? |the |really an? )?"
                       rf"(?:ai|bot|robot|human|real|real person|llm|chatgpt|claude|qwen|winter|agentwinter|language model|program)$")),
    ("model", re.compile(rf"\bwh(?:at|ich) (?:ai |language )?(?:model|llm) (?:are|r|do|is) {YOU}\b|\bwhat (?:do|are) {YOU} (?:run|running|run on|running on|built on|made of)$")),
    ("can", re.compile(rf"^(?:so )?what can {YOU} do(?: for me)?$|^how do {YOU} work$")),
]


def about_winter(question: str):
    """'memory' | 'who' | 'model' | 'can', or None if it isn't about Winter."""
    q = TAIL.sub("", norm(question).rstrip("? ").strip())
    if ELSEWHERE.search(q):
        return None
    return next((kind for kind, rule in RULES if rule.search(q)), None)


def reply(kind, persona, model="", messages=0, chats=None):
    """Only true things, with the real numbers. chats = how many past chats, or None if that isn't known."""
    past = f"our {chats} past chat{'s' if chats != 1 else ''}" if chats else "our past chats"
    if kind == "memory":
        return (f"I'm Winter, and yeah, I can look things up in {past}, plus {messages:,} of {persona}'s own messages. "
                "I search them when you ask, so I can miss things.")
    if kind == "who":
        return f"I'm Winter, {persona}'s AI. I'm not {persona}, but I can show you {persona}'s real words."
    if kind == "model":
        return f"I'm Winter. I run on {model or 'a local model'}, right on this PC."
    return (f"I'm Winter. I can chat, answer questions about {persona} using {persona}'s real words, "
            "and open any memory with: read 0x01:1A2F")


def count_chats(storage):
    try:
        return len(storage.list_all_conversations())
    except Exception:
        return None
