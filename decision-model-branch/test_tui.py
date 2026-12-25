#!/usr/bin/env python
"""Checks how Winter looks: folding, wrapping, the input box, the chat list, the quiet start.   python decision-model-branch/test_tui.py"""
import io
import json
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import paths                                                 # noqa: F401  first: it makes everything else findable
from core import colors
from core.colors import strip
from test_stack.test_brain_offline import FAILED, PASSED, check
from tests.test_fixed_tests import quiet
import backup
from tui import keys, look, save
from tui.live import Live
from tui.quiet import QuietStart
from tui.window import commands, window_on

MADDI = """I've gone back and forth on that. The only yogurt I eat is [1] greek yogurt 0% fat [2].
   🧵 [1] twitch · 2025-08-15 23:38
    → The only yogurt I eat is.

⏱️  0.7s

   🩹 healed: [1] was cut off
🧭  steering wheel  🟡 best pick, not proven
   [1]  0x01:124C  chat_messages.csv line 5431 · 2025-08-15
       T1 real words ✓
   [2]  0x01:124B  chat_messages.csv line 5430 · 2025-08-15
   type: that's right   or   that's wrong
"""


def folding():
    print("\nFolding")
    a, line, rest = look.fold(MADDI)
    check("the answer stays, without the chat around it", a.endswith("0% fat [2].") and "🧵" not in a, a)
    check("the evidence is one line", strip(line) == "○ best pick · 2 of your lines · healed · 0.7s", strip(line))
    check("nothing is lost: the rest is in the details", all(x in rest for x in ("🧵 [1]", "0x01:124B", "T1 real words", "healed")), rest)
    a, _, rest = look.fold(MADDI.replace("   🧵", "   " + colors.DIM + "🧵"))
    check("...in color too", "🧵" not in a and "🧵" in rest, a)
    a, _, rest = look.fold(MADDI.replace("🧵 [1]", "[1]"))
    check("...and a source without chat around it", a.endswith("[2].") and "[1] twitch" in rest, a)
    tool = "\n\"coffee\": 2 messages\nFirst: 2025\n\n⏱️  0.1s\n\n🧭  steering wheel  ✅ proven: every message, counted\n   🔧 K3\n"
    a, line, _ = look.fold(tool)
    check("a tool: all its lines stay", a.count("\n") == 1 and strip(line) == "✓ proven · every message, counted · 0.1s", (a, strip(line)))
    a, line, _ = look.fold("Yo.\n\n⏱️  0.0s\n\n   0x01@12 · your real words from 2025-08-24 · that's right / that's wrong teaches me\n")
    check("small talk: your words, and the day", a == "Yo." and strip(line) == "your words, Aug 24, 2025 · 0.0s", strip(line))
    check("a plain line isn't folded", look.fold("Type: tools\n") == ("Type: tools", "", ""))


def lines():
    print("\nLines")
    for n in (30, 57, 100):
        out = look.wrap(colors.GREEN + "greek yogurt 😀😀 " * 12 + colors.RESET + "x" * 150, n)
        if any(look.size(x) > n for x in out) or strip("".join(out)).replace(" ", "") != ("greekyogurt😀😀" * 12 + "x" * 150):
            check(f"wrap at {n}", False, out)
    check("long text, colors, emojis and links fit every width, and no letter is lost", True)
    out = look.wrap("    indented words that go on and on", 20)
    check("an indented line stays indented", len(out) > 1 and all(x.startswith("    ") for x in out), out)
    check("the next line starts under the first word", look.hang("● ", "a b c d e f g h", 9).split("\n")[1].startswith("  "))
    b = look.box(["x" * 200, "ok"]).split("\n")
    check("the box is straight, also with too much in it", len({look.size(x) for x in b}) == 1, b)
    check("the welcome box too", len({look.size(x) for x in look.welcome("agentWinter", ["a", "b 😀", "c"]).split("\n")}) == 1)


class Screen(io.StringIO):
    def isatty(self): return True


def the_line():
    print("\nThe working line")
    s = Screen()
    p = Live(["route", "find", "fight"], out=s, live=True).start()
    p.stage("fight", "round 2")
    p.versus([("A", 0.8, "black coffee"), ("B", 0.3, "tea")])
    p._draw()
    check("it says what she does, and A and B fill up under it", "Truth against truth" in s.getvalue() and "black coffee" in s.getvalue() and p.tall == 3)
    p.finish("healed")
    check("it takes all its lines away, and the cursor is back", s.getvalue().endswith("\033[2K\033[2A\r\033[?25h"), repr(s.getvalue()[-60:]))
    check("every width works", all(look.size(x) <= n for n in (20, 40, 80, 160) for x in Live(["route", "find"], live=False).lines(n)))


def typing():
    print("\nThe input box")
    if not keys.THERE:
        check("prompt_toolkit isn't installed: a plain line still works", callable(keys.Box([]).ask))
        return
    from prompt_toolkit.input import create_pipe_input
    from prompt_toolkit.output import DummyOutput

    def ask(typed, box=None):
        with create_pipe_input() as inp:
            inp.send_text(typed)
            b = box or keys.Box(commands())
            b.inp, b.out = inp, DummyOutput()
            return b.ask()
    down, up = "\x1b[B", "\x1b[A"
    check("typing and Enter", ask("hello there\r") == "hello there")
    check("/de + Enter takes the one from the menu", ask("/de\r") == "/details" and ask("/k3 coffee\r") == "/k3 coffee")
    first, second = keys.matching(commands(), "/")[:2]
    check("arrows walk through the menu", ask("/" + down + "\r") == "/" + second[0] and ask("/" + down + up + "\r") == "/" + first[0])
    check("Tab fills it in, so you can add a word", ask("/sea\tcoffee\r") == "/search coffee")
    check("Ctrl+O opens the details, Ctrl+C twice closes", ask("\x0f") == keys.DETAILS and ask("\x03\x03") == keys.CLOSE and ask("abc\x03hi\r") == "hi")
    b = keys.Box(commands())
    ask("first\r", b)
    check("up brings back what you typed", ask(up + "\r", b) == "first")
    check("a / in a sentence opens no menu", not keys.matching(commands(), "/k3 coffee") and not keys.matching(commands(), "and/or"))

    def pick(typed, chats):
        with create_pipe_input() as inp:
            inp.send_text(typed)
            return keys.pick_chat(chats, inp, DummyOutput())
    chats = [{"conversation_id": f"c{n}", "title": t, "last_updated": "3:12 AM", "turn_count": n} for n, t in enumerate(["meow", "bow wow", "pigeons"] + ["x"] * 30)]
    check("the chat list: Enter is a new chat, down is the newest one", pick("\r", chats) == "new" and pick(down + "\r", chats) == "c0" and pick("\r", []) == "new")
    check("...typing searches", pick("pig\r", chats) == "c2" and pick("zzz\r\x1b\r", chats) == "new")
    check("...Esc closes", pick("\x1b", chats) is None)


def the_header():
    print("\nThe box when she starts")
    real = look.width
    long = ["7,850 of your messages · 226 notes", "MiniMax M3 + Qwen 9B pick · 13 tools", "new chat"]
    for room in (64, 90, 120):
        look.width = lambda: room
        rows = strip(look.welcome("agentWinter", long)).split("\n")
        check(f"nothing is cut off, and it's a straight box ({room} wide)", all(any(x in r for r in rows) for x in long) and "..." not in "".join(rows) and len({look.size(r) for r in rows}) == 1, "\n" + "\n".join(rows))
        check("...the same space between the cat and every line", len({r.index(x) for x in ["agentWinter"] + long for r in rows if x in r}) == 1)
    look.width = lambda: 90
    rows = strip(look.welcome("agentWinter", ["12,850 of your messages · 1,226 notes · Qwen 9B and some more", "x"])).split("\n")
    check("a longer line: the box grows with it", "some more" in "".join(rows) and len({look.size(r) for r in rows}) == 1, rows)
    look.width = lambda: 66
    rows = strip(look.welcome("agentWinter", ["x" * 80, "y"])).split("\n")
    check("no room for that: only the text gets shorter, the cat stays whole", "..." in "".join(rows) and all(look.size(r) == 66 for r in rows) and rows[2].index("x") == rows[1].index("a"), rows)
    look.width = real

    class A:
        says_on, notes_line, brain, config = "MiniMax M3 + Qwen 9B pick · 13 tools", "226 notes", None, type("C", (), {"model_name": "qwen3.5:9b"})()

    class UI:
        def __init__(self, adapter): self.adapter, self.label, self.persona, self.conversation_title = adapter, "agentWinter", "viewer1", ""
    A.brain = type("B", (), {"h": type("H", (), {"store": type("S", (), {"rows": [0] * 7850})()})()})()
    out = strip(quiet(window_on(UI)(A()).show_header)[1])
    check("your messages and notes on one line, who picks on the next, and Qwen only once", "7,850 of your messages · 226 notes " in out and "MiniMax M3 + Qwen 9B pick · 13 tools " in out and out.count("Qwen") == 1, out)
    A.says_on = "your whole stack · 13 tools"
    check("Qwen alone: he's named too", "226 notes · Qwen 9B" in strip(quiet(window_on(UI)(A()).show_header)[1]))


class Adapter:
    says_on, new_bar = "3 rounds", None
    def __init__(self): self.got = []
    def news(self): return "a page"
    def get_recent_turns(self, n): return [{"user": "meow", "assistant": "Meow meow."}]
    def search_history(self, q, limit): return [{"datetime": "today", "user": "meow", "assistant": "Meow meow."}] if q == "meow" else []

    def chat(self, text):
        self.got.append(text)
        if text == "boom":
            raise RuntimeError("oh no")
        if text == "wait":
            raise KeyboardInterrupt
        bar = self.new_bar()
        bar.finish()
        yield MADDI


def the_window():
    print("\nThe chat window")

    class UI:
        def __init__(self, adapter): self.adapter, self.label, self.persona, self.conversation_title = adapter, "agentWinter", "viewer1", ""

    def talk(*typed):
        w = window_on(UI)(Adapter())
        left = list(typed)
        w.box = type("Box", (), {"ask": lambda s, hint="": left.pop(0)})()
        return w, strip(quiet(w.run)[1])
    w, out = talk("do you like yogurt", "/details", "/quit")
    check("welcome, the page, your line, the answer, the small line", all(x in out for x in ("agentWinter", "a page", "do you like yogurt", "● I've gone back", "⎿  ○ best pick")), out)
    check("the evidence only shows after /details", "0x01:124C" not in out.split("⎿")[1].split("\n")[0] and "0x01:124C" in out)
    check("quit and /auto: she goes on. /close: everything stops", w.next == "night" and talk("/auto")[0].next == "night" and talk("/close")[0].next == "close")
    w, out = talk("boom", "wait", "hi", "/history", "/search meow", "/search zebra", "/close")
    check("one broken answer doesn't close the chat, and neither does Ctrl+C", "That broke (RuntimeError: oh no)" in out and "Stopped." in out and w.adapter.got == ["boom", "wait", "hi"], out)
    ears = type("Quiet", (), {"problems": lambda s: ["⚠️  Graph disabled"], "off": lambda s: None})()
    w = window_on(UI, ears)(Adapter())
    w.box = type("Box", (), {"ask": lambda s, hint="": "/close"})()
    check("a problem while she starts is shown", "Graph disabled" in strip(quiet(w.run)[1]))
    check("history and search", "Meow meow." in out and 'closest to "meow"' in out and 'Nothing about "zebra"' in out, out)
    check("a command with a / reaches her without it", talk("/k4", "/close")[0].adapter.got == ["k4"])


def the_start():
    print("\nThe quiet start")

    def loads(crash=None):
        with QuietStart() as q:
            print("✅ LanceDB storage ready\n⚠️  Graph disabled: old")
            if crash:
                raise crash
        return q
    q, out = quiet(loads)
    check("nothing on screen, but problems are kept", "LanceDB" not in out and q.problems() == ["⚠️  Graph disabled: old"], out)

    def broken(e):
        try:
            loads(e)
        except BaseException:
            pass
    check("she can't start: you see everything", "LanceDB storage ready" in quiet(broken, SystemExit(1))[1] and "LanceDB" in quiet(broken, RuntimeError("x"))[1])
    check("closing the chat list is no crash", "LanceDB" not in quiet(broken, SystemExit(0))[1])
    check("the real screen is always given back", sys.stdout is sys.__stdout__)


def the_backup():
    print("\nThe backup")
    said = json.dumps({"home": r"C:\Users\viewer1", "docs": r"C:\Users\viewer1\OneDrive\Documents", "desk": r"C:\Users\viewer1\Desktop", "sys": "C:", "drives": [
        {"at": "C:\\", "name": "", "free": 9e10, "kind": "Fixed"}, {"at": "D:\\", "name": "Data", "free": 5e11, "kind": "Fixed"}, {"at": "E:\\", "name": "STICK", "free": 1.4e10, "kind": "Removable"},
        {"at": "F:\\", "name": "", "free": 0, "kind": "CDRom"}, {"at": "G:\\", "name": "Google Drive", "free": 1e10, "kind": "Fixed"}]})
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        for f in ("d", "e", "c/Users/viewer1/OneDrive/Documents", "c/Users/viewer1/Desktop", "c/Users/viewer1/Downloads", "old"):
            (t / f).mkdir(parents=True)
        all_ = save.from_windows(said, str(t), lambda p: p.endswith("/d"))
        by = {p.title: p for p in all_}
        check("the stick is first, then your drives and folders, but not C: or a CD", [p.title for p in all_] == ["E: STICK", "D: Data", "G: Google Drive", "Documents", "Downloads", "Desktop"], [p.title for p in all_])
        check("a stick Ubuntu can't see goes through Windows", by["E: STICK"].path == "" and by["E: STICK"].windows == "E:\\" and by["D: Data"].path == f"{t}/d")
        check("OneDrive and Google Drive say that they go online", all("goes online" in by[n].about for n in ("Documents", "G: Google Drive")) and "online" not in by["Desktop"].about)
        check("no Windows, or an answer that makes no sense: no crash", save.from_windows("") == save.from_windows("[]") == save.from_windows("{}") == [])
        check("a Windows path works in Ubuntu", save.to_linux(r'"D:\my stuff\x"') == "/mnt/d/my stuff/x" and save.to_linux("E:") == "/mnt/e" and save.to_linux("/home/x") == "")
        file, made = t / "last.json", []

        def do(place, say):
            made.append(place.title)
            return str(t / "x.zip"), 5, 2e6, []

        def run(at, words="", d=do):
            seen = []
            def menu(title, about, rows, start, foot):
                seen.append((about, rows, start))
                return (at, "enter") if at is not None else (None, "")
            out = strip(quiet(save.run, menu, lambda *a, **k: words, lambda x: None, lambda: all_, d, file)[0])
            return out, seen[0]
        out, (about, rows, _) = run(None)
        check("Esc makes nothing", out == "" and not made and "no backup yet" in about and rows[-1][0] == "Another folder")
        out, _ = run(0)
        check("on the stick: it says where, and to eject it", "on E: STICK" in out and "Eject" in out and "Never put it on GitHub" in out and made == ["E: STICK"], out)
        _, (about, rows, start) = run(None)
        check("next time it knows when and where", "today" in about and rows[start][2] == "● last time" and start == 0, (about, start))
        out, _ = run(5)
        check("on this PC: she says to copy it to a stick too", "USB stick too" in out, out)
        made.clear()
        check("online: only after you typed yes", "I didn't make one" in run(3)[0] and not made and "in Documents" in run(3, "yes")[0] and made == ["Documents"])
        made.clear()
        check("another folder: you type it", "Your backup" in run(6, str(t / "old"))[0] and made == [str(t / "old")])
        out, (_, rows, start) = run(None)
        check("...and next time it's on the list", rows[start][0] == str(t / "old") and rows[start][2] == "● last time", rows)
        file.unlink()
        check("...one that isn't there, half a path, or nothing", "isn't there" in run(6, "/nope/x")[0] and "whole path" in run(6, "stuff")[0] and run(6, "")[0] == "" and len(made) == 1)
        check("...and never in Winter's own folder", "own folder" in run(6, str(paths.ENGINE))[0] and len(made) == 1)

        def full(place, say):
            raise backup.Stopped("There isn't enough room there.")

        def stop(place, say):
            raise KeyboardInterrupt
        check("no room, or Ctrl+C: she says it, and stays open", "enough room" in run(0, d=full)[0] and "Nothing was saved" in run(0, d=stop)[0])

        real, root = backup.make, t / "winter"
        (root / "storage/evidence.lance").mkdir(parents=True)
        (root / "storage/evidence.lance/a").write_text("words")
        backup.make = lambda to=None, said=None: real(root, to, t / "none", said)
        try:
            out, n, size, missing = quiet(save.make, save.Place("here", str(t / "old")))[0]
            check("a real one: made, checked, and what's missing is told", Path(out).exists() and n == 3 and size and "config.json" in missing, (n, missing))
            asked = []
            windows, save.by_windows = save.by_windows, lambda f, d: asked.append((Path(f).exists(), d)) or d + Path(f).name
            try:
                quiet(save.make, save.Place("E:", "", windows="E:\\"))
            finally:
                save.by_windows = windows
            check("a stick only Windows sees: made here first, then copied, and nothing stays behind", asked == [(True, "E:\\")])
            try:
                save.by_windows(out, "E:\\", lambda *a: "BAD")
                check("Windows couldn't copy it: she says so", False)
            except backup.Stopped as e:
                check("Windows couldn't copy it: she says so", "Is the stick still in" in str(e))
            old, put = Path(out).read_bytes(), backup.put

            def breaks(*a):
                raise OSError(28, "No space left on device")
            backup.put = breaks
            try:
                quiet(save.make, save.Place("here", str(t / "old")))
                check("a full disk: your older backup stays whole, and no half one is left", False)
            except backup.Stopped as e:
                check("a full disk: your older backup stays whole, and no half one is left", "enough room" in str(e) and Path(out).read_bytes() == old and len(list((t / "old").iterdir())) == 1)
            finally:
                backup.put = put
        finally:
            backup.make = real
    check("/backup is in the menu", any(c[0] == "backup" for c in commands()))
    typed, save.typed = save.typed, lambda x: f"to {x}"
    try:
        class UI:
            def __init__(self, adapter): self.adapter, self.label, self.persona, self.conversation_title = adapter, "agentWinter", "viewer1", ""
        w, left = window_on(UI)(Adapter()), ["/backup D:\\Old Stuff", "backup plan for friday", "/close"]
        w.box = type("Box", (), {"ask": lambda s, hint="": left.pop(0)})()
        out = strip(quiet(w.run)[1])
        check("/backup with a folder goes there. Without the / it's just something you say", "to D:\\Old Stuff" in out and w.adapter.got == ["backup plan for friday"], (out, w.adapter.got))
    finally:
        save.typed = typed


if __name__ == "__main__":
    folding()
    lines()
    the_line()
    typing()
    the_header()
    the_window()
    the_start()
    the_backup()
    print(f"\n{len(PASSED)} passed, {len(FAILED)} failed")
    sys.exit(1 if FAILED else 0)
