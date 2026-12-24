"""Reads your .txt and .md notes and cuts them into short pieces. Your files are only read, never changed."""
import re
from pathlib import Path

MAX_WORDS = 80
MAX_BYTES = 2_000_000
SKIP_DIRS = {"node_modules", "venv", "env", "__pycache__", "dist", "build", "site-packages"}
# looks like a password, key, card or ID number -> that piece is left out completely
SECRET = re.compile(r"\bsk-[\w-]{16,}|\bgh[pousr]_\w{20,}|\bAKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY|"
                    r"\b(?:\d[ -]?){12,18}\d\b|\b[0-9a-fA-F]{32,}\b|\bpass(?:word|wd|code)?s?\b\s*(?:is\b|[:=])|"
                    r"\bapi[_ -]?keys?\b|\bsecrets?\b\s*[:=]|\btokens?\b\s*[:=]|\b\d{3}-\d{2}-\d{4}\b|\bpin\b\s*[:=]", re.I)


def find_files(paths):
    out = []
    for p in paths:
        p = Path(p).expanduser()
        if not p.exists():
            raise SystemExit(f"❌ Not found: {p}")
        found = [p] if p.is_file() else sorted(p.rglob("*"))
        for f in found:
            rel = f.relative_to(p).parts if f != p else ()
            if any(x in SKIP_DIRS or x.startswith(".") for x in rel):
                continue
            if f.is_file() and f.suffix.lower() in (".txt", ".md") and f.stat().st_size <= MAX_BYTES:
                out.append(f.resolve())
    return list(dict.fromkeys(out))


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
        if len(text.split()) >= 2:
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
                chunk, first, words = [], start + i, 0
            chunk.append(line)
            words += n
        if chunk:
            add(first, chunk)
    if waiting:
        add(*waiting)
    return out


def search_text(piece, file):
    """What the piece is searched by: file name + heading + words. What you SEE is only the words."""
    head = " · ".join(x for x in (Path(file).stem, piece["heading"]) if x)
    return f"{head}\n{piece['text']}"
