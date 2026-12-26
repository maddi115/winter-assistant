"""M2 - one frame for every screen, so everything is always in the same spot:

   WITHER STORM   Files > Help > Start          where you are
  ───────────────────────────────────
   the list
  ───────────────────────────────────
   one line about the row you're on
   the keys

Every list ends with "< Back": one step back. Esc and ← do the same. Pink is only for the row you're on. Grey is extra. The height stays the same while a screen is open, so nothing jumps.
"""
from dataclasses import dataclass

from tui import keys, look

NAME, WIDEST, LOW, HIGH = "WITHER STORM", 84, 8, 16


@dataclass
class Item:
    name: str
    right: str = ""                                           # a number or a state, on the right
    info: str = ""                                            # what it is, shown at the bottom when you're on it
    value: object = None
    gap: bool = False                                         # an empty line above it


def width():
    return min(WIDEST, look.width())


def fit(text, n):
    """Cut off at n places. Spaces stay how they are, or the columns wouldn't line up."""
    if look.size(text) <= n:
        return text
    out, used = "", 0
    for ch in text:
        if used + look.size(ch) > n - 3:
            break
        out, used = out + ch, used + look.size(ch)
    return (out.rstrip() + "...")[:max(n, 0)]


def cell(text, n, right=False):
    """This text in exactly n places."""
    text = fit(text, n)
    space = " " * max(0, n - look.size(text))
    return space + text if right else text + space


def two(left, right, n):
    """left ........ right, n wide"""
    right = fit(right, n // 2)
    return cell(left, max(1, n - look.size(right) - 2 * bool(right))) + "  " * bool(right) + right


def crumbs(steps=(), at=0, right=""):
    """The top line. steps = where you can be, at = where you are."""
    way = look.soft(" > ").join(look.hot(s) if n == at else look.soft(s) for n, s in enumerate(steps))
    left = " " + look.tint("\033[1m", NAME) + ("   " + way if steps else "")
    return left + " " * max(2, width() - look.size(left) - look.size(right) - 1) + look.soft(right)


def rule():
    return look.soft(" " + "─" * (width() - 2))


def frame(top, body, info, foot, high, lines=2, typed=False):
    """The whole screen as text. body is filled up to high lines, info to lines. typed = leave out the bottom half, because a line to type on comes in between."""
    body = list(body)[:high] + [""] * (high - len(body))
    said = [" " + x for x in look.wrap(info, width() - 3)][:lines] if info else []
    upper = ["", top, rule(), *body, rule(), *(said + [""] * (lines - len(said)))]
    lower = [" " + look.soft(fit(foot, width() - 2))]
    return "\n".join(upper), "\n".join(lower) if typed else "\n".join(upper + lower)


def row(name, right, on):
    text = two(name, right, width() - 5)
    return " " + look.hot("> " + text) if on else "   " + text[:len(name)] + look.soft(text[len(name):]) if text.startswith(name) else "   " + text


def _show(draw, kb, inp, out):
    from prompt_toolkit.formatted_text import ANSI
    from prompt_toolkit.layout import HSplit, Window
    from prompt_toolkit.layout.controls import FormattedTextControl
    return keys.Box([], inp, out)._app(HSplit([Window(FormattedTextControl(lambda: ANSI(draw()), show_cursor=False), dont_extend_height=True)]), kb).run()


def _closing(kb, result):
    for key in ("escape", "c-c", "c-d"):
        kb.add(key, eager=True)(lambda event: event.app.exit(result=result))


def choose(items, steps=(), step=0, head=(), at=0, foot="Enter open   Esc back", more=(), right="", back="< Back", inp=None, out=None):
    """The value of the row you chose and the key you pressed, or (None, "") when you went back. head = lines above the list, more = other keys that count."""
    from prompt_toolkit.key_binding import KeyBindings
    items = [*items, *[Item(back, "", "One step back." if back == "< Back" else "Back to the chat.", None, True)] * bool(back)]
    kb, at = KeyBindings(), [min(at, len(items) - 1)]
    head = [x for h in head for x in (look.wrap(h, width() - 4) if h else [""])]
    space = sum(i.gap for i in items)
    high = max(LOW, min(HIGH + len(head), len(head) + bool(head) + len(items) + space))

    def move(by):
        at[0] = (at[0] + by) % len(items) if abs(by) == 1 else max(0, min(len(items) - 1, at[0] + by))
    for key, by in (("up", -1), ("down", 1), ("tab", 1), ("pageup", -8), ("pagedown", 8)):
        kb.add(key)(lambda event, by=by: move(by))
    kb.add("enter")(lambda event: event.app.exit(result=(items[at[0]].value, "enter")))
    for key in more:
        for k in {key, key.upper()}:
            kb.add(k)(lambda event, key=key: event.app.exit(result=(items[at[0]].value, key)))
    _closing(kb, (None, ""))
    if back:
        kb.add("left")(lambda event: event.app.exit(result=(None, "")))

    def draw():
        rows, on = [], 0
        for n, i in enumerate(items):
            rows += [""] * i.gap
            on = len(rows) if n == at[0] else on
            rows.append(row(i.name, i.right, n == at[0]))
        room = high - len(head) - bool(head)
        first = max(0, min(on - room // 2, len(rows) - room))
        return frame(crumbs(steps, step, right), ["   " + h for h in head] + [""] * bool(head) + rows[first:first + room], items[at[0]].info, foot, high)[1]
    return _show(draw, kb, inp, out)


def page(lines, steps=(), step=0, right="", foot="↑↓ scroll   Enter or Esc  < Back", inp=None, out=None):
    """Something to read."""
    from prompt_toolkit.key_binding import KeyBindings
    kb, at = KeyBindings(), [0]
    lines = [x for t in lines for x in (look.wrap(t, width() - 4) if t else [""])]
    high = max(LOW, min(HIGH + 4, len(lines)))
    last = max(0, len(lines) - high)
    for key, by in (("up", -1), ("down", 1), ("pageup", -high), ("pagedown", high), ("space", high), ("home", -10 ** 9), ("end", 10 ** 9)):
        kb.add(key)(lambda event, by=by: at.__setitem__(0, max(0, min(last, at[0] + by))))
    for key in ("enter", "left"):
        kb.add(key)(lambda event: event.app.exit(result=None))
    _closing(kb, None)
    where = lambda: f"line {at[0] + 1} to {min(len(lines), at[0] + high)} of {len(lines)}" if last else ""
    return _show(lambda: frame(crumbs(steps, step, right), ["   " + x for x in lines[at[0]:at[0] + high]], look.soft(where()), foot, high, 1)[1], kb, inp, out)


def line(label, info="", steps=(), step=0, foot="Enter done   Esc back", inp=None, out=None):
    """One line that you type. None = you closed it."""
    from prompt_toolkit.buffer import Buffer
    from prompt_toolkit.formatted_text import ANSI
    from prompt_toolkit.key_binding import KeyBindings
    from prompt_toolkit.layout import HSplit, Window
    from prompt_toolkit.layout.controls import BufferControl, FormattedTextControl
    from prompt_toolkit.layout.processors import BeforeInput
    text, kb = Buffer(multiline=False), KeyBindings()
    kb.add("enter")(lambda event: event.app.exit(result=text.text))
    _closing(kb, None)
    box = lambda f: Window(FormattedTextControl(lambda: ANSI(f()), show_cursor=False), dont_extend_height=True)
    body = HSplit([box(lambda: "\n".join(["", crumbs(steps, step), rule(), "   " + label])),
                   Window(BufferControl(buffer=text, input_processors=[BeforeInput(lambda: ANSI(" " + look.hot("> ")))]), wrap_lines=True, dont_extend_height=True),
                   box(lambda: "\n".join([rule(), " " + look.soft(fit(info, width() - 2)), " " + look.soft(foot)]))])
    return keys.Box([], inp, out)._app(body, kb).run()


def table(head, rows, wide=None):
    """Lines of a table: the first column on the left, the others lined up on the right."""
    rows = [[str(c) for c in r] for r in rows]
    size = [max(look.size(r[k]) for r in [list(head)] + rows) for k in range(len(head))]
    size[0] = min(size[0], (wide or width()) - sum(size[1:]) - 3 * len(size))
    show = lambda r: "   ".join(cell(c, n, k > 0) for k, (c, n) in enumerate(zip(r, size))).rstrip()
    return [look.soft(show(list(head)))] + [show(r) for r in rows]
