"""M1 - walk through your home folder and pick files. Like cd and ls, with autocomplete. The arrows do the same.

It only looks at names, dates and sizes. It opens no file. It knows the words in WORDS and nothing else, so rm or mv do nothing here.

  Browser   what's in the folders, what matches, and what you picked. No screen, so it can be tested
  run()     the screen
"""
import fnmatch
import os
import threading
import time
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import W1_files
from test_stack.brain.notes import SKIP_DIRS

WORDS = {"ls": "what's here, or in another folder", "cd": "go in. cd .. = back, cd = home", "pick": "select a file, a folder, *.md, all or here", "unpick": "take it off again",
         "select": "the same as pick", "picked": "what you selected", "find": "search by name", "go": "done, use what I selected"}
ALONE = ("picked", "go")                                      # these need nothing behind them
FIND_MOST, FIND_SECONDS, SHOW = 300, 3.0, 7


@dataclass
class Row:
    kind: str                                                 # up, dir, shut, file, back
    name: str
    path: str = ""
    info: str = ""
    size: int = 0


@dataclass(frozen=True)
class Match:
    name: str                                                 # what you see
    fill: str                                                 # the whole line when you take it
    grey: str = ""                                            # the rest of the name behind what you typed
    info: str = ""
    exact: bool = False


def nice_day(day):
    d = date.fromisoformat(day)
    return f"{d:%b} {d.day}" + ("" if d.year == date.today().year else f", {d.year}")


def nice_size(n):
    return f"{n} B" if n < 1000 else f"{n / 1000:.0f} KB" if n < 1e6 else f"{n / 1e6:.1f} MB"


def many(n):
    return f"{n:,} file{'' if n == 1 else 's'}" if n < W1_files.MAX_FILES else f"{W1_files.MAX_FILES:,}+ files"


class Browser:
    def __init__(self, home=None):
        self.home = Path(home or Path.home()).resolve()
        self.cwd, self.view, self.note, self.at = self.home, "folder", "", 0
        self.files, self.folders, self.without = set(), set(), set()      # single files, whole folders, and what you took out of those again
        self.names, self.counts, self.found = {}, {}, []
        self.rows = []
        self.show()

    # ---------------------------------------------------------------- what's in a folder
    def inside(self, path):
        return path == self.home or self.home in path.parents

    def shut(self, path):
        """Why this one can't be opened, or "" """
        why = W1_files.closed(path)
        if path.name in SKIP_DIRS:
            return "programs"
        return "never opened" if why == "private" else why or ("" if self.inside(path) else "not in your home folder")

    def entries(self, folder):
        """(folders, files) as Rows, by name. Read again only after ls, or when you come back."""
        key = str(folder)
        if key in self.names:
            return self.names[key]
        dirs, files = [], []
        try:
            here = list(os.scandir(folder))
        except OSError:
            self.note = "That folder can't be opened."
            here = []
        for x in here:
            if x.name.startswith("."):
                continue
            try:
                real = Path(x.path).resolve() if x.is_symlink() else Path(x.path)
                if real.is_dir() if x.is_symlink() else x.is_dir():
                    why = self.shut(real) or self.shut(Path(x.path))
                    dirs.append(Row("shut" if why else "dir", x.name, str(real), why))
                elif x.is_file() and Path(x.name).suffix.lower() in W1_files.KINDS:
                    s = x.stat()
                    why = self.shut(real) or self.shut(Path(x.path)) or ("too big" if s.st_size > W1_files.MAX_BYTES else "")
                    files.append(Row("shut" if why else "file", x.name, str(real), why or nice_day(time.strftime("%Y-%m-%d", time.localtime(s.st_mtime))), s.st_size))
            except OSError:
                continue
        self.names[key] = sorted(dirs, key=lambda r: r.name.lower()), sorted(files, key=lambda r: r.name.lower())
        return self.names[key]

    def count(self, folder):
        """How many files she could read in there, with subfolders. Only names."""
        if folder not in self.counts:
            self.counts[folder] = {f for f, _, _ in W1_files.look([folder]).files}
        return self.counts[folder]

    # ---------------------------------------------------------------- what you see
    def show(self, view="folder"):
        self.view, rows = view, []
        if view == "folder":
            dirs, files = self.entries(self.cwd)
            rows += [Row("up", "..", str(self.cwd.parent))] * (self.cwd != self.home) + dirs + files
        elif view == "find":
            rows += self.found
        else:
            rows += [Row("dir", self.short(p) + "/", p, "with subfolders") for p in sorted(self.folders)] + [Row("file", self.short(p), p) for p in sorted(self.files)]
        rows += [Row("back", "< Back")]                       # the last row, so ↑ from the top goes straight to it
        self.rows, self.at = rows, max(0, min(self.at, len(rows) - 1))

    def start_at(self, name=""):
        """The arrow goes to this name, or to the first folder or file."""
        want = next((n for n, r in enumerate(self.rows) if r.name == name), None) if name else None
        self.at = want if want is not None else next((n for n, r in enumerate(self.rows) if r.kind in ("dir", "file")), 0)

    def short(self, path):
        p = Path(path)
        if p == self.home:
            return "~"
        return "~/" + str(p.relative_to(self.home)) if self.inside(p) else str(p)

    # ---------------------------------------------------------------- your picks
    def _in(self, path, some):
        return path in some or any(str(p) in some for p in Path(path).parents)

    def is_picked(self, path):
        """Only what really gets read: a readme in a folder you picked has no tick, until you pick it yourself."""
        if path in self.files:
            return True
        if not self._in(path, self.folders) or self._in(path, self.without):
            return False
        return any(path in self.count(f) for f in self.folders) or not Path(path).is_file()

    def selected(self):
        out = set(self.files)
        for f in self.folders:
            out |= {x for x in self.count(f) if not self._in(x, self.without)} if self.without else set(self.count(f))
        return out

    def _under(self, some, folder):
        return {p for p in some if not self._in(p, {folder})}

    def pick(self, path, folder=False):
        if folder:
            self.files, self.folders, self.without = (self._under(s, path) for s in (self.files, self.folders, self.without))
            if not self._in(path, self.folders):
                self.folders.add(path)
            elif self._in(path, self.without):                # it was taken out together with the folder above it
                self.files |= set(self.count(path))
        else:
            self.without.discard(path)
            if not self.is_picked(path):
                self.files.add(path)

    def unpick(self, path):
        self.files, self.folders = self._under(self.files, path), self._under(self.folders, path)
        if self._in(path, self.folders):
            self.without.add(path)
        self.without = {p for p in self.without if self._in(p, self.folders)}

    def toggle(self, row):
        """Space on a row."""
        if row.kind == "shut":
            self.note = "I don't open private folders or files." if row.info == "never opened" else f"I can't use that one: {row.info}."
        elif row.kind == "dir" and not self.is_picked(row.path) and not self.count(row.path):
            self.note = "There's nothing in there that I can read."
        elif row.kind in ("file", "dir"):
            (self.unpick if self.is_picked(row.path) else lambda p: self.pick(p, row.kind == "dir"))(row.path)
        self._again(row)

    def whole(self):
        """The a key: everything in this folder, with subfolders. Again = off."""
        at = str(self.cwd)
        if not self.is_picked(at) and not self.count(at):
            self.note = "There's nothing in here that I can read."
        else:
            (self.unpick if self.is_picked(at) else lambda p: self.pick(p, True))(at)
        self.show(self.view)

    def right_here(self):
        """The h key: only the files right here. Again = off."""
        mine = [f.path for f in self.entries(self.cwd)[1] if f.kind == "file"]
        done = bool(mine) and all(map(self.is_picked, mine))
        self.note = "" if mine else "There are no files right here."
        for f in mine:
            (self.unpick if done else self.pick)(f)
        self.show(self.view)

    def tick(self, row):
        """[x], [ ], or [-] when only a part of a folder is selected"""
        if row.kind not in ("dir", "file"):
            return "   "
        if self.is_picked(row.path):
            part = row.kind == "dir" and any(self._in(p, {row.path}) for p in self.without)
            return "[-]" if part else "[x]"
        return "[-]" if row.kind == "dir" and any(self._in(p, {row.path}) for p in self.files | self.folders) else "[ ]"

    def about(self, row):
        """The info line for a row."""
        if row.kind == "up":
            return "Go back"
        if row.kind == "back":
            return "One step back. What you selected stays selected."
        if row.kind == "shut":
            return {"never opened": "Private. It's never opened, not even its names", "programs": "Programs, not notes. It's skipped"}.get(row.info, f"Locked: {row.info}")
        if row.kind == "file":
            return " · ".join(x for x in (row.name, nice_size(row.size) if row.size else "", row.info, "selected" if self.is_picked(row.path) else "") if x)
        return f"{row.name.rstrip('/')}/ · {self.counted(row.path) or 'counting...'}, with subfolders"

    def _again(self, row):
        """Draw it again with the arrow on the same row."""
        self.show(self.view)
        self.at = next((n for n, r in enumerate(self.rows) if (r.kind, r.path, r.name) == (row.kind, row.path, row.name)), self.at)

    def open(self, row):
        """Enter on a row. True = done, use the picks. "back" = one step back in the menu."""
        if row.kind == "back":
            if self.view == "folder":
                return "back"
            self.up()
            return False
        if row.kind == "up":
            self.up()
        elif row.kind == "dir" and self.view != "picked":
            self.enter(Path(row.path))
        elif row.kind == "file" and self.view != "picked" and not self.selected():
            self.pick(row.path)                               # just this one file
            return True
        else:
            self.toggle(row)
        return False

    def up(self):
        if self.view != "folder":
            self.show()
            self.start_at()
        elif self.cwd != self.home:
            was = self.cwd.name
            self.enter(self.cwd.parent)
            self.start_at(was)

    def enter(self, path):
        why = "" if path == self.home else self.shut(path)
        if why:
            self.note = "I don't open private folders." if why == "never opened" else f"I can't go there: {why}." + (" Drop or paste the path instead." if "home" in why else "")
            return False
        self.names.pop(str(path), None)
        self.cwd, self.at = path, 0
        self.show()
        self.start_at()
        return True

    # ---------------------------------------------------------------- reading what you typed
    def base(self, text):
        """(the folder that's meant so far, what's typed of the last name, the part before it) for no, notes/id, ~/notes/ or ../x. None = it's no real place"""
        before, slash, last = text.rpartition("/")
        if not slash:
            return self.cwd, last, ""
        folder = self.follow(before or "/")
        return (folder, last, before + "/") if folder else (None, last, before + "/")

    def follow(self, text):
        """The path you mean, or None. Big or small letters don't matter. It can be outside your home folder: that's stopped later."""
        text = text.strip()
        at = Path("/") if text.startswith("/") else self.home if text.split("/")[0] == "~" else self.cwd
        for part in [p for p in text.split("/") if p and p != "~"]:
            if part == ".":
                continue
            if part == "..":
                at = at.parent
                continue
            if (at / part).exists():
                at = at / part
                continue
            if not self.inside(at):
                return None
            got = [r for g in self.entries(at) for r in g if r.name.lower() == part.lower()]
            if len(got) != 1:
                return None
            at = Path(got[0].path)
        return at.resolve()

    def place(self, text):
        """The same, and also for a name in "quotes" or with a\\ space, like a terminal writes it."""
        got = self.follow(text)
        if got is None or not got.exists():
            got = next((Path(p).resolve() for p in W1_files.dropped(text) if Path(p).is_absolute() and Path(p).exists()), None) or self.follow(text.strip("\"'").replace("\\ ", " "))
        return got if got is not None and got.exists() else None

    def matches(self, line):
        """What fits with what you're typing, the best first."""
        word, space, rest = line.partition(" ")
        if not space:
            low = word.lower()
            return [Match(w, w if w in ALONE else w + " ", w[len(word):], what, w == low) for w, what in WORDS.items() if low and w.startswith(low)]
        word, rest = word.lower(), rest.lstrip()
        if word not in ("cd", "ls", "pick", "select", "unpick"):
            return []
        if word == "unpick":
            options = [(self.short(p) + "/", p, "with subfolders") for p in sorted(self.folders)] + [(self.short(p), p, "") for p in sorted(self.files)]
            options += [(r.name, r.path, r.info) for r in self.entries(self.cwd)[1] if r.kind == "file" and r.path not in self.files and self.is_picked(r.path)]
            return self._best(options, rest, "unpick ")
        folder, typed, before = self.base(rest)
        if folder is None or not self.inside(folder) or folder != self.home and self.shut(folder):
            return []
        dirs, files = self.entries(folder)
        options = [(r.name + "/", r.path, self.counted(r.path)) for r in dirs if r.kind == "dir"]
        options += [(r.name, r.path, r.info) for r in files if r.kind == "file"] if word in ("pick", "select") else []
        if word in ("pick", "select") and not before:
            options += [("all", "", "everything here, with subfolders"), ("here", "", "only the files right here")]
        return self._best(options, typed, f"{word} {before}")

    @staticmethod
    def _best(options, typed, front):
        low, out = typed.lower(), []
        for n, (name, _, info) in enumerate(options):
            at = name.lower().find(low)
            if at >= 0:
                out.append((at > 0, n, Match(name, front + name, name[len(typed):] if at == 0 and low else "", info, name.lower().rstrip("/") == low)))
        out.sort(key=lambda x: (not x[2].exact, x[0], x[1]))
        return [m for *_, m in out]

    def counted(self, path):
        return many(len(self.counts[path])) if path in self.counts else ""

    # ---------------------------------------------------------------- doing what you typed
    def do(self, line):
        """One typed line. True = done, use the picks."""
        self.note = ""
        word, _, rest = line.strip().partition(" ")
        word, rest = word.lower(), rest.strip()
        if word not in WORDS:
            dropped = [Path(p).resolve() for p in W1_files.dropped(line) if Path(p).is_absolute() and Path(p).exists()]
            if dropped:                                       # you dragged a file into the window
                for p in dropped:
                    self._pick_path(p)
                self.show()
            else:
                self.note = f"\"{word}\" does nothing here. Type ? for the words I know."
            return False
        return bool(getattr(self, "_" + word)(rest))

    def _ls(self, rest):
        if not rest:
            self.names.clear()
            self.counts = {k: v for k, v in list(self.counts.items()) if k in self.folders}
            self.show()
            self.start_at()
            return
        p = self.place(rest)
        if p is None or not p.is_dir() or p != self.home and self.shut(p):
            self.note = "I don't open private folders." if p is not None and self.shut(p) == "never opened" else f"There's no folder {rest} here."
            return
        dirs, files = self.entries(p)
        names = [r.name + "/" for r in dirs if r.kind == "dir"] + [r.name for r in files if r.kind == "file"]
        self.note = f"{self.short(p)}: " + ("   ".join(names[:30]) + (f"   and {len(names) - 30} more" if len(names) > 30 else "") if names else "nothing I can read")

    def _cd(self, rest):
        if rest in ("", "~", "~/"):
            self.enter(self.home)
            return
        p = self.place(rest)
        if p is None:
            self.note = f"There's no folder {rest} here."
        elif p.is_file():
            self.note = f"{p.name} is a file. Type: pick {p.name}"
        else:
            was = self.cwd
            if self.enter(p) and p in was.parents:
                self.start_at(was.relative_to(p).parts[0])

    def _pick(self, rest):
        if not rest:
            self.note = "Select what? Like: pick van.md, pick *.md, pick all"
            return
        if rest.lower() in ("all", "."):
            if not self.is_picked(str(self.cwd)):
                self.whole()
        elif rest.lower() == "here":
            for f in self.entries(self.cwd)[1]:
                if f.kind == "file":
                    self.pick(f.path)
        elif self.place(rest) is None and any(c in rest for c in "*?["):
            folder, pattern, _ = self.base(rest)
            got = [r for r in self.entries(folder)[1] if r.kind == "file" and fnmatch.fnmatch(r.name.lower(), pattern.lower())] if folder and self.inside(folder) and (folder == self.home or not self.shut(folder)) else []
            for r in got:
                self.pick(r.path)
            self.note = f"{many(len(got))} selected." if got else f"Nothing here fits {rest}."
        else:
            p = self.place(rest)
            if p is None:
                self.note = f"There's no {rest} here."
            else:
                self._pick_path(p)
        self.show(self.view)

    def _pick_path(self, p):
        why = "" if p == self.home else W1_files.closed(p)    # a path you give yourself may be outside your home folder, like a USB stick
        if why:
            self.note = "I don't open private folders or files." if why == "private" else f"I can't use that one: {why}."
        elif p.is_file() and p.suffix.lower() not in W1_files.KINDS:
            self.note = f"I can only read .md, .txt and .csv, not {p.suffix or 'that'}."
        elif p.is_file() and p.stat().st_size > W1_files.MAX_BYTES:
            self.note = "That file is too big."
        elif p.is_dir() and not self.count(str(p)):
            self.note = "There's nothing in there that I can read."
        else:
            self.pick(str(p), p.is_dir())
            self.note = f"Selected: {self.short(p)}"

    _select = _pick

    def _unpick(self, rest):
        if rest.lower() == "all":
            self.files, self.folders, self.without = set(), set(), set()
        else:
            p = self.place(rest) if rest else None
            if p is None or not (self.is_picked(str(p)) or str(p) in self.folders):
                self.note = f"{rest or 'That'} isn't selected."
            else:
                self.unpick(str(p))
        self.show(self.view)

    def _picked(self, rest):
        if not self.selected():
            self.note = "You didn't select anything yet."
            return
        self.show("picked")
        self.start_at()
        gone = len(self.without)
        self.note = "Space takes something off. ← goes back." + (f" {gone} taken out of a folder you selected." if gone else "")

    def _find(self, rest):
        if not rest:
            self.note = "Find what? Like: find photo"
            return
        low, end, self.found, late = rest.lower(), time.time() + FIND_SECONDS, [], False
        todo = [self.cwd]
        while todo and len(self.found) < FIND_MOST:
            if time.time() > end:
                late = True
                break
            here = todo.pop(0)
            dirs, files = self.entries(here)
            for r in dirs + files:
                if r.kind == "shut":
                    continue
                if low in r.name.lower():
                    self.found.append(Row(r.kind, str(Path(r.path).relative_to(self.cwd)) if self.cwd in Path(r.path).parents else self.short(r.path), r.path, r.info, r.size))
                if r.kind == "dir" and r.name not in W1_files.SKIP and Path(r.path).parent == here:       # a shortcut isn't walked into, so it can't go round in circles
                    todo.append(Path(r.path))
        if not self.found:
            self.note = f"Nothing with \"{rest}\" in its name in here." + (" I stopped after 3 seconds." if late else "")
            return
        self.show("find")
        self.start_at()
        self.note = f"{len(self.found)}{'+' if len(self.found) >= FIND_MOST or late else ''} found. ← goes back."

    def _go(self, rest):
        if not self.selected():
            self.note = "Select something first, with Space."
            return False
        return True

    def result(self):
        """(paths, home?, what you took out) for the reader"""
        return sorted(self.files) + sorted(self.folders), False, sorted(self.without)

    def enter_line(self, line, at=0, moved=False):
        """Enter behind something you typed. at = which match, moved = you chose it with the arrows."""
        found = self.matches(line)
        word, space, rest = line.partition(" ")
        if found:
            m = found[min(at, len(found) - 1)]
            typed = rest.rpartition("/")[2] if space else word
            if (moved or typed.strip()) and not (space and not moved and self._means_it(word.lower(), rest)):
                if not space and m.name not in ALONE and not m.exact:
                    return m.fill, False                      # pi -> "pick ", and you go on typing
                line = m.fill
        return "", self.do(line)

    def _means_it(self, word, rest):
        """Is what you typed already a whole name (or all, *.md, ..)? Then no match takes its place."""
        return rest.strip() in ("..", ".", "~") or word in ("pick", "select") and (rest.strip().lower() in ("all", "here") or any(c in rest for c in "*?[")) or self.place(rest) is not None


# ---------------------------------------------------------------- the screen
STEPS = ("Files", "Help", "Start")
HELP = ["KEYS", "Enter      open a folder, or use this one file", "Space      select", "a          select everything here, with subfolders", "h          select only the files right here", "← or ..    go back",
        "go, Enter  go on with what you selected", "Esc        back, and what you selected stays", "", "OR TYPE", *[f"{w:10} {what}" for w, what in WORDS.items() if w != "select"], "",
        "Tab fills in the best match. ↑↓ chooses another one.", "Only names are shown here. No file is opened before the last step."]
FOOT, TYPING = "Enter open   Space select   type go when done   ? help", "Tab fill in   ↑↓ choose   Enter go   Esc clear"
COUNT, DAY = 9, 13                                            # how wide the columns are


def run(home=None, start="", inp=None, out=None, keep=None):
    """(paths, home?, what you took out), or None if you went back. start = a folder to begin in, for /ls notes. keep = a dict that remembers what you selected"""
    keep = {} if keep is None else keep
    b = keep.setdefault("browser", Browser(home))
    b.note = ""
    b.do("cd " + start.strip()) if start.strip() else b.start_at()
    while True:                                               # ? shows the help, and you come back where you were
        got = _screen(b, inp, out)
        if got != "help":
            return got
        import M2_screen
        M2_screen.page(HELP, STEPS, 0, inp=inp, out=out)


def _screen(b, inp, out):
    from prompt_toolkit.buffer import Buffer
    from prompt_toolkit.filters import Condition
    from prompt_toolkit.formatted_text import ANSI
    from prompt_toolkit.key_binding import KeyBindings
    from prompt_toolkit.layout import HSplit, Window
    from prompt_toolkit.layout.controls import BufferControl, FormattedTextControl
    from prompt_toolkit.layout.processors import AfterInput, BeforeInput

    import M2_screen as M
    from tui import keys, look
    kb, text = KeyBindings(), Buffer(multiline=False)
    pick_at, moved, seen = [0], [False], {}

    def found():
        key = (text.text, b.cwd, len(b.counts), len(b.files), len(b.folders))
        if seen.get("key") != key:                            # worked out once for every letter, also with thousands of files
            seen.update(key=key, got=b.matches(text.text) if text.text else [])
        return seen["got"]
    typing = Condition(lambda: bool(text.text))
    text.on_text_changed += lambda _: (pick_at.__setitem__(0, 0), moved.__setitem__(0, False))

    def put(line):
        text.text = line
        text.cursor_position = len(line)

    def fill(event):
        """Tab. With nothing typed of the next name, it waits: pressing Tab too often never takes you into a folder you didn't choose."""
        got = found()
        if got and (moved[0] or len(got) == 1 or text.text.rpartition("/")[2].rpartition(" ")[2] or " " not in text.text):
            put(got[pick_at[0]].fill)

    def finish(event):
        event.app.exit(result=b.result())

    @kb.add("enter")
    def _(event):
        if text.text.strip() == "?":
            event.app.exit(result="help")
            return
        b.note = ""
        if text.text.strip():
            line, done = b.enter_line(text.text, pick_at[0], moved[0])
            put(line)
        else:
            done = bool(b.rows) and b.open(b.rows[b.at])
        if done == "back":
            event.app.exit(result=None)
        elif done:
            finish(event)

    def move(by):
        def _(event):
            if text.text:
                if found():
                    pick_at[0], moved[0] = (pick_at[0] + by) % len(found()), True
            elif b.rows:
                b.note = ""
                b.at = (b.at + by) % len(b.rows) if abs(by) == 1 else max(0, min(len(b.rows) - 1, b.at + by))
        return _
    for key, by in (("up", -1), ("down", 1), ("pageup", -10), ("pagedown", 10)):
        kb.add(key)(move(by))
    kb.add("tab")(fill)
    kb.add("right", filter=typing & Condition(lambda: text.cursor_position == len(text.text)))(fill)

    def when_empty(key, do):
        """One key does this, as long as you aren't typing."""
        @kb.add(key, filter=~typing)
        def _(event):
            b.note = ""
            do(event)
    row = lambda: b.rows[b.at] if b.rows else None
    when_empty("right", lambda e: row() and row().kind == "dir" and b.view != "picked" and b.open(row()))
    when_empty("left", lambda e: b.up())
    when_empty("space", lambda e: row() and b.toggle(row()))
    when_empty("a", lambda e: b.whole())
    when_empty("h", lambda e: b.right_here())
    when_empty("?", lambda e: e.app.exit(result="help"))

    @kb.add("escape", eager=True)
    @kb.add("c-c", eager=True)
    def _(event):
        put("") if text.text else event.app.exit(result=None)
    kb.add("c-d", eager=True)(lambda event: event.app.exit(result=None))

    def columns(name, count, day):
        return M.cell(name, M.width() - COUNT - DAY - 5) + M.cell(count, COUNT, True) + M.cell(day, DAY, True)

    def shown(r, on):
        name = f"{b.tick(r)} {r.name}" + ("/" if r.kind == "dir" and not r.name.endswith("/") or r.kind == "shut" and r.info in ("never opened", "programs") else "")
        count = b.counted(r.path).split(" ")[0] if r.kind == "dir" else ""
        if r.kind == "shut":
            return "   " + look.soft(columns(name, "", "locked"))
        full = columns(name, count, r.info if r.kind == "file" else "")
        return " " + look.hot("> " + full) if on else "   " + full

    def high():
        return max(6, min(M.HIGH, app.output.get_size().rows - 12)) if app else M.HIGH

    def upper():
        options, n, high_ = found(), len(b.selected()), high()
        where = b.short(b.cwd) + {"find": "   found", "picked": "   selected"}.get(b.view, "")
        room = M.width() - 18
        path = where if look.size(where) <= room else "…" + where[-(room - 1):]
        body = [" " + look.tint("\033[1m", M.cell(path, room)) + look.soft(M.cell(f"{n:,} selected", 15, True))]
        if text.text and options:
            m = options[pick_at[0]]
            first = max(0, min(pick_at[0] - (high_ - 2) // 2, len(options) - (high_ - 2)))
            body.append(look.soft("   " + columns("    MATCHES", "FILES", "CHANGED")))
            for k, o in list(enumerate(options))[first:first + high_ - 2]:
                isdir = o.name.endswith("/")
                full = columns("    " + o.name, o.info.split(" ")[0] if isdir else "", o.info if not isdir and any(c.isdigit() for c in o.info) else "")
                body.append(" " + look.hot("> " + full) if k == pick_at[0] else "   " + full)
            info = m.name + (f" · {m.info}" if m.info else "")
        else:
            first = max(0, min(b.at - (high_ - 2) // 2, len(b.rows) - (high_ - 2)))
            body.append(look.soft("   " + columns("    NAME", "FILES", "CHANGED")))
            body += [shown(r, k == b.at and not text.text) for k, r in list(enumerate(b.rows))[first:first + high_ - 2]]
            if not any(r.kind in ("dir", "file", "shut") for r in b.rows):
                body.append(look.soft("       no .md, .txt or .csv in here"))
            info = b.about(b.rows[b.at]) if b.rows and not text.text else ""
        more = len(b.rows if not (text.text and options) else options)
        return ANSI(M.frame(M.crumbs(STEPS, 0, f"{more:,} here" if more > high_ - 2 else ""), body, b.note or look.soft(info), "", high_, 2, True)[0])
    lower = lambda: ANSI(" " + look.soft(TYPING if text.text else FOOT))
    grey = lambda: ANSI(look.soft(found()[pick_at[0]].grey) if found() and text.cursor_position == len(text.text) else "")
    box = lambda f: Window(FormattedTextControl(f, show_cursor=False), dont_extend_height=True)
    app = None
    body = HSplit([box(upper), Window(BufferControl(buffer=text, input_processors=[BeforeInput(lambda: ANSI(" " + look.hot("$") + " ")), AfterInput(grey)]), height=1), box(lower)])
    app = keys.Box([], inp, out)._app(body, kb)
    closed = threading.Event()

    def counting():
        """The number of files behind every folder. In the background, so you never wait for it."""
        while not closed.is_set():
            todo = next((r.path for r in list(b.rows) if r.kind == "dir" and r.path not in b.counts and Path(r.path).name not in W1_files.SKIP), None)
            if todo is None:
                closed.wait(0.2)
                continue
            b.count(todo)
            app.invalidate()
    threading.Thread(target=counting, daemon=True).start()
    try:
        return app.run()
    finally:
        closed.set()
