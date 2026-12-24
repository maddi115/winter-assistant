"""The one line that moves while she works, then disappears. The full pink bar with every step is kept for /details.

   ▓ Truth against truth  ▀▀▀▀▀▀▀▀▀·······  round 2 · 3s
     A ▀▀▀▀▀▀▀▀▀▀▀▀········  i drink black coffee every day
     B ▀▀▀▀▀▀··············  im drinking coffee right now
"""
import time

import pink
from core import colors
from test_stack.progress import RESET, _fg, pink_at
from tui import look

SAYS = {"route": "Reading your message", "find": "Searching your messages", "rank": "Reading the best ones", "fight": "Truth against truth", "pick": "Picking a line",
        "heal": "Healing", "wheel": "Checking the real file", "tool": "Looking it up", "fact": "Looking it up",
        "choose": "Choosing something to do", "do": "Working on it", "check": "Checking every quote", "diary": "Writing it down",
        "make": "Making questions from your messages", "read": "Searching and reading", "learn": "Learning the points", "parts": "Testing every part of your stack",
        "main": "main.py answers", "start": "start.py answers", "switches": "Trying one change at a time", "4B or 9B": "The other Qwen answers", "score": "Counting", "homework": "Homework"}
BEAT, CELLS = "░▒▓█▓▒", 16


class Live(pink.Pink):
    def __init__(self, stages, out=None, live=None, title=""):
        super().__init__(stages, title, out, live)
        self.kept = ""                                       # the whole bar, how it ended

    def lines(self, width):
        width = min(width - 1, look.WIDEST)
        names = self.stages
        at = names.index(self.now) + 0.5 if self.now in names else 0
        beat = _fg(pink_at(0.35 + 0.1 * (self.tick // 2 % 6), 0, 0)) + BEAT[self.tick // 2 % len(BEAT)] + RESET
        head = f"{beat} {self.title or SAYS.get(self.now, self.now or 'Working')}"
        end = f"{time.time() - self.t0:.0f}s"
        note = pink.fit(self.note, width - look.size(head) - CELLS - 10 - len(end)) if self.note else ""
        out = [f"{head}  {pink.bar(at / max(1, len(names)), CELLS, self.tick)}  " + look.soft(" · ".join(x for x in (note, end) if x))]
        if look.size(out[0]) > width:
            out = [head]
        for name, goal, words in self.rivals:
            moving = self.tick if abs(goal - self.level[name]) >= 0.02 else None
            out.append(f"  {name} {pink.bar(self.level[name], tick=moving)}  " + look.soft(pink.fit(words, width - pink.CELLS - len(name) - 6)))
        return out

    def finish(self, note="", ok=True, keep=False):
        if self.stop.is_set():
            return
        with self.lock:
            if self.now:
                self.state[self.now] = "done" if ok else "bad"
            for s in self.stages:
                if self.state[s] == "todo":
                    self.state[s] = "skip"
            self.now, self.note, self.rivals = None, note, []
        self.stop.set()
        if self.thread:
            self.thread.join()
            self.thread = None
        self.kept = self.render(100) if colors.ENABLED else ""
        if self.live:                                        # take all of its lines away again
            up = f"\033[{self.tall - 1}A" if self.tall > 1 else ""
            self.out.write(up + "\r" + "\n".join(["\033[2K"] * self.tall) + up + "\r\033[?25h")
            self.out.flush()
