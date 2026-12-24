"""The box you type in, and the chat list. Made with prompt_toolkit. Without it, everything still works with a plain line."""
import re

from tui import look

try:
    from prompt_toolkit.application import Application
    from prompt_toolkit.buffer import Buffer
    from prompt_toolkit.filters import Condition
    from prompt_toolkit.formatted_text import ANSI
    from prompt_toolkit.history import InMemoryHistory
    from prompt_toolkit.key_binding import KeyBindings
    from prompt_toolkit.layout import ConditionalContainer, HSplit, Layout, Window
    from prompt_toolkit.layout.controls import BufferControl, FormattedTextControl
    from prompt_toolkit.layout.processors import BeforeInput, PasswordProcessor
    THERE = True
except ImportError:
    THERE = False

CLOSE, DETAILS = "/close", "/details"
SHOWN = 8
SECOND = {"picker": [("minimax", "MiniMax M3 and Qwen, the bar decides"), ("span", "Span-02 and Qwen, the bar decides"), ("other", "your own service and Qwen"),
                     ("qwen", "Qwen alone, everything stays on this PC")]}


def matching(commands, text):
    """[(command, what it does)] for what's typed after the /"""
    second = re.fullmatch(r"/(\w+) +([\w-]*)", text)         # "/picker m" -> /picker minimax
    if second:
        return [(f"{second[1]} {name}", what) for name, what in SECOND.get(second[1].lower(), ()) if name.startswith(second[2].lower())]
    if not re.fullmatch(r"/[\w ]*", text) or (" " in text):
        return []
    want = text[1:].lower()
    return [c for c in commands if c[0].startswith(want)] + [c for c in commands if want and not c[0].startswith(want) and want in c[0]]


class Box:
    """
    ──────────────────────────────
    ❯ what you type
    ──────────────────────────────
      / commands
    """
    def __init__(self, commands, inp=None, out=None):
        self.commands, self.inp, self.out = commands, inp, out
        self.history = InMemoryHistory() if THERE else None

    def ask(self, hint=""):
        """What you typed. "/close" = Ctrl+C twice or Ctrl+D."""
        if not THERE or not self._screen():
            try:
                return input("\n> ")
            except (EOFError, KeyboardInterrupt):
                return CLOSE
        text, at, warned = Buffer(history=self.history, multiline=False), [0], [False]
        found = lambda: matching(self.commands, text.text)
        kb = KeyBindings()
        menu = Condition(lambda: bool(found()))

        def changed(_):
            at[0], warned[0] = 0, False
        text.on_text_changed += changed

        def done(event, value):
            if value.strip():
                self.history.append_string(value)
            event.app.exit(result=value)

        @kb.add("enter")
        def _(event):
            options = found()
            done(event, "/" + options[at[0]][0] if options and text.text.strip() != "/" + options[at[0]][0] else text.text)

        @kb.add("tab", filter=menu)
        def _(event):
            text.text = "/" + found()[at[0]][0] + " "
            text.cursor_position = len(text.text)

        @kb.add("up", filter=menu)
        def _(event):
            at[0] = (at[0] - 1) % len(found())

        @kb.add("down", filter=menu)
        def _(event):
            at[0] = (at[0] + 1) % len(found())

        @kb.add("up", filter=~menu)
        def _(event):
            text.auto_up()

        @kb.add("down", filter=~menu)
        def _(event):
            text.auto_down()

        @kb.add("escape", eager=True)
        def _(event):
            text.reset()

        @kb.add("c-o")
        def _(event):
            event.app.exit(result=DETAILS)

        @kb.add("c-c")
        def _(event):
            if text.text:
                text.reset()
            elif warned[0]:
                event.app.exit(result=CLOSE)
            else:
                warned[0] = True

        @kb.add("c-d", filter=Condition(lambda: not text.text))
        def _(event):
            event.app.exit(result=CLOSE)

        def below():
            options = found()
            if not options:
                words = "press Ctrl+C again to close" if warned[0] else hint or "/ for commands"
                return ANSI("  " + look.soft(look.pink.fit(words, look.width() - 3)))
            first = max(0, min(at[0] - SHOWN + 1, len(options) - SHOWN)) if at[0] >= SHOWN else 0
            rows = []
            for n, (name, what) in list(enumerate(options))[first:first + SHOWN]:
                line = f"/{name:12} "
                what = look.pink.fit(what, look.width() - len(line) - 3)
                rows.append("  " + (look.hot(line) + what if n == at[0] else look.soft(line + what)))
            return ANSI("\n".join(rows))
        line = lambda: ANSI(look.rule())
        front = lambda: ANSI(look.hot("❯") + " ")
        body = HSplit([
            Window(FormattedTextControl(line), height=1),
            Window(BufferControl(buffer=text, input_processors=[BeforeInput(front)]), wrap_lines=True, dont_extend_height=True),
            Window(FormattedTextControl(line), height=1),
            Window(FormattedTextControl(below), dont_extend_height=True)])
        return self._app(body, kb).run()

    def _screen(self):
        import sys
        return self.inp is not None or (sys.stdin.isatty() and sys.stdout.isatty())

    def _app(self, body, kb):
        app = Application(layout=Layout(body), key_bindings=kb, erase_when_done=True, input=self.inp, output=self.out, mouse_support=False)
        app.ttimeoutlen = 0.05                               # Esc works right away
        return app


def menu(title, about, rows, at=0, foot="", more=(), inp=None, out=None):
    """rows = [(what, a few words about it, state)]. (its place, the key you pressed), or (None, "") if you closed it. more = keys that count too, like k"""
    kb, at = KeyBindings(), [at]

    def move(by):
        at[0] = (at[0] + by) % len(rows)
    kb.add("up")(lambda event: move(-1))
    kb.add("down")(lambda event: move(1))
    kb.add("tab")(lambda event: move(1))
    kb.add("enter")(lambda event: event.app.exit(result=(at[0], "enter")))
    for key in more:
        for k in (key, key.upper()):
            kb.add(k)(lambda event, key=key: event.app.exit(result=(at[0], key)))
    for key in ("escape", "c-c", "c-d"):
        kb.add(key, eager=True)(lambda event: event.app.exit(result=(None, "")))

    def draw():
        room = look.width() - 2
        out_, first = ["", " " + look.hot(title) + look.soft("  " + look.pink.fit(about, room - look.size(title) - 4)), ""], max(0, min(at[0] - SHOWN + 1, len(rows) - SHOWN))
        wide = min(max(look.size(r[0]) for r in rows), room - 16)
        for n, (what, says, state) in list(enumerate(rows))[first:first + SHOWN]:
            what = look.pink.fit(what, wide)
            left = " " * (wide - look.size(what) + 2)
            says = look.pink.fit(says, room - wide - look.size(state) - 7) if room - wide - look.size(state) > 16 else ""
            gap = " " * max(2, room - wide - look.size(says) - look.size(state) - 5)
            out_.append((" " + look.hot("❯") + " " + what if n == at[0] else look.soft("   " + what)) + look.soft(left + says + gap) + (look.hot(state) if state.startswith("●") else look.soft(state)))
        left = len(rows) - first - SHOWN
        return ANSI("\n".join(out_ + [look.soft(f"   {left} more below") if left > 0 else "", look.soft("   " + look.pink.fit(foot, room - 3))]))
    return Box([], inp, out)._app(HSplit([Window(FormattedTextControl(draw, show_cursor=False), dont_extend_height=True)]), kb).run()


def line(label, hint="", hide=False, inp=None, out=None):
    """One line that you type. hide = you only see dots, for a key. None = you closed it."""
    text, kb = Buffer(multiline=False), KeyBindings()        # its own box: what you type here never goes in the history of the chat
    kb.add("enter")(lambda event: event.app.exit(result=text.text))
    for key in ("escape", "c-c", "c-d"):
        kb.add(key, eager=True)(lambda event: event.app.exit(result=None))
    front = lambda: ANSI(look.hot("❯") + " ")
    under = lambda: ANSI("  " + look.soft(look.pink.fit(hint, look.width() - 3)))
    body = HSplit([Window(FormattedTextControl(lambda: ANSI(" " + look.hot(label))), height=1),
                   Window(BufferControl(buffer=text, input_processors=([PasswordProcessor("•")] if hide else []) + [BeforeInput(front)]), wrap_lines=True, dont_extend_height=True),
                   Window(FormattedTextControl(under), dont_extend_height=True)])
    return Box([], inp, out)._app(body, kb).run()


def pick_chat(chats, inp=None, out=None):
    """"new", the id of a chat, or None to close. Type to search in the titles."""
    kb, typed, at = KeyBindings(), [""], [0]
    rows = lambda: ([{"conversation_id": "new"}] if not typed[0] else []) + [c for c in chats if typed[0].lower() in str(c.get("title", "")).lower()]

    def move(by):
        at[0] = max(0, min(len(rows()) - 1, at[0] + by))
    for key, by in (("up", -1), ("down", 1), ("pageup", -SHOWN), ("pagedown", SHOWN)):
        kb.add(key)(lambda event, by=by: move(by))

    @kb.add("enter")
    def _(event):
        if rows():
            event.app.exit(result=rows()[at[0]]["conversation_id"])

    @kb.add("c-c")
    @kb.add("c-d")
    def _(event):
        event.app.exit(result=None)

    @kb.add("escape", eager=True)
    def _(event):
        if typed[0]:
            typed[0], at[0] = "", 0
        else:
            event.app.exit(result=None)

    @kb.add("backspace")
    def _(event):
        typed[0], at[0] = typed[0][:-1], 0

    @kb.add("<any>")
    def _(event):
        if event.data.isprintable():
            typed[0], at[0] = typed[0] + event.data, 0

    def draw():
        all_, room = rows(), min(72, look.width())
        first = max(0, min(at[0] - SHOWN // 2, len(all_) - SHOWN))
        out = ["", " " + look.hot("Which chat?") + (look.soft("  search: ") + typed[0] if typed[0] else look.soft("  type to search")), ""]
        for n, c in list(enumerate(all_))[first:first + SHOWN]:
            new = c["conversation_id"] == "new"
            when = "" if new else f"{c.get('last_updated', '')} · {c.get('turn_count', 0)}"
            title = "New chat" if new else look.pink.fit(str(c.get("title") or "untitled"), room - len(when) - 7)
            gap = " " * max(2, room - 4 - look.size(title) - len(when))
            out.append((" " + look.hot("❯") + " " + title if n == at[0] else look.soft("   " + title)) + look.soft(gap + when))
        if not all_:
            out.append(look.soft("   nothing with that in the title"))
        more = len(all_) - first - SHOWN
        out += [look.soft(f"   {more} more below") if more > 0 else "", look.soft("   ↑↓ move · Enter open · Esc " + ("clear" if typed[0] else "close"))]
        return ANSI("\n".join(out))
    body = HSplit([Window(FormattedTextControl(draw, show_cursor=False), dont_extend_height=True)])
    return Box([], inp, out)._app(body, kb).run()
