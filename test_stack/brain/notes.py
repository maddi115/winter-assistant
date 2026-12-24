"""Reads your .txt and .md notes and cuts them into short pieces. Your files are only read, never changed."""
import hashlib
import os
import re
from pathlib import Path

MAX_WORDS = 80
MAX_BYTES = 2_000_000
BLOB = 4000                         # characters. 80 real words never get this long, so it's data or code, and that's left out
READS = 2000                        # characters of one piece that go through the model
PRIVATE = "private"                 # a folder with this in its name is never opened
SKIP_DIRS = {"node_modules", "venv", "env", "__pycache__", "dist", "build", "site-packages"}
# looks like a password, key, card or ID number -> that piece is left out completely
SECRET = re.compile(r"\bsk-[\w-]{16,}|\bgh[pousr]_\w{20,}|\bAKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY|"
                    r"\b(?:\d[ -]?){12,18}\d\b|\b[0-9a-fA-F]{32,}\b|\bpass(?:word|wd|code)?s?\b\s*(?:is\b|[:=])|"
                    r"\bapi[_ -]?keys?\b|\bsecrets?\b\s*[:=]|\btokens?\b\s*[:=]|\b\d{3}-\d{2}-\d{4}\b|\bpin\b\s*[:=]", re.I)


def find_files(paths):
    return [f for f, _, _ in listed(paths)]


def listed(paths):
    """[(note, size, date)]. It asks the disk for every file only once, because a Windows drive is slow to answer from Ubuntu."""
    out = {}
    for p in paths:
        p = Path(p).expanduser()
        if not p.exists():
            raise SystemExit(f"❌ Not found: {p}")
        p = p.resolve()
        if any(PRIVATE in x.lower() for x in p.parts):
            raise SystemExit(f"🛑 I don't open private folders: {p}")
        if p.is_file():
            s = p.stat()
            found = [(p, s.st_size, s.st_mtime_ns)]
        else:
            found = walk(p)
        out.update((f, (f, size, when)) for f, size, when in found if f.suffix.lower() in (".txt", ".md") and size <= MAX_BYTES)
    return list(out.values())


def walk(folder):
    """Every file in there. Private and hidden folders aren't even looked into, and a shortcut to one isn't followed."""
    try:
        here = sorted(os.scandir(folder), key=lambda x: x.name)
    except OSError:                                          # it can't be opened, or it was just moved
        return
    for x in here:
        if x.name.startswith(".") or PRIVATE in x.name.lower():
            continue
        try:
            if x.is_dir(follow_symlinks=False):
                if x.name not in SKIP_DIRS:
                    yield from walk(x.path)
            elif x.is_file():
                f = Path(x.path).resolve() if x.is_symlink() else Path(x.path)
                if not any(PRIVATE in part.lower() for part in f.parts):
                    s = x.stat()
                    yield f, s.st_size, s.st_mtime_ns
        except OSError:
            continue


def stamp(paths):
    """Changes when a note is added, changed, renamed, moved or gone. It only looks at names, sizes and dates, so it's fast."""
    h = hashlib.sha1()
    for f, size, when in listed(paths):
        h.update(f"{f}|{size}|{when}\n".encode("utf-8", "replace"))
    return h.hexdigest()


def read_lines(path):
    raw = Path(path).read_bytes()
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):           # Notepad's "Unicode"
        text = raw.decode("utf-16", "replace")
    else:
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw.decode("cp1252", "replace")
    return text.replace("\r\n", "\n").replace("\r", "\n").split("\n")


def is_heading(block):
    if len(block) != 1:
        return False
    line = block[0].strip()
    return line.startswith("#") or (len(line.split()) <= 7 and not re.search(r"[.!?,;]$", line))


def pieces(lines):
    """[{text, first, last, heading}] - text is exactly what's in the file, line numbers match your editor."""
    blocks, cur, start = [], [], 0
    for n, line in enumerate(lines + [""], 1):
        if line.strip():
            if not cur:
                start = n
            cur.append(line.rstrip())
        elif cur:
            blocks.append((start, cur))
            cur = []
    out, heading, waiting = [], "", None      # waiting = a short line that might be a heading

    def add(first, chunk, last=None):
        text = "\n".join(chunk).strip()
        if len(text.split()) >= 2 and len(text) <= BLOB:
            out.append({"text": text, "first": first, "last": last or first + len(chunk) - 1, "heading": heading})

    for start, block in blocks:
        if is_heading(block):
            if waiting:
                add(*waiting)                          # a short line with nothing under it is its own piece
            waiting = (start, block)
            continue
        if waiting:
            heading, waiting = waiting[1][0].strip().strip("#").strip().rstrip(":"), None
        chunk, first, words = [], start, 0
        for i, line in enumerate(block):
            n = len(line.split())
            if n > MAX_WORDS * 1.5:                     # one very long line: cut at sentences, same line number
                if chunk:
                    add(first, chunk)
                part = []
                for s in re.split(r"(?<=[.!?])\s+", line):
                    if part and len(" ".join(part + [s]).split()) > MAX_WORDS:
                        add(start + i, [" ".join(part)], start + i)
                        part = []
                    part.append(s)
                if part:
                    add(start + i, [" ".join(part)], start + i)
                chunk, first, words = [], start + i + 1, 0
                continue
            if chunk and words + n > MAX_WORDS:
                add(first, chunk)
                above = lead(chunk)
                if above:                                    # the rest of the list still belongs to "things i hate:"
                    heading = above
                chunk, first, words = [], start + i, 0
            chunk.append(line)
            words += n
        if chunk:
            add(first, chunk)
    if waiting:
        add(*waiting)
    return out


# ---------- what can be quoted from a piece ----------
ITEM = re.compile(r"^\s*(?:[-*•→>☐☑✅❌]|\[.?\]|\d{1,3}[.)])\s*")
MARK = re.compile(r"^\s*(?:(?:[-*•→>☐☑✅❌]|\[.?\]|\d{1,3}[.)]|#+)\s*)+")


def sentences(text):
    """[(sentence, the "things i hate:" line above it or "")]. A line that goes on under itself is put back together first."""
    joined = []
    for line in text.split("\n"):
        if not line.strip():
            continue
        before = joined[-1] if joined else ""
        goes_on = before and not ITEM.match(line) and len(before.split("\n")[-1]) >= 45 and not re.search(r"[.!?:;]$", before.rstrip())
        if goes_on:
            joined[-1] += "\n" + line
        else:
            joined.append(line)
    out, above = [], ""
    for line in joined:
        plain = MARK.sub("", " ".join(line.split())).strip()
        if plain.endswith(":"):
            above = plain.rstrip(":").strip()
            continue
        out += [(s, above) for s in re.split(r"(?<=[.!?])\s+", plain) if s.strip()]
    return out


def lead(lines):
    """The last "things i hate:" line in here, if a list hangs under it."""
    return next((MARK.sub("", x).strip().rstrip(":").strip() for x in reversed(lines) if x.strip().endswith(":")), "")


def cut(path):
    """The pieces of one note. In facts.txt every line is its own piece, so one private line doesn't take the others with it."""
    lines = read_lines(path)
    if Path(path).stem.lower() != "facts":
        return pieces(lines)
    return [{"text": x.strip(), "first": n, "last": n, "heading": ""} for n, x in enumerate(lines, 1) if len(x.split()) >= 2 and len(x) <= BLOB]


def search_text(piece, file):
    """What the piece is searched by: file name + heading + words. What you SEE is only the words."""
    head = " · ".join(x for x in (Path(file).stem, piece["heading"]) if x)
    return f"{head}\n{piece['text']}"
