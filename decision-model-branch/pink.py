#!/usr/bin/env python
"""The pink bar. It shows every step, stays on screen, and while two answers fight you see both of them fill up.

  python decision-model-branch/pink.py      -> a short demo

   ✓ route  ✓ find  ✓ rank  ● FIGHT  ○ pick  ○ heal  ○ wheel   round 2  1s
     A ████████████░░░░░░░░  i drink black coffee every day
     B ██████░░░░░░░░░░░░░░  im drinking coffee right now

✓ done   – not needed   ✗ it went wrong here
It never makes her slower: the filling is drawn on the side, while the real work goes on.
"""
import shutil
import sys
import time
import unicodedata
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import paths                                             # noqa: F401  makes test_stack findable
from test_stack.progress import GREY, INK, RESET, Bar, _bg, _fg, pink_at

CELLS = 20                                                   # how wide the A and B bars are
TICK = 0.08

# the steps of each kind of message. A step that isn't needed gets a –
STEPS = {"maddi": ["route", "find", "rank", "fight", "pick", "heal", "wheel"],
         "tool": ["route", "tool", "wheel"],
         "fact": ["route", "fact", "wheel"],
         "chat": ["route", "find", "pick", "heal", "wheel"]}
JOB = ["choose", "do", "check", "diary"]                     # one job on her own time

# Winter's own parts have bars of their own. Their steps, in the words of this one
CHECKER = {"search": "find", "stasis": "find", "pick": "pick", "check": "wheel", "heal": "heal"}
BRAIN = {"spark": "find", "spread": "find", "agree": "find", "filter": "rank", "read": "rank", "vote": "pick", "compare": "fight"}


def wide(ch):
    return 0 if unicodedata.combining(ch) or ch in "\u200d\ufe0f" else 2 if unicodedata.east_asian_width(ch) in "WF" else 1


def fit(text, room):
    """Cut to what fits on one line. An emoji takes two places."""
    text = "".join(ch for ch in " ".join(str(text).split()) if ch.isprintable())
    if sum(map(wide, text)) <= room:
        return text
    out, used = "", 3
    for ch in text:
        used += wide(ch)
        if used > room:
            break
        out += ch
    return out + "..." if room > 3 else ""


def bar(level, cells=CELLS, tick=None):
    """One evidence bar, 0 to 1, in the same dithered pink. tick = still filling, so its front glows."""
    full, out = round(max(0.0, min(1.0, level)) * cells), []
    for x in range(cells):
        if x < full:
            glow = 0.35 if tick is not None and x >= full - 2 and tick % 2 else 0.0
            at = min(1.0, 0.15 + 0.7 * x / max(1, cells - 1) + glow)
            out.append(_fg(pink_at(at, x, 0)) + _bg(pink_at(at, x, 1)) + "▀")
        else:
            out.append(_bg(GREY) + _fg(INK) + "·")
    return "".join(out) + RESET


class Pink(Bar):
    def __init__(self, stages, title="", out=None, live=None, note_room=20, before="", after=""):
        """before / after = what to write around it, so it gets its own line in the chat."""
        super().__init__(stages, title, out, live, note_room)
        self.before, self.after = before, after
        self.rivals, self.level, self.tall = [], {}, 1

    # ---------- what the caller uses ----------
    def start(self):
        if self.live and self.thread is None and self.before:
            self.out.write(self.before)
        return super().start()

    def plan(self, stages):
        """Now it's clear what kind of message this is, so show its steps."""
        with self.lock:
            self.stages = list(stages)
            self.state = {s: self.state.get(s, "todo") for s in self.stages}

    def stage(self, name, note=""):
        if name in self.state and not self.stop.is_set():
            super().stage(name, note)

    def versus(self, rivals):
        """[(name, 0 to 1, words)] - the bars that fill up under the steps. [] takes them away."""
        with self.lock:
            self.level = {name: self.level.get(name, 0.0) for name, *_ in rivals}
            self.rivals = list(rivals)

    def finish(self, note="", ok=True, keep=True):
        if self.stop.is_set():
            return
        with self.lock:
            self.rivals = []
        super().finish(note, ok, keep)
        if self.live and self.after:
            self.out.write(self.after)
            self.out.flush()

    # ---------- drawing ----------
    def _spin(self):
        while not self.stop.wait(TICK):
            self.tick += 1
            with self.lock:
                for name, goal, _ in self.rivals:
                    left = goal - self.level[name]
                    self.level[name] = goal if abs(left) < 0.02 else self.level[name] + left * 0.3
            self._draw()

    def lines(self, width):
        out = [self.render(width)]
        if self.note and self.note not in out[0]:            # no room for it next to the steps: then it goes under them
            out.append(f"     \033[2m{fit(self.note, width - 6)}{RESET}")
        for name, goal, words in self.rivals:
            moving = self.tick if abs(goal - self.level[name]) >= 0.02 else None
            out.append(f"     {name} {bar(self.level[name], tick=moving)}  \033[2m{fit(words, width - CELLS - len(name) - 9)}{RESET}")
        return out

    def _draw(self):
        if not self.live:
            return
        with self.lock:
            new = self.lines(shutil.get_terminal_size((100, 20)).columns)
            up = f"\033[{self.tall - 1}A" if self.tall > 1 else ""
            gone = self.tall - len(new)                      # lines of the last drawing that aren't there anymore
            text = up + "\r" + "\n".join("\033[2K" + x for x in new)
            if gone > 0:
                text += "\n\033[2K" * gone + f"\033[{gone}A"
            self.tall = len(new)
            self.out.write(text)
            self.out.flush()


class Into:
    """Lets the bars of Winter's own parts speak through the one pink bar, so there's never a second one."""
    live = False

    def __init__(self, bar, words):
        self.bar, self.words = bar, words

    def stage(self, name, note=""):
        self.bar.stage(self.words.get(name, name), note)

    def finish(self, *a, **k):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass


def quiet():
    """A bar that shows nothing, for files, pipes and tests."""
    return Pink(STEPS["maddi"], live=False)


def demo():
    lines = [("A", "i drink black coffee every day"), ("B", "im drinking coffee right now")]
    with Pink(["route"], live=True) as p:
        p.stage("route", "what kind of message is this?")
        time.sleep(0.6)
        p.plan(STEPS["maddi"])
        for n, levels in enumerate(((0.5, 0.4), (0.8, 0.4)), 1):
            for s in ("find", "rank"):
                p.stage(s, f"round {n}")
                time.sleep(0.7)
            p.stage("fight", f"round {n}")
            p.versus([(name, level, words) for (name, words), level in zip(lines, levels)])
            time.sleep(1.4)
        p.stage("pick", "Qwen picks a number")
        time.sleep(1.0)
        p.stage("heal", "finishing a cut-off line")
        time.sleep(0.8)
        p.stage("wheel", "is it true?")
        time.sleep(0.6)
        p.finish("done")


if __name__ == "__main__":
    demo()
