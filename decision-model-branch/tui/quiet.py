"""A quiet start: everything Winter says while she loads becomes one moving line. Problems are still shown, and if she can't start you see all of it."""
import sys

from tui import look
from tui.live import Live

STEPS = ["storage", "chats", "memory", "Qwen", "search", "graph", "reranker", "engine"]
HEARD = [("Loading conversations", "chats"), ("Initializing RAG", "memory"), ("Initializing AI", "Qwen"), ("Evidence ready", "search"), ("Cabinet ready", "graph"),
         ("Brain ready", "reranker"), ("Reranker ready", "engine")]


class Ears:
    """Takes the place of the screen, and only listens."""
    encoding, errors = "utf-8", "replace"

    def __init__(self, start):
        self.start = start

    def write(self, text):
        self.start.heard.append(text)
        for words, step in HEARD:
            if words in text:
                self.start.step(step)
        return len(text)

    def flush(self): pass
    def isatty(self): return False
    def fileno(self): return self.start.real[0].fileno()


class QuietStart:
    def __init__(self):
        self.real, self.heard, self.line, self.now = (sys.stdout, sys.stderr), [], None, STEPS[0]

    def on(self):
        """Listen from here. Used again after the chat list, because that one needs the real screen."""
        self.line = Live(STEPS, out=self.real[0], title="Waking up").start()
        sys.stdout = sys.stderr = Ears(self)
        self.step(self.now)

    def step(self, name):
        self.now = name
        if self.line:
            self.line.stage(name, name)

    def off(self):
        if self.line:
            self.line.finish()
            self.line = None
        sys.stdout, sys.stderr = self.real

    def problems(self):
        return [x.strip() for x in "".join(self.heard).split("\n") if x.strip().startswith(("⚠", "❌"))]

    def __enter__(self):
        self.on()
        return self

    def __exit__(self, kind, error, _):
        crashed = kind is not None and not (kind is SystemExit and error.code in (0, None)) and kind is not KeyboardInterrupt
        was_loading = self.line is not None
        self.off()
        if crashed and was_loading:
            print(look.answer("She couldn't start. This is what happened:", "✗") + "\n\n" + "".join(self.heard).strip()[-3000:] + "\n")
