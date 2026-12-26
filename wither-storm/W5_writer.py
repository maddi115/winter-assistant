"""W5 - who thinks. MiniMax does, when you're online: he reads your notes in full, sorts, checks and writes. Qwen gives a second opinion, and does everything
when there's no internet, no credits, or today's limit is reached.

  Near   Qwen, here on your PC
  Far    MiniMax, through the boss (storm.py): that part has the key
  Mind   MiniMax first, and Qwen when he can't. Everything that thinks gets one of these

An AI answers in its own way: 2, "2" or [2]. num() understands all of them, and anything stranger is thrown away. A strange answer never stops the run.
"""
import json
import re


def num(x):
    """The whole number in 2, "2", [2] or 2.0. Anything else: None"""
    if isinstance(x, list) and len(x) == 1:
        x = x[0]
    if isinstance(x, bool):
        return None
    if isinstance(x, float):
        return int(x) if abs(x) < 1e9 and x == int(x) else None
    if isinstance(x, str):
        m = re.fullmatch(r"\s*[\[(#]?\s*(\d{1,7})\s*[\])]?\s*", x)
        return int(m[1]) if m else None
    return x if isinstance(x, int) else None


def nums(x):
    """All the numbers in an answer: [1, "2", [3]], 4 or "1, 2" -> a list, every number once"""
    if isinstance(x, str) and num(x) is None:
        x = re.findall(r"\d{1,7}", x) if re.fullmatch(r"[\s\d,;\[\]]+", x) else []
    if not isinstance(x, list):
        x = [x]
    out = []
    for y in x:
        got = [num(y)] if num(y) is not None else [num(z) for z in y] if isinstance(y, list) else []
        out += [n for n in got if n is not None]
    return list(dict.fromkeys(out))


def spans(x, most):
    """The numbers in [[3, 40], [50, 50], "60-70", 80]: first and last of a part, both included"""
    out = set()
    for y in x if isinstance(x, list) else []:
        if isinstance(y, str) and re.fullmatch(r"\s*\d+\s*[-–]\s*\d+\s*", y):
            y = re.findall(r"\d+", y)
        if isinstance(y, dict):
            y = list(y.values())
        two = nums(y)
        if two:
            out |= set(range(max(1, min(two)), min(most, max(two)) + 1)) if len(two) <= 2 else {n for n in two if 1 <= n <= most}
    return out


def dicts(x):
    return [y for y in x if isinstance(y, dict)] if isinstance(x, list) else []


def numbers_in(said, key, most):
    """Only numbers that were really on the list."""
    return [n for n in nums(said.get(key)) if 1 <= n <= most] if isinstance(said, dict) and said.get(key) is not None else []


def answers_in(said, key, count, allowed):
    """One number for each question, in order. A missing or strange one is 0."""
    got = said.get(key) if isinstance(said, dict) else None
    got = [num(x) for x in got] if isinstance(got, list) else []
    return [got[i] if i < len(got) and got[i] in allowed else 0 for i in range(count)]


def text(x, most=300):
    """One clean line of text, or "" if it isn't text."""
    return " ".join(x.replace("```", "").split())[:most] if isinstance(x, str) else ""


def shape(**kinds):
    """A small schema: text="str", from_="ints" ..."""
    one = {"str": {"type": "string"}, "int": {"type": "integer"}, "ints": {"type": "array", "items": {"type": "integer"}}, "strs": {"type": "array", "items": {"type": "string"}}}
    props = {k.rstrip("_"): one[v] if isinstance(v, str) else {"type": "array", "items": v} for k, v in kinds.items()}
    return {"type": "object", "properties": props, "required": list(props)}


class Near:
    who = "Qwen"

    def __init__(self, llm):
        self.llm, self.asked = llm, 0

    def json(self, messages, schema, most=80, purpose=""):
        """What he said as a dict, or {} if that went wrong. No Qwen at all does stop the run."""
        self.asked += 1
        try:
            d = json.loads(self.llm.chat_json(messages, schema, max_tokens=most, temperature=0.0))
            return d if isinstance(d, dict) else {}
        except (ValueError, TypeError):
            return {}

    def numbers(self, messages, schema, key, most):
        return numbers_in(self.json(messages, schema), key, most)


class Enough(BaseException):
    """Today's money is used up. She stops here, and goes on the next day. It isn't an Exception, so nothing swallows it on the way."""


class Far:
    """ask(what) -> what the boss gives back: {"said": {...}} or {"why": why he can't}"""
    who = "MiniMax"

    def __init__(self, ask, stop=False):
        """stop = stop everything when today's limit is reached, instead of letting Qwen do the rest"""
        self.ask, self.why, self.stop = ask, "", stop

    def json(self, messages, schema, most=80, purpose="think"):
        """A dict, or None if he can't now."""
        got = self.ask({"want": "online", "purpose": purpose or "think", "system": messages[0]["content"], "user": messages[-1]["content"], "most": max(most, 200), "keys": schema["required"]}) or {}
        self.why = got.get("why", "")
        if got.get("limit") and self.stop:
            raise Enough(self.why)
        return got["said"] if isinstance(got.get("said"), dict) else None


class Mind(Near):
    """MiniMax, and Qwen when he can't. who = the one who answered last."""
    def __init__(self, near, far=None):
        self.near, self.far, self.who = near, far, "Qwen"

    @property
    def online(self):
        return self.far is not None and not self.far.why

    def json(self, messages, schema, most=80, purpose=""):
        if self.far is not None:
            said = self.far.json(messages, schema, most, purpose)
            if said is not None:
                self.who = "MiniMax"
                return said
        self.who = "Qwen"
        return self.near.json(messages, schema, most)

    def only_far(self, system, user, schema, most, purpose):
        """For work that's too big for Qwen: whole notes, or all the lines at once. None = MiniMax can't, so do it another way."""
        return self.far.json([{"role": "system", "content": system}, {"role": "user", "content": user}], schema, most, purpose) if self.far is not None else None

    def write(self, purpose, system, lines, schema, head="", most=700):
        """(what was written as a dict, who wrote it)"""
        user = f"{head}\n\n" + "\n".join(f"[{n}] {t}" for n, t in lines)
        return self.json([{"role": "system", "content": system}, {"role": "user", "content": user.strip()}], schema, most, purpose), self.who
