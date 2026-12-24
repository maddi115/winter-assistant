"""Motor cortex: shows the answer, and opens an address."""
import re
from datetime import datetime, timezone
from pathlib import Path

from core import colors
from test_stack.brain import callosum
from test_stack.brain.hippocampus import moment
from test_stack.progress import pink_at

WIDTH = 100


def pink(text: str) -> str:
    """Same pink dither as the progress bar."""
    if not colors.ENABLED:
        return text
    n, out = max(1, len(text) - 1), []
    for x, ch in enumerate(text):
        c = pink_at(0.25 + 0.4 * x / n, x, 0)
        out.append(f"\033[48;2;{c[0]};{c[1]};{c[2]}m\033[1;38;2;255;245;250m{ch}")
    return "".join(out) + colors.RESET


def short(text, n=WIDTH):
    text = " ".join(str(text).split())
    return text if len(text) <= n else text[:n - 3] + "..."


def said(text):
    """Your words, without the @name of who you were talking to. (read shows the line exactly as it is)"""
    return re.sub(r"[\"']?@\w+[\s,:]*", " ", text).strip(" \"'") or text


def day(secs):
    return datetime.fromtimestamp(secs, tz=timezone.utc).strftime("%Y-%m-%d") if secs and secs > 0 else ""


def where(book, addr):
    e = book.look_up(addr) if addr else None
    if not e or not e["file"]:
        return "file not known"
    lines = f"line {e['first']}" if e["first"] == e["last"] else f"lines {e['first']}-{e['last']}"
    return f"{Path(e['file']).name} {lines}"


def show(t, h, book):
    """The brain's block, under Winter's answer."""
    head = f"\n🧠 {pink(' brain ')} " + colors.dim(f"{t.path or 'stopped'} path · {t.secs:.1f}s"
                                                  + (f" · about {t.tokens} tokens" if t.tokens else " · no LLM"))
    out = [head]
    if t.summary:
        out.append("   ✨ " + colors.rainbow(t.summary))
    for n, hit in enumerate(t.shown, 1):
        x = h.items[hit.item]
        out.append(f"   [{n}] {pink(' ' + (hit.addr or 'no address') + ' ')} {colors.green(short(said(x['text'])))}")
        bits = [where(book, hit.addr), day(x["secs"]), "found by " + " + ".join(hit.found)]
        if hit.judged is not None:
            bits.append(f"match {hit.judged:.2f}")
        if hit.why:
            bits.append(hit.why)
        out.append("       " + colors.dim(" · ".join(b for b in bits if b)))
    for a, b in t.opposite:
        out.append(colors.dim(f"   ⚡ you said opposite things: {a} and {b}"))
    if not t.shown and not t.private:
        out.append("   " + colors.dim("nothing found"))
    for f in t.flags:
        out.append("   " + colors.dim("· " + f))
    if t.shown and t.shown[0].addr:
        out.append("   " + colors.dim(f"type: read {t.shown[0].addr}"))
    return "\n".join(out)


def read(addr, book, h, private=None):
    """Open one address: the real words from the real file, and what was around them."""
    p = callosum.parse(addr)
    if not p:
        return "That's not an address. They look like 0x01:1A2F"
    addr = callosum.name(*p)
    e = book.look_up(addr)
    if not e:
        return f"Nothing lives at {addr}"
    i = h.by_addr.get(addr)
    if i is None and e["message"] is not None:
        i = h.by_id.get(e["message"])
    text, problem = book.words_at(addr)
    if private and private((text or "") + " " + (h.items[i]["text"] if i is not None else "")):
        return f"{addr} is private"
    out = [f"\n📍 {pink(' ' + addr + ' ')} {colors.dim(where(book, addr))}"]
    if e["file"]:
        out.append(colors.dim(f"   {e['file']}"))
    if text is None and i is None:
        return "\n".join(out + [f"   can't open it: {problem}"])
    x = h.items[i] if i is not None else None
    before, after = [], []
    if x and x["kind"] == "message":
        b, a = moment(h.store, x["row"], 3, 3)
        before, after = b, a
        if x["secs"] > 0:
            out.append(colors.dim("   " + h.store.rows[x["row"]].get("ts", "")))
    elif x:
        for j, box in ((i - 1, before), (i + 1, after)):
            if 0 <= j < len(h.items) and h.items[j]["kind"] == "note" and h.items[j]["addr"].split(":")[0] == addr.split(":")[0]:
                box.append(h.items[j]["text"])
    out += [colors.dim("     " + short(b)) for b in before]
    out += [("   → " if n == 0 else "     ") + colors.green(line) for n, line in enumerate((text or x["text"]).split("\n"))]
    out += [colors.dim("     " + short(a)) for a in after]
    out.append(colors.dim("   ✓ matches the real file" if text is not None else f"   ! from the database: {problem}"))
    return "\n".join(out)
