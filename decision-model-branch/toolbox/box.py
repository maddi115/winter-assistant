"""The toolbox: which tools there are, and which one a message is asking for.

A tool has:  ADDRESS, SAYS (one line, for you and for Qwen's menu), NEEDS (does it need something to look for?)
             TRY, only if it needs something: an example, like "k3 coffee"
             match(q, text, before) -> None, or what to look for ("" if nothing)
             run(kit, about) -> Out

You can also type its address: k4, or k3 coffee.
"""
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import words
from retrieval.gradient import stem
from transport import classify
from transport.verdict import _tokens


@dataclass(frozen=True)
class Out:
    lines: tuple                       # exactly what goes on screen
    picks: tuple = ()                  # ((address, words), ...) for quotes, so the wheel can check them
    source: str = ""                   # where it came from


@dataclass
class Kit:
    """What the tools may read."""
    config: object
    root: Path
    storage: object = None             # past chats with Winter
    messages: list = field(default_factory=list)      # Maddi's messages, oldest first
    diary: object = None               # () -> her diary notes, newest last
    now: object = datetime.now
    notes: list = field(default_factory=list)         # Maddi's notes, cut into pieces (Piece)
    facts: object = None               # what's true right now (facts.py)
    talk: object = None                # your short lines (talk/C1_kinds.py), so a typo like "hellop" is noticed

    log: object = None                 # the step log, with the pick history

    @property
    def private(self):
        return self.config.private_topics


@dataclass(frozen=True)
class Piece:
    """A piece of one of your notes."""
    addr: str
    text: str
    heading: str
    path: str


from toolbox import K1_chats, K2_folder, K3_count, K4_topics, K5_day, K6_pc, K7_math, K8_clock, K9_diary, K10_notes, K11_facts, K12_ideas, K13_picks, K14_learned  # noqa: E402

TOOLS = [K1_chats, K2_folder, K3_count, K4_topics, K5_day, K6_pc, K7_math, K8_clock, K9_diary, K10_notes, K11_facts, K12_ideas, K13_picks, K14_learned]


def from_message(about, text):
    """Did these words really come from the message?"""
    have = {stem(w) for w in _tokens(text)}
    return bool(_tokens(about)) and all(stem(w) in have for w in _tokens(about))


def unshift(text):
    """K! -> K1, K# coffee -> K3 coffee: Shift was still down when you typed the number."""
    m = re.match(r"([A-Z])([!@#$%^&*(])(?=\s|$)", text)
    return f"{m[1]}{'!@#$%^&*('.index(m[2]) + 1}{text[2:]}" if m else text


def by_address(text):
    """(tool, what to look for) if you typed its address, else (None, '')"""
    m = re.fullmatch(r"(?:use |run |open |do |tool )?(k\d+)(?:[\s:,.-]+(.*))?", text.strip().rstrip("?!. "), re.I | re.S)
    tool = next((t for t in TOOLS if m and t.ADDRESS == m[1].upper()), None)
    return (tool, (m[2] or "").strip()) if tool else (None, "")


def by_rules(text, kit=None, before=""):
    """(tool, what to look for), or (None, '')"""
    q = classify.norm(text).rstrip("? ").strip()
    if kit is not None and kit.facts and kit.facts.asked(text):       # you told her this one, so nothing has to be searched
        return K11_facts, text
    for t in TOOLS:
        about = t.match(q, text, before)
        if about is not None and (about or not t.NEEDS):
            return t, about
    return None, ""


def use(tool, kit, about):
    """Runs one tool. A tool that breaks says so, it never makes something up."""
    try:
        return tool.run(kit, about)
    except Exception as e:
        return Out((f"That tool broke ({type(e).__name__}: {str(e)[:80]}).",), source="")


def listing():
    return "\n".join(f"   {t.ADDRESS:3}  {t.SAYS}" for t in TOOLS)
