"""The path of every answer. One line per question, one file per day, only on this computer."""
import json
import time
from datetime import datetime

from paths import TRAILS, addresses

ACTIVE = "last_message"                            # touched when you type, so she knows not to start a job of her own
READ = "read.json"                                 # which of her diary notes you've seen and answered


def short(steps):
    """S2 → S3 → S4 → S2 → S3 → S4 is shown as (S2 S3 S4) ×2"""
    out, i = [], 0
    while i < len(steps):
        three = steps[i:i + 3]
        n = 1
        while three == ["S2", "S3", "S4"] and steps[i + 3 * n:i + 3 * n + 3] == three:
            n += 1
        if n > 1:
            out.append(f"(S2 S3 S4) ×{n}")
            i += 3 * n
        else:
            out.append(steps[i])
            i += 1
    return " → ".join(out)


def explain(steps):
    """Every step with its file and its job, for the word: trail"""
    book, out = addresses(), []
    for s in dict.fromkeys(steps):
        file, job = book.get(s, ("?", "?"))
        times = steps.count(s)
        out.append(f"   {s:3} {job}{f'  (×{times})' if times > 1 else ''}\n       {file}")
    return "\n".join(out)


def save(question, kind, steps, folder=TRAILS, **more):
    """Never stops an answer: if the disk is full, you still get your answer."""
    try:
        folder.mkdir(parents=True, exist_ok=True)
        row = {"time": datetime.now().strftime("%H:%M:%S"), "question": question, "kind": kind, "trail": steps, **more}
        with open(folder / f"{datetime.now():%Y-%m-%d}.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    except OSError:
        pass


def touch(folder=TRAILS):
    try:
        folder.mkdir(parents=True, exist_ok=True)
        (folder / ACTIVE).write_text(str(int(time.time())))
    except OSError:
        pass


def read(folder=TRAILS):
    try:
        d = json.loads((folder / READ).read_text(encoding="utf-8"))
        return {"seen": list(d.get("seen", [])), "asked": list(d.get("asked", [])), "answered": dict(d.get("answered", {}))}
    except (OSError, ValueError, AttributeError):
        return {"seen": [], "asked": [], "answered": {}}


def write_read(d, folder=TRAILS):
    try:
        folder.mkdir(parents=True, exist_ok=True)
        new = folder / (READ + ".new")
        new.write_text(json.dumps(d), encoding="utf-8")
        new.replace(folder / READ)
    except OSError:
        pass
