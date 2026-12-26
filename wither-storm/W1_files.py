"""W1 - the files you pointed at: one file, a folder, or your home folder. Only .md, .txt and .csv, and only for reading.

look() finds the names. It opens nothing. read() opens them, and that only happens after you pressed go.
"""
import csv
import hashlib
import io
import os
import re
import shlex
import time
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import unquote, urlsplit

from test_stack.brain.notes import MARK, PRIVATE, SKIP_DIRS, read_lines

KINDS = (".md", ".txt", ".csv")
MAX_BYTES, MAX_FILES, MAX_ROWS = 2_000_000, 5_000, 500
SKIP = SKIP_DIRS | {"target", "vendor", "snap", "go", "miniconda3", "anaconda3", "lost+found"}
SECRET_NAME = re.compile(r"passw|secret|credential|\btokens?\b|api[_ -]?key|recovery[_ -]?code|seed[_ -]?phrase|\b2fa\b", re.I)
NOT_YOURS = re.compile(r"^(?:readme|license|licence|changelog|contributing|code_of_conduct|security|notice|requirements.*|cmakelists)(?:\.\w+)*$", re.I)
DAY = re.compile(r"(?<!\d)(20\d\d)[-_.]?(0[1-9]|1[0-2])[-_.]?(0[1-9]|[12]\d|3[01])(?!\d)")
LINK = re.compile(r"https?://\S+")


@dataclass(frozen=True)
class Line:
    """One line of yours, exactly how you wrote it. no = the line in the file (for a .csv: the row)."""
    file: str
    no: int
    text: str
    head: str = ""
    day: str = ""
    at: int = 0                                               # its place in the file, also counting lines that can't be used
    addr: str = ""                                            # Winter's address, for chat messages

    @property
    def key(self):
        return hashlib.sha1(f"{self.file}|{plain(self.text)}".encode()).hexdigest()[:16]

    @property
    def where(self):
        if is_chat(self.file):
            return f"your chat, {self.day}"
        return f"{Path(self.file).name}, {'row' if self.file.lower().endswith('.csv') else 'line'} {self.no}"


@dataclass
class Found:
    files: list = field(default_factory=list)                 # [(path, size, day)]
    skipped: dict = field(default_factory=dict)               # {why: how many}
    trouble: str = ""

    def skip(self, why):
        self.skipped[why] = self.skipped.get(why, 0) + 1

    def kinds(self):
        out = {k: 0 for k in KINDS}
        for f in (x[0] for x in self.files if not is_chat(x[0])):
            out[Path(f).suffix.lower()] += 1
        return out


def plain(text):
    return " ".join(re.findall(r"\w+", text.lower()))


def dropped(text):
    """The paths in what you dropped or pasted: "a file.md", 'a', a\\ b.md or file:///home/..."""
    text = text.strip()
    if not text:
        return []
    whole = Path(text.strip("\"'")).expanduser()
    if not text.startswith("file:") and whole.exists():
        return [str(whole)]
    try:
        parts = shlex.split(text)
    except ValueError:                                        # one ' in the name
        parts = [text]
    out = [unquote(urlsplit(p).path) if p.startswith("file:") else p for p in parts]
    return [str(Path(p).expanduser()) for p in out if p]


def closed(path):
    """Why this place is never opened, or "" """
    from W10_safety import ROOT
    p = Path(path)
    if any(PRIVATE in x.lower() for x in p.parts):
        return "private"
    if p == ROOT or ROOT in p.parents:
        return "Winter's own files"
    if any(x.startswith(".") for x in p.parts[1:]):
        return "hidden"
    if SECRET_NAME.search(p.name):
        return "looks like passwords"
    return ""


def look(paths, home=False, without=()):
    """The names of what she would read. Nothing is opened. home = you chose your whole home folder, so code projects are left out.
    without = files and folders you took off the list again. A file you chose yourself is always read, also a readme."""
    out, seen, without = Found(), set(), set(without)

    def one(path, stat, yours=False):
        f = Path(path).resolve()                              # a shortcut to a private folder is still private
        if f.suffix.lower() not in KINDS or f in seen or not yours and str(f) in without:
            return
        seen.add(f)
        why = closed(f) or ("too big" if stat.st_size > MAX_BYTES else "") or ("written by others (readme, license)" if not yours and NOT_YOURS.match(f.name) else "")
        if why:
            out.skip(why)
        elif len(out.files) >= MAX_FILES:
            out.skip(f"more than {MAX_FILES:,} files")
        else:
            out.files.append((str(f), stat.st_size, day_of(f, stat)))

    def walk(folder, whole, top=False):
        if str(folder) in without:
            return
        try:
            here = sorted(os.scandir(folder), key=lambda x: x.name)
        except OSError:
            out.skip("couldn't be opened")
            return
        names = {x.name for x in here}
        if whole and names & {".git", "package.json", "pyproject.toml", "Cargo.toml", "pyvenv.cfg"} and not top:
            out.skip("code projects")
            return
        for x in here:
            try:
                if x.is_dir(follow_symlinks=False):
                    why = "programs" if x.name in SKIP else closed(x.path)
                    if why:
                        out.skip(why)
                    else:
                        walk(x.path, whole)
                elif x.name.startswith("."):
                    continue
                elif x.is_file():
                    one(x.path, x.stat())
            except OSError:
                out.skip("couldn't be opened")
    for p in sorted(paths, key=lambda p: Path(p).expanduser().is_dir()):       # single files first, so they count as chosen by you
        p = Path(p).expanduser()
        if not p.exists():
            out.trouble = f"That isn't there: {p}"
            continue
        p = p.resolve()
        why = closed(p)
        if why:
            out.trouble = "I don't open private folders or files." if why == "private" else f"I don't open that one: {why}."
        elif p.is_dir():
            walk(p, home or p == Path.home(), True)
        elif p.suffix.lower() not in KINDS:
            out.trouble = f"I can only read .md, .txt and .csv, not {p.suffix or 'that'}."
        else:
            one(p, p.stat(), True)
            if not out.files:
                out.trouble = f"I can't use that one: {next(iter(out.skipped), 'nothing in it')}."
    return out


def day_of(path, stat):
    """The day in its name, or else the day the file was last changed."""
    m = DAY.search(Path(path).name)
    return f"{m[1]}-{m[2]}-{m[3]}" if m else time.strftime("%Y-%m-%d", time.localtime(stat.st_mtime))


@dataclass(frozen=True)
class Part:
    """Everything that's in a file, in order: also headings and short lines. This is what MiniMax gets to read."""
    at: int
    no: int
    text: str
    head: str
    fine: bool                                                # long enough to be used as proof
    addr: str = ""


# a copied ChatGPT page: everything is glued together on one line. "You said:" and "ChatGPT said:" are where it has to be cut
SAID = r"(?:You|ChatGPT|Claude|Gemini|Grok|Copilot) said:"
GLUE = re.compile(r"(?<=\S)\s*(?=\b" + SAID + r")|" + "|".join(rf"(?<={n} said:)\s*(?=\S)" for n in ("You", "ChatGPT", "Claude", "Gemini", "Grok", "Copilot")))
LABEL = re.compile(SAID + "$")
PAGE = re.compile(r"^(?:skip to content|chat history|new chat|chatgpt can make mistakes|search chats|log ?in|sign ?up)\b", re.I)


TOPICS = []                                                   # your private topics, once the reader has put them here. Empty = you let them in for your notes
GUARD = [None]                                                # F1_private.Guard when something may go online. Then every line has to be checked first
CHATS = [None]                                                # W3_chats.Chats, once the reader has put it here


def is_chat(path):
    return str(path).startswith("chat:")


def parts(path):
    """Every line of the file, or of one day of chatting. Nothing is left out here."""
    if is_chat(path):
        return CHATS[0].days.get(path, []) if CHATS[0] else []
    return list(_csv(path) if path.lower().endswith(".csv") else _text(path))


def allowed(path, part, topics=()):
    """Passwords and keys never. Private topics only if you turned that off in Settings (then topics is empty). In your chats private topics never go along."""
    from test_stack.brain.amygdala import private
    from W11_filter import secret
    name = "" if is_chat(path) else Path(path).stem
    topics = CHATS[0].topics if is_chat(path) and CHATS[0] else topics
    if secret(part.text) or private(f"{name} {part.head} {part.text}", topics):
        return False
    if GUARD[0] is None or not is_chat(path) and not topics:  # nothing goes online, or you let private topics in for your notes
        return True
    return not GUARD[0].stays(part.text)


def read(files, topics=()):
    """(every line that can be used, how many were left out)"""
    out, hidden = [], 0
    for path, _, day in files:
        try:
            for p in parts(path):
                if not allowed(path, p, topics):
                    hidden += 1
                elif p.fine:
                    out.append(Line(path, p.no, p.text, p.head, day, p.at, p.addr))
        except OSError:
            continue
    return out, hidden


def print_of(path):
    """Changes when the file changes."""
    if is_chat(path):
        return CHATS[0].print_of(path) if CHATS[0] else ""
    raw = Path(path).read_bytes()
    glued = b" said:" in raw and any(len([x for x in GLUE.split(t) if x.strip()]) > 1 for t in read_lines(path))
    return hashlib.sha1(raw).hexdigest() + "|cut" * glued     # these were read as one long line before v16, so they're read once more


def _text(path):
    head, at, code = "", 0, False
    for no, raw in enumerate(read_lines(path), 1):
        text = " ".join(MARK.sub("", raw).split())
        if raw.strip().startswith("```"):
            code = not code
            continue
        if not text:
            continue
        title = raw.lstrip().startswith("#") or (text.endswith(":") and len(text.split()) <= 8)
        for said in [x.strip() for x in GLUE.split(text) if x.strip()]:
            label = bool(LABEL.fullmatch(said))
            head = "" if label else text.rstrip(":") if title else head
            for piece in ([said] if len(said) <= 320 else re.split(r"(?<=[.!?])\s+", said)):
                at += 1
                yield Part(at, no, piece, "" if title or label else head, not title and not label and not code and not PAGE.match(piece) and usable(piece))


def twins(files):
    """{path: the first note with the same chat in it}. The same chat saved in two notes is one place, not two."""
    first, same, size, out = {}, {}, {}, {}
    for path, *_ in files:
        if is_chat(path):
            continue
        try:
            long = {plain(p.text) for p in parts(path) if len(p.text) >= 40}
        except OSError:
            continue
        size[path], same[path] = len(long), {}
        for t in long:
            if t in first:
                same[path][first[t]] = same[path].get(first[t], 0) + 1
            else:
                first[t] = path
    for path, hits in same.items():
        best = max(hits, key=lambda p: (hits[p], p), default=None)
        if best and hits[best] >= 5 and hits[best] >= 0.2 * min(size[path], size[best]):
            out[path] = out.get(best, best)
    return out


def _csv(path):
    """Every row with its column names, so "31" still says what it is."""
    text = "\n".join(read_lines(path))
    try:
        kind = csv.Sniffer().sniff(text[:4000], ",;\t|")
    except csv.Error:
        kind = csv.excel
    rows = csv.reader(io.StringIO(text), kind)
    try:
        names = next(rows, [])
        for no, row in enumerate(rows, 2):
            if no > MAX_ROWS + 1:
                break
            said = " · ".join(f"{n.strip()}: {v.strip()}" for n, v in zip(names, row) if v.strip())
            if said:
                yield Part(no - 1, no, " ".join(said.split())[:600], Path(path).stem, usable(said, 2))
    except csv.Error:                                         # a broken row: what came before it still counts
        return


def usable(text, least=4):
    """Real words, not code, a bare link or one long blob. least = how many real words. A row of a .csv is short, and mostly numbers."""
    bare = LINK.sub("", text)
    if len(text) > 600 or len(re.findall(r"[^\W\d_]{2,}", bare)) < least:
        return False
    return least < 4 or sum(c.isalpha() or c.isspace() for c in bare) >= 0.7 * len(bare)


def still_there(line):
    """The line number where this exact line is now, or 0. Notes change, and then it isn't proof anymore."""
    if not is_chat(line.file) and (closed(line.file) or not Path(line.file).is_file()):
        return 0
    try:
        at = [p.no for p in parts(line.file) if p.text == line.text]
    except OSError:
        return 0
    return line.no if line.no in at else at[0] if at else 0
