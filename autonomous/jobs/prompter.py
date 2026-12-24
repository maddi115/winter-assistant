"""Prompter: she builds a prompt you can paste into Claude or ChatGPT, from an idea you really had.

The text around it is a fixed form (autonomous/forms/). The idea is your own lines, word for word, with their dates.
Nothing is written by an AI: Qwen only picks numbers, which idea and which lines belong to it. She never sends a prompt anywhere, only you do.

In the chat:  copy    puts it on your clipboard
              better  another form for the same idea
              no      not this one again
She remembers which forms you copy, and those come first the next time.
"""
import json
from collections import Counter, defaultdict
from pathlib import Path

import ideas as finder
import trail
import words
from A4_check import HARD
from transport.classify import private_pattern

NAME, EVERY = "prompter", 8
FORMS = Path(__file__).resolve().parent.parent / "forms"
IDEAS, MORE, KEEP, VERSIONS = 6, 6, 3, 3         # ideas she chooses from, lines that could belong to it, lines in the prompt, forms for one idea
COMMON = 25                                      # a word in more messages than this says nothing about one idea
ONE = {"type": "object", "properties": {"pick": {"type": "integer"}}, "required": ["pick"]}
SOME = {"type": "object", "properties": {"pick": {"type": "array", "items": {"type": "integer"}}}, "required": ["pick"]}


def forms(folder=FORMS):
    """[(name, title, words it's for, text)]. You can change these files, or add your own."""
    out = []
    for f in sorted(folder.glob("*.txt")):
        head, _, body = f.read_text(encoding="utf-8").partition("\n\n")
        info = dict((k.strip().lower(), v.strip()) for k, _, v in (x.partition(":") for x in head.splitlines()))
        if info.get("title") and "{lines}" in body:          # a form without a place for your lines would be empty
            out.append((f.stem, info["title"], set(info.get("words", "any").lower().split()), body.strip()))
    return out


def look(world):
    """[(the idea, [(line that could belong to it, how many rare words they share)])]. Ideas with more behind them first."""
    used, hidden = set(world.state.get("used", {}).get(NAME, [])), private_pattern(list(world.config.private_topics))
    fine = lambda m: m.addr and not HARD.search(m.text) and not (hidden and hidden.search(m.text))
    if not forms():
        return []
    people, there = words.names(world.messages), defaultdict(list)
    for m in world.messages:
        if fine(m) and 4 <= len(words.clean(m.text).split()) <= 40 and not m.text.strip().endswith("?"):
            for w in set(words.topics(m.text)) - people:
                there[w].append(m)
    out = []
    for m in finder.find(world.messages):
        if m.addr in used or not fine(m):
            continue
        shared, said = Counter(), {m.text.lower()}
        for w in set(words.topics(m.text)):
            if 2 <= len(there[w]) <= COMMON:
                shared.update(x for x in there[w] if x.addr != m.addr)
        more = []
        for x, n in sorted(shared.items(), key=lambda p: (-p[1], p[0].when), reverse=False):
            if x.text.lower() not in said:
                said.add(x.text.lower())
                more.append((x, n))
        out.append((m, more[:MORE]))
    return sorted(out, key=lambda p: -min(2, sum(n > 1 for _, n in p[1])))       # stable: the newest one first if there's the same behind it


def ask(world, system, lines, shape):
    """What Qwen picks, or None if he isn't there or says something strange."""
    if world.llm is None:
        return None
    try:
        return json.loads(world.llm.chat_json([{"role": "system", "content": system}, {"role": "user", "content": "\n".join(f'[{n}] "{x[:160]}"' for n, x in enumerate(lines, 1))}],
                                              shape, max_tokens=24, temperature=0.0))["pick"]
    except Exception:
        return None


def choose(world, found):
    """Which idea? Qwen picks one that someone could really build or do. If he can't, it's the first one."""
    if len(found) < 2:
        return found[0]
    n = ask(world, f"{world.config.persona_name} wrote these chat lines. Which ONE is the best real idea that someone could build, make or sell? A joke isn't one. "
                   'Reply ONLY as JSON: {"pick": 1}', [m.text for m, _ in found], ONE)
    return found[n - 1] if isinstance(n, int) and 1 <= n <= len(found) else found[0]


def belongs(world, idea, more):
    """The lines that are really about the same idea. Without Qwen only the ones that share two rare words."""
    got = ask(world, f'{world.config.persona_name} had this idea: "{idea.text[:200]}"\nWhich of these other lines say more about the same idea? '
                     'If none does, pick is []. Reply ONLY as JSON: {"pick": [1, 2]}', [x.text for x, _ in more], SOME) if more else []
    if not isinstance(got, list):
        return [x for x, n in more if n > 1][:KEEP]
    return [more[n - 1][0] for n in dict.fromkeys(got) if isinstance(n, int) and 1 <= n <= len(more)][:KEEP]


def learned(world):
    """{form: how often you copied it, minus how often you said no}"""
    out = Counter()
    for said in trail.read(world.trails)["answered"].values():
        what, _, name = str(said).partition(":")
        if name:
            out[name] += {"copy": 1, "no": -1}.get(what, 0)
    return out


def fitting(world, text, folder=FORMS):
    """The forms for this idea: first the ones made for it, and what you copy most."""
    has, wins = {w for t in words.clean(text).lower().split() for w in (t.strip(".,!?\"'"), t.strip(".,!?\"'s"))}, learned(world)
    every = forms(folder)
    order = sorted(range(len(every)), key=lambda n: (-(2 * bool(every[n][2] & has) + max(-2, min(3, wins[every[n][0]]))), n))
    return [every[n] for n in order if every[n][2] & has or "any" in every[n][2]][:VERSIONS]


def fill(body, lines):
    """Your lines go in word for word, only without the @name of who you were talking to."""
    return body.replace("{lines}", "\n".join(f'- "{words.clean(m.text)}"   ({m.day})' for m in lines))


def do(world, found):
    from jobs import Note, quote
    idea, more = choose(world, found[:IDEAS])
    lines = [idea] + belongs(world, idea, more)
    made = [{"form": name, "title": title, "text": fill(body, lines)} for name, title, _, body in fitting(world, idea.text)]
    return Note("I made a prompt from an idea of yours", [f"{m.day}  {quote(m)}" for m in lines],
                [(m.addr, m.text) for m in lines], used=[idea.addr], prompts=made)
