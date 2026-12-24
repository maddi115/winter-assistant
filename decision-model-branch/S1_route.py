"""S1 - what kind of message is this? Rules first. Qwen only helps when a request could need a tool.
How you typed it comes first. Then the question that S0 found in it: "so do you like tea" is a question about you too.

  care     someone may want to hurt themselves -> where to get help, never a line from a chat
  fact     memory.txt has it           -> shown right away
  winter   about Winter herself        -> her own real facts
  tool     something to count or look up, or you typed its address: k4 -> the toolbox
  maddi    about Maddi                 -> the loop: S2 S3 S4
  chat     just talking                -> a real line of yours that fits. about = which kind of small talk (C1), or "" if it's no known kind
"""
import json
import re
from dataclasses import dataclass

import S0_question
import toolbox.box as box
from picker import P1_choose
from stack import E5_about
from talk import C1_kinds
from test_stack.brain import thalamus
from test_stack.joined import who
from transport import classify

REQUEST = re.compile(r"^(?:show|list|count|find|check|look up|open|calculate|give me|tell me|how|what|whats|which|when|where|can you|could you)\b")
WRITING = re.compile(r"\b(write|poem|story|joke|song|recipe|explain|teach|recommend|suggest|should i|how (?:do|can|to|would)|why)\b")
MENU = {"type": "object", "properties": {"tool": {"type": "integer"}, "words": {"type": "array", "items": {"type": "integer"}}},
        "required": ["tool", "words"]}


@dataclass
class Route:
    kind: str                      # care | fact | winter | tool | maddi | private | chat
    tool: object = None
    about: str = ""
    by: str = "rules"              # rules | you | the name of who picked
    asked: str = ""                # the question she goes on with, if it isn't exactly what you typed


def route(text, config, router, kit=None, llm=None, before="", asked=""):
    """before = what kind the last message was, so "what are they mostly about?" can mean the chats she just mentioned.
    asked = the question in it (S0). If that leads nowhere, it's small talk, and then only what you typed counts."""
    names = {config.persona_name.lower(), "winter", *(h.lower() for h in config.owner_handles)}
    asked = asked or S0_question.read(text, names=names)
    if hurting(text):
        return Route("care")
    tool, about = box.by_address(text)
    if tool:
        return Route("tool", tool, about, "you")
    if router.route(text)[0]:
        return Route("fact")
    if who.about_winter(text):
        return Route("winter")
    if classify.is_private(text, config.private_topics) or classify.is_private(asked, config.private_topics):
        return Route("private")
    if classify.norm(text).strip(" ?") in ("notes", "facts", "ideas"):          # what the menu types for you
        tool, about = box.by_rules(text, kit, before)
        return Route("tool", tool, about, "you")
    if E5_about.asks_about_someone(text, names):
        return Route("maddi")                                # "what did viewer5 say?": there's only your side of it, and she says so
    small = kit.talk.kind(text) if kit is not None and kit.talk is not None else C1_kinds.kind(text)
    if small:                                                # "how are you" is small talk, not a question about your messages
        return Route("chat", about=small)
    for q in dict.fromkeys((text, asked)):
        tool, about = box.by_rules(q, kit, before)
        if tool:
            return Route("tool", tool, about, asked=q)
    if asked != text:                                        # "ok so what can you do"
        if router.route(asked)[0]:
            return Route("fact", asked=asked)
        if who.about_winter(asked):
            return Route("winter", asked=asked)
    if E5_about.asks_about_someone(asked, names) or thalamus.wants_memory(asked, config.persona_name, config.owner_handles):
        return Route("maddi", asked=asked)
    q = classify.norm(asked)
    if llm is not None and REQUEST.search(q) and not WRITING.search(q) and len(q.split()) >= 3:
        tool, about = ask(asked, llm)
        if tool:
            return Route("tool", tool, about, P1_choose.who(llm), asked)
    q = classify.norm(text)
    return Route("chat", about="sad" if C1_kinds.SAD.search(q) else "question" if classify.is_question(text) else "")


def hurting(text):
    return bool(C1_kinds.HURT.search(classify.norm(text)))


def ask(text, llm):
    """Qwen picks a tool by number, and what to look for by the numbers of the words in your message. He writes nothing."""
    menu = "\n".join(f"{n}. {t.SAYS}" for n, t in enumerate(box.TOOLS, 1))
    said = re.findall(r"[\w'-]+", text)[:40]
    try:
        d = json.loads(llm.chat_json([
            {"role": "system", "content":
                f"Pick the tool that gives exactly what the message asks for.\n0. no tool: small talk, opinions, or anything not on this list\n{menu}\n"
                "words: the numbers of the words in the message to look for, or [].\n"
                'Most messages need no tool. Reply ONLY as JSON: {"tool": 0, "words": []}'},
            {"role": "user", "content": " ".join(f"[{n}] {w}" for n, w in enumerate(said, 1))}], MENU, max_tokens=40, temperature=0.0))
        n = int(d["tool"])
        about = " ".join(said[i - 1] for i in dict.fromkeys(d["words"]) if isinstance(i, int) and 1 <= i <= len(said))
    except Exception:
        return None, ""
    if not 1 <= n <= len(box.TOOLS):
        return None, ""
    tool = box.TOOLS[n - 1]
    return (None, "") if tool.NEEDS and not about else (tool, about if tool.NEEDS else "")
