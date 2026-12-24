"""P1 - who picks? Qwen on this PC, an online picker, or both of them. Whoever it is, only numbers come back.

Both = they get the same pile with the same evidence, and neither sees what the other one picked (P5_both.py).

What never goes online: your notes, private topics, passwords and keys. Then Qwen picks. He also takes over when there's no internet,
no credits, or today's limit is reached. @names are swapped for @a, @b before anything is sent.
"""
import json
import re
import threading
import time
from contextlib import contextmanager
from pathlib import Path

import T6_private
from marks import NO_MATCH
from picker import P2_minimax, P3_span, P6_other

ENGINE = Path(__file__).resolve().parent.parent
KEYS, CHOICE = ENGINE / ".env", ENGINE / "picker.json"           # both stay on this PC (.gitignore)
SERVICES = {"minimax": P2_minimax, "span": P3_span, "other": P6_other.Other(CHOICE)}
QWEN = "Qwen"
LIMIT = 0.50                                                     # dollars a day, for all the online pickers together
LATER = 60                                                       # seconds before she tries again after no internet
NAME = re.compile(r"@(\w+)")
LOOKS_LIKE_A_KEY = re.compile(r"\bsk-[\w-]{12,}|\beyJ[\w-]{20,}\.")


class Trouble(Exception):
    """The online picker can't pick now. off = trying again won't help."""
    def __init__(self, why, off=False):
        super().__init__(why)
        self.off = off


class Unclear(Trouble):
    """It answered, but not with numbers. Only this one goes to Qwen."""


# ---------- the key and your choice ----------
def keys(file=None):
    out = {}
    try:
        for line in (file or KEYS).read_text(encoding="utf-8").splitlines():
            name, is_, value = line.partition("=")
            if is_ and not line.startswith("#"):
                out[name.strip()] = value.strip()
    except OSError:
        pass
    return out


def key_of(name, file=None):
    return keys(file).get(SERVICES[name].KEY, "")


def saved(file=None):
    """Everything in picker.json, or {}"""
    try:
        d = json.loads((file or CHOICE).read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def chosen(file=None):
    """minimax, span, other, or "" for Qwen"""
    name = saved(file).get("use", "")
    return name if name in SERVICES else ""


def with_qwen(file=None):
    """Does Qwen pick too, next to the online one? Yes, unless you chose the online one alone."""
    return saved(file).get("with_qwen", True) is not False


def choose(name, file=None, both=True, **more):
    """Remembers who picks. What else is in the file stays (the address of your own service, which Qwen)."""
    file, d = file or CHOICE, saved(file)
    d.update({"use": name, "with_qwen": bool(both), **more})
    new = file.with_name(file.name + ".new")
    new.write_text(json.dumps(d, indent=1) + "\n", encoding="utf-8")
    new.replace(file)


# ---------- only numbers ----------
def numbers(schema, said):
    """Only what the schema asks for, and only whole numbers. Anything else a picker says is thrown away here."""
    out = {}
    for name, kind in schema["properties"].items():
        x = said.get(name) if isinstance(said, dict) else None
        whole = lambda v: isinstance(v, int) and not isinstance(v, bool)
        if kind["type"] == "array":
            if not isinstance(x, list):
                raise Unclear("it didn't answer with numbers")
            out[name] = [v for v in x if whole(v)]
        elif kind["type"] == "boolean" and isinstance(x, bool) or kind["type"] == "integer" and whole(x):
            out[name] = x
        else:
            raise Unclear("it didn't answer with numbers")
    return out


def job_of(schema):
    """tool = which tool, check = is this line any good (H4), line = which line answers it"""
    return next((job for job, name in (("tool", "tool"), ("check", "check")) if name in schema["properties"]), "line")


def hide_names(messages):
    seen = {}

    def other(m):
        n = seen.setdefault(m[1].lower(), len(seen))
        return "@" + (chr(97 + n) if n < 26 else f"p{n}")
    return [m | {"content": NAME.sub(other, m["content"])} for m in messages]


class One:
    """One of the two, by himself. He never sees what the other one picked."""
    def __init__(self, picker, online):
        self.picker, self.online = picker, online

    @property
    def name(self):
        return self.picker.service.NAME if self.online else QWEN

    def chat_json(self, messages, schema, max_tokens=60, temperature=0.0):
        p, job = self.picker, job_of(schema)
        if not self.online:
            return p.qwen(messages, schema, job, max_tokens, temperature, lambda: p.why_not)
        p.why_not = p.why_home(messages, job)
        if p.why_not:
            raise Trouble(p.why_not)
        t0 = time.time()
        try:
            return p.go_online(messages, schema, job)
        except Trouble as e:                                     # it's in the history too, so you can see that it was asked and why nothing came
            p._done(self.name, messages, job, {}, (0, 0), t0, str(e))
            raise


class Picker:
    """Looks like Qwen to the rest of Winter. local = Qwen or None, log = the pick history, both = Qwen picks too,
    strict = the truth test: no quiet swap to Qwen."""
    def __init__(self, local, name, topics=(), log=None, strict=False, key=None, service=None, both=False):
        self.local, self.name, self.topics, self.log, self.strict, self.both = local, name, topics, log, strict, both
        self.service = service or SERVICES.get(name)
        self.key = key if key is not None else key_of(name) if name else ""
        self.off, self.wait, self.offer, self.notes, self.why_not = "", 0.0, [], False, ""
        self.used = []                                           # every pick for this answer. The engine empties it for every message
        self.lock = threading.Lock()

    @property
    def model_name(self):
        return self.service.NAME if self.service else getattr(self.local, "model_name", QWEN)

    def __getattr__(self, name):
        if name == "local":
            raise AttributeError(name)
        return getattr(self.local, name)

    def use(self, name, both=False):
        self.name, self.service, self.key, self.off, self.wait, self.both = name, SERVICES.get(name), key_of(name) if name else "", "", 0.0, both

    @property
    def last(self):
        """The last pick: who, how many tokens, what it cost, and why it was Qwen. Two pickers = both of them together."""
        if not self.used:
            return {}
        return self.used[-1] | {"tokens": sum(u["tokens"] for u in self.used), "cost": sum(u["cost"] for u in self.used)}

    def pair(self):
        """(the online one, Qwen), or None if they don't pick together now"""
        return (One(self, True), One(self, False)) if self.both and self.service and self.local is not None and not self.notes else None

    # ---------- may this go online? ----------
    def why_home(self, messages, job):
        """Why Qwen has to do this one, or "" if it may go online."""
        if not self.service:
            return "you chose Qwen"
        if self.notes:
            return "your notes stay on this PC"
        said = [re.sub(r"\[\d+\] ", "", m["content"]) for m in messages if m["role"] == "user"]
        if any(T6_private.check(x, self.topics).result == NO_MATCH or LOOKS_LIKE_A_KEY.search(x) for x in said):
            return "private things stay on this PC"
        if job not in self.service.JOBS:
            return f"{self.service.NAME} doesn't do this kind of pick"
        if self.strict and (self.off or not self.key):
            raise Trouble(self.off or "there's no key", True)
        if not self.key:
            return "there's no key"
        if self.off:
            return self.off
        if time.time() < self.wait and not self.strict:
            return "no internet a moment ago"
        if self.log is not None and not self.strict and self.log.spent_today() >= LIMIT:
            return f"today's limit of ${LIMIT:.2f} is reached"
        return ""

    # ---------- asking ----------
    def go_online(self, messages, schema, job):
        t0 = time.time()
        try:
            said, used = self.service.ask(self.key, hide_names(messages), schema, job)
            return self._done(self.service.NAME, messages, job, numbers(schema, said), used, t0, "")
        except Trouble as e:
            if e.off:
                self.off = str(e)
            elif not isinstance(e, Unclear):
                self.wait = time.time() + LATER
            raise

    def qwen(self, messages, schema, job, max_tokens, temperature, why):
        """why() = why it's Qwen and not the online one, or "" if nothing is wrong"""
        t0 = time.time()
        if self.local is None:
            raise Trouble(why())
        said = self.local.chat_json(messages, schema, max_tokens=max_tokens, temperature=temperature)
        try:
            got = json.loads(said)
        except (ValueError, TypeError):
            got = {}
        self._done(QWEN, messages, job, got if isinstance(got, dict) else {}, (0, 0), t0, why())
        return said

    def chat_json(self, messages, schema, max_tokens=60, temperature=0.0):
        """One picker: the online one, or Qwen when that one can't."""
        job = job_of(schema)
        why = self.why_home(messages, job)
        if not why:
            try:
                return self.go_online(messages, schema, job)
            except Trouble as e:
                why = str(e)
                if self.strict:
                    raise
        return self.qwen(messages, schema, job, max_tokens, temperature, lambda: why)

    def _done(self, who, messages, job, got, used, t0, why):
        cost = (used[0] * self.service.PRICE[0] + used[1] * self.service.PRICE[1]) / 1e6 if who != QWEN else 0.0
        with self.lock:                                          # two pickers can be ready at the same time
            self.used.append({"who": who, "tokens": sum(used), "cost": cost, "why": why, "job": job})
            if self.log is not None:
                asked = next((m["content"].split("\n\n")[0] for m in reversed(messages) if m["role"] == "user"), "")
                asked = " ".join(re.sub(r"\[\d+\] ", "", re.sub(r"(?s).*\b(?:Question|Message): ", "", asked)).split())
                if T6_private.check(asked, self.topics).result == NO_MATCH:
                    asked = "(private)"
                picked = [got["tool"]] if job == "tool" and got.get("tool") else [] if job == "tool" else [n for n in got.get("check" if job == "check" else "pick", []) if isinstance(n, int)]
                self.log.picked(who, job, asked, self.offer, picked, used, cost, time.time() - t0, why)
        return json.dumps(got)


# ---------- for the engine ----------
def picker(llm):
    """The Picker behind the "only numbers" guard, or None."""
    p = getattr(llm, "llm", llm)
    return p if isinstance(p, Picker) else None


@contextmanager
def offering(llm, addresses, notes=False):
    """What's on the list now. notes = one of them is from a note, so all of it stays on this PC."""
    p = picker(llm)
    if p is None:
        yield
        return
    p.offer, p.notes, p.why_not = list(addresses), notes, ""
    try:
        yield
    finally:
        p.offer, p.notes = [], False


def who(llm):
    """The name of who picks (or who just did)."""
    p = picker(llm)
    if p is None:
        return QWEN
    if p.used:
        return " and ".join(dict.fromkeys(u["who"] for u in p.used))
    return " and ".join(x.name for x in p.pair()) if p.pair() else p.service.NAME if p.service else QWEN
