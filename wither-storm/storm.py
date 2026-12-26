"""The boss's desk. This part has the MiniMax key, but never opens your files. worker.py opens your files, but never gets the key.

run(job) starts the worker, passes on what it says, and answers when it wants MiniMax or you. Passwords and keys are
taken out of what goes to MiniMax (W11). It counts the money ($0.50 a day, together with the pickers) and writes everything down in storm_data/what_minimax_saw.log.
"""
import json
import os
import re
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
for p in (str(HERE.parent / "decision-model-branch"), str(HERE), str(HERE / "preliminary-filters")):
    if p not in sys.path:
        sys.path.append(p)
import paths  # noqa: E402,F401
from picker import P1_choose, P2_minimax  # noqa: E402

import T6_private  # noqa: E402
import F1_private  # noqa: E402
import W11_filter  # noqa: E402
from marks import NO_MATCH  # noqa: E402
from W10_safety import Place  # noqa: E402

ONLINE_WAIT = 120
READ_PART = 0.8                                               # reading may use this much of a day, so there's always something left to think about what was read


class Stopped(Exception):
    """You stopped it."""


class Boss:
    """log = Winter's step log (it counts the money). say(text) shows what she's doing. you(kind, text, says) asks you."""
    def __init__(self, config, log=None, model="", say=lambda x: None, you=None, place=None, send=None, key=None, pause=3, book=None):
        self.config, self.log, self.model = config, log, model or config.model_name
        self.say, self.you, self.place, self.send, self.pause = say, you, place or Place(), send or P2_minimax.post, pause
        self.key = P1_choose.key_of("minimax") if key is None else key
        self.off, self.stayed, self.home, self.cost, self.answers = "", 0, 0, 0.0, 0
        self.book = Path(book) if book else HERE.parent / "test_stack" / "brain_data" / "addresses.db"         # Winter's address book: where your chat file is

    # ---------------------------------------------------------------- MiniMax
    def online(self, ask):
        """One question for MiniMax: {"said"}, or {"why"} = he can't, so Qwen does it. Only passwords and keys are taken out."""
        why = self._closed()
        if why:
            return {"why": why}
        if self.spent() >= P1_choose.LIMIT * (READ_PART if ask["purpose"].startswith("read your") else 1):
            return {"why": f"today's limit of ${P1_choose.LIMIT:.2f} is reached", "limit": True}
        body, n = W11_filter.scrub(ask["user"])
        self.stayed += n
        if settings(self.place)["private"]:                   # the last look: a private word that still got here is taken out
            body, n = no_private(body)
            self.home += n
        self._saw(ask["purpose"], body)
        message = {"model": "MiniMax-M3", "messages": [{"role": "system", "content": ask["system"]}, {"role": "user", "content": body}], "thinking": {"type": "disabled"}, "max_completion_tokens": int(ask["most"])}
        for turn in range(3):
            t0 = time.time()
            try:
                d = self.send(P2_minimax.URL, self.key, message, ONLINE_WAIT)
                code = (d.get("base_resp") or {}).get("status_code", 0)
                if code:
                    raise P1_choose.Trouble(*P2_minimax.SAYS.get(code, (f"it answered with error {code}", False)))
                said, used = read(d, ask.get("keys", ()))
                break
            except P1_choose.Trouble as e:
                if e.off or turn == 2:                        # no key or no credits: asking again won't help. Too busy: 3 tries
                    self.off = str(e)
                    return {"why": self.off}
                time.sleep(self.pause * (turn + 1))
        cost = (used[0] * P2_minimax.PRICE[0] + used[1] * P2_minimax.PRICE[1]) / 1e6
        self.cost, self.answers = self.cost + cost, self.answers + 1
        if self.log is not None:
            self.log.picked("MiniMax M3", "storm", f"wither storm: {ask['purpose']}", [], [], used, cost, time.time() - t0, "")
        return {"said": said}                                 # None = his answer made no sense, only this once

    def _closed(self):
        if not self.key:
            return "there's no MiniMax key (put it in with /picker)"
        return self.off

    def spent(self):
        """What MiniMax cost today, together with the pickers."""
        return self.log.spent_today() if self.log is not None else self.cost

    def _saw(self, purpose, body):
        """Written before it's sent, so nothing can go out without being in here."""
        self.place.make()
        with open(self.place.mine(self.place.saw), "a", encoding="utf-8") as f:
            f.write(f"=== {time.strftime('%Y-%m-%d %H:%M:%S')}  {purpose}\n{body}\n\n")

    # ---------------------------------------------------------------- the worker
    def run(self, do, online=None, mode="alone", **more):
        """One job. online = None: the way you chose the last time she learned. Gives what came out of it as a dict. "trouble" in there = what went wrong, in plain words."""
        if is_off(self.place):
            return {"trouble": "She's off. Turn her on in /witherstorm > Settings."}
        chosen = settings(self.place)
        online = chosen["online"] if online is None else online
        topics = list(self.config.private_topics) if chosen["private"] else []
        if topics and more.get("asked") and (T6_private.check(more["asked"], topics).result == NO_MATCH or F1_private.words(more["asked"])):
            online = False                                    # a question about something private stays here, as long as that switch is on
        job = {"do": do, "online": bool(online and self.key), "mode": mode, "model": self.model, "num_ctx": self.config.num_ctx, "timeout": self.config.llm_timeout,
               "topics": topics, "base": str(self.place.base), "book": str(self.book), "owners": list(getattr(self.config, "owner_handles", ())), "private": list(self.config.private_topics), "old": chosen["old"], **more}
        env = {k: v for k, v in os.environ.items() if not re.search(r"KEY|TOKEN|SECRET|PASS", k, re.I)}        # it doesn't need any of those
        p = subprocess.Popen([sys.executable, str(HERE / "worker.py")], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", env=env,
                             start_new_session=True)      # Ctrl+C is heard here, and then we stop it
        errors = []
        import threading
        ear = threading.Thread(target=lambda: errors.extend(p.stderr.readlines()[-30:]), daemon=True)
        ear.start()
        try:
            self._tell(p, job)
            for line in p.stdout:
                got = json.loads(line)
                if "say" in got:
                    self.say(got["say"])
                elif "done" in got:
                    return got["done"]
                elif got.get("want") == "online":
                    self._tell(p, self.online(got))
                elif got.get("want") == "you":
                    self._tell(p, self._ask_you(got))
            ear.join(2)
            return {"trouble": "The reader stopped halfway. What was finished is saved. " + (errors[-1].strip()[:160] if errors else "")}
        except (KeyboardInterrupt, Stopped):
            return {"trouble": "Stopped. What was finished is saved, and next time she goes on from there."}
        except (BrokenPipeError, ValueError) as e:
            return {"trouble": f"The reader broke ({type(e).__name__}). What was finished is saved."}
        finally:
            for f in (p.stdin, p.stdout):
                try:
                    f.close()
                except OSError:
                    pass
            if p.poll() is None:
                p.terminate()                                 # only the program we started ourselves
                try:
                    p.wait(5)
                except subprocess.TimeoutExpired:
                    p.kill()

    @staticmethod
    def _tell(p, what):
        p.stdin.write(json.dumps(what, ensure_ascii=False) + "\n")
        p.stdin.flush()

    def _ask_you(self, got):
        if self.you is None:
            return {"answer": "stop"}
        answer = self.you(got["kind"], got["text"], got["says"])
        answer, why = answer if isinstance(answer, tuple) else (answer, "")
        return {"answer": answer, "why": why}


def no_private(body):
    """(the text without lines that have a clearly private word in them, how many that were)"""
    out, n = [], 0
    for line in body.split("\n"):
        bad = F1_private.words(line)
        number = re.match(r"\s*\[\d+\] ", line)
        out.append((number[0] if number and bad else "") + "[left out: private]" if bad else line)
        n += bad
    return "\n".join(out), n


def read(d, keys=()):
    """(the JSON in an answer or None, (tokens in, tokens out)). Words around it are thrown away. keys = what has to be in it: a piece of a cut-off answer doesn't count."""
    try:
        said = d["choices"][0]["message"]["content"] or ""
    except (KeyError, IndexError, TypeError):
        raise P1_choose.Trouble("its answer made no sense") from None
    u = d.get("usage") or {}
    used = (int(u.get("prompt_tokens") or u.get("total_tokens") or 0), int(u.get("completion_tokens") or 0))
    said = re.sub(r"(?s)<think>.*?</think>", "", said)
    for m in re.finditer(r"\{", said):
        try:
            got, _ = json.JSONDecoder().raw_decode(said[m.start():])
        except ValueError:
            continue
        if isinstance(got, dict) and (not keys or set(keys) & set(got)):
            return got, used
    return None, used


# ---------------------------------------------------------------- without the worker: only her own database
def last(place=None):
    """What you chose the last time: {"paths", "home", "without", "chats"}, or {}"""
    try:
        d = json.loads(((place or Place()).data / "last.json").read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def settings(place=None):
    """online = MiniMax may think along, private = your private topics are left out, help = alone, close or everything, old = after how many months something may not be true anymore"""
    out = {"online": True, "private": True, "help": "alone", "old": 3}
    try:
        d = json.loads(((place or Place()).data / "settings.json").read_text(encoding="utf-8"))
        out.update({k: v for k, v in d.items() if k in out and isinstance(v, type(out[k]))})
    except (OSError, ValueError, AttributeError):
        pass
    return out


def change(place=None, **what):
    place = (place or Place()).make()
    place.write(place.data / "settings.json", json.dumps(settings(place) | what, indent=1) + "\n")


MOVED = ("V1_voice.py", "V2_private.py")                      # these two live in preliminary-filters/ since v18


def tidy(place=None, here=HERE):
    """Unzipping a new version leaves the two files that moved. They're put in storm_data/old_files, not deleted. Gives how many."""
    place, n = (place or Place()), 0
    for f in (here / name for name in MOVED):
        if f.exists() and (here / "preliminary-filters" / "F1_private.py").exists():
            to = place.make().mine(place.data / "old_files" / f.name)
            to.parent.mkdir(exist_ok=True)
            f.replace(to)
            n += 1
    return n


def is_off(place=None):
    return (place or Place()).off.exists()


def switch(on, place=None):
    place = (place or Place()).make()
    if on:
        place.mine(place.off).unlink(missing_ok=True)
    else:
        place.write(place.off, "She's off. /witherstorm > Settings turns her on again.\n")


def bank(place=None):
    """Her bank, or None if she never learned anything."""
    place = place or Place()
    if not place.db.exists():
        return None
    from L4_bank import Bank, make_room
    try:
        return None if make_room(place) else Bank(place.db)
    except sqlite3.Error:
        return None


def knows_about(asked, place=None):
    """Does she have a topic that shares a word with this? Fast, no AI."""
    b = None if is_off(place) else bank(place)
    if b is None:
        return False
    from L7_tools import shortlist
    return bool(shortlist(b, asked, 1))


def answer(d):
    """What the screen shows for a question: a list of lines."""
    if d.get("trouble"):
        return [d["trouble"]]
    if not d["title"]:
        return ["I haven't learned this yet." + (f" The closest thing I know: {d['closest_topic']}." if d.get("closest_topic") else ""), "To teach me: /witherstorm, and choose a file or folder about it."]
    tried, worked = d["tried"]
    kind = f"tried {tried} times, {worked} worked" if tried else "a tool, not tried yet" if d["tool"] else f"on trial: {d['trusted']} of 3 checks are proven, so be careful with it"
    out = [f"TOOL  {d['title']}   ({kind})"] + [f"   {a:8} {q}" for q, a, _ in d["checks"]]
    a = d["action"]
    if a is None:
        out += ["", f"Nothing good today: {d['why_not']}."]
        return out + ([f"The closest line: \"{d['closest'][0]}\"   {d['closest'][1]}"] if d.get("closest") else [])
    out += ["", "DO THIS", f"   {a['act']}", "", "WHY"] + [f"   \"{t}\"   {w}" + (f"   ({y})" if y else "") for t, w, y in a["lines"]]
    out += ["", f"DONE WHEN    {a['done_when']}", f"SURE         {a['sure']} of 10"] + ([f"DON'T KNOW   {a['dont_know']}"] if a["dont_know"] else [])
    return out + [f"Written by {a['by']} from your own lines. Did it work? /witherstorm > Rate an action"]
