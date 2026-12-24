#!/usr/bin/env python
"""Pink dithered progress bar that says which stage it's on.

  python test_stack/progress.py      -> a short demo

Finished stages fill in pink, the current one shimmers, the rest stay grey.
Only draws in a real terminal; files and pipes stay clean.
"""
import shutil
import sys
import threading
import time

BAYER = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]
PINKS = [(105, 0, 70), (175, 0, 110), (235, 10, 150), (255, 60, 180), (255, 130, 210), (255, 190, 232)]
GREY, INK = (48, 40, 46), (150, 135, 145)
RESET = "\033[0m"
PAD = 3            # dithered cells on each side of a stage name


def pink_at(t, x, y):
    """Ordered (Bayer) dither between the two nearest pinks. t = 0..1 across the bar."""
    t = max(0.0, min(1.0, t)) * (len(PINKS) - 1)
    base = min(int(t), len(PINKS) - 2)
    return PINKS[base + (t - base > (BAYER[y % 4][x % 4] + 0.5) / 16)]


def _fg(c):
    return f"\033[38;2;{c[0]};{c[1]};{c[2]}m"


def _bg(c):
    return f"\033[48;2;{c[0]};{c[1]};{c[2]}m"


class Bar:
    def __init__(self, stages, title="", out=None, live=None, note_room=6):
        self.stages, self.title = list(stages), title
        self.note_room = note_room                         # keep this much space free for the note
        self.out = out or sys.stdout
        self.live = self.out.isatty() if live is None else live
        self.state = {s: "todo" for s in self.stages}      # todo | now | done | skip | bad
        self.now, self.note, self.t0 = None, "", time.time()
        self.lock, self.stop, self.thread, self.tick = threading.Lock(), threading.Event(), None, 0

    # ---------- what the caller uses ----------
    def start(self):
        if self.live and self.thread is None:
            self.out.write("\033[?25l")                   # hide the cursor while it moves
            self.thread = threading.Thread(target=self._spin, daemon=True)
            self.thread.start()
        return self

    def stage(self, name, note=""):
        """Move to this stage. Stages jumped over are marked as skipped."""
        with self.lock:
            if name != self.now:
                if self.now and self.state[self.now] == "now":
                    self.state[self.now] = "done"
                for s in self.stages[:self.stages.index(name)]:
                    if self.state[s] == "todo":
                        self.state[s] = "skip"
                self.now, self.state[name] = name, "now"
            self.note = note
        self._draw()

    def finish(self, note="", ok=True, keep=True):
        """Stop. keep=False wipes the bar off the screen."""
        with self.lock:
            if self.now:
                self.state[self.now] = "done" if ok else "bad"
            for s in self.stages:
                if self.state[s] == "todo":
                    self.state[s] = "skip"
            self.now, self.note = None, note
        self.stop.set()
        if self.thread:
            self.thread.join()
            self.thread = None
        if self.live:
            if keep:
                self._draw()
                self.out.write("\n")
            else:
                self.out.write("\r\033[2K")
            self.out.write("\033[?25h")
            self.out.flush()

    def __enter__(self):
        return self.start()

    def __exit__(self, kind, *_):
        if not self.stop.is_set():
            self.finish(ok=kind is None)

    # ---------- drawing ----------
    def _spin(self):
        while not self.stop.wait(0.12):
            self.tick += 1
            self._draw()

    def _draw(self):
        if self.live:
            with self.lock:
                self.out.write("\r\033[2K" + self.render(shutil.get_terminal_size((100, 20)).columns))
                self.out.flush()

    def render(self, width=100):
        icons = {"todo": "○", "now": "●", "done": "✓", "skip": "–", "bad": "✗"}
        words = lambda s: f"{icons[self.state[s]]} {s.upper() if self.state[s] == 'now' else s}"
        shown, pad = self.stages, PAD
        size = lambda: sum(len(words(s)) + 2 * pad + 2 for s in shown)
        while pad > 0 and size() + len(self.title) + self.note_room > width:
            pad -= 1
        if size() + len(self.title) + 6 > width:           # very narrow window: just the current stage
            shown = [self.now or self.stages[-1]]
        total, x, out = max(1, size() - 1), 0, []
        for s in shown:
            st = self.state[s]
            text = "\0" * pad + f" {words(s)} " + "\0" * pad
            ink = (25, 0, 18) if (x + len(text) / 2) / total > 0.62 else (255, 240, 250)     # one color per word
            for ch in text:
                t = x / total
                if st == "now" and ch == "\0":             # shimmer: a light band slides past the word
                    t = min(1.0, t + (0.45 if (x - self.tick) % 5 < 2 else 0.0))
                if st in ("done", "now"):
                    top, low = pink_at(t, x, 0), pink_at(t, x, 1)
                    if ch == "\0":
                        out.append(_fg(top) + _bg(low) + "▀")
                    else:
                        out.append(_bg(low) + _fg(ink) + "\033[1m" + ch)
                else:
                    out.append(_bg(GREY) + _fg((255, 90, 90) if st == "bad" else INK) + ("·" if ch == "\0" else ch))
                x += 1
            out.append(RESET)
        head = f"{self.title} " if self.title else ""
        secs = f"{time.time() - self.t0:.0f}s"
        room = width - x - len(head) - 3
        tail = f"{self.note} {secs}".strip()
        tail = tail if len(tail) <= room else secs if len(secs) <= room else ""
        return head + "".join(out) + (f"  \033[2m{tail}{RESET}" if tail else "")


def demo():
    with Bar(["write", "run", "rules", "check", "heal"], live=True) as b:
        for s, n in [("write", "writing the code"), ("run", "running it"), ("rules", "one test per rule"),
                     ("check", "rule 3 of 4"), ("heal", "fixing what broke")]:
            b.stage(s, n)
            time.sleep(1.6)
        b.finish("done")


if __name__ == "__main__":
    demo()
