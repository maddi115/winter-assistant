"""A5 - her diary, and what she remembers about her own jobs. The only file here that writes, and only in her_space/."""
import json
import signal
from contextlib import contextmanager
from pathlib import Path

KEEP = 400                         # jobs she remembers


@contextmanager
def finish_writing():
    """Don't stop her in the middle of a line."""
    old = signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGUSR1, signal.SIGINT, signal.SIGTERM})
    try:
        yield
    finally:
        signal.pthread_sigmask(signal.SIG_SETMASK, old)


def load(space):
    try:
        d = json.loads((Path(space) / "state.json").read_text(encoding="utf-8"))
        return {"done": list(d.get("done", [])), "used": dict(d.get("used", {}))}
    except (OSError, ValueError, AttributeError):
        return {"done": [], "used": {}}


def _swap(path, text):
    new = path.with_suffix(".new")
    new.write_text(text, encoding="utf-8")
    new.replace(path)


def write(world, job, note, why, secs, trail):
    """Adds the note to diary.jsonl (for Winter) and diary.md (for you)."""
    space, now = Path(world.space), world.now()
    space.mkdir(parents=True, exist_ok=True)
    row = {"id": f"{now:%Y%m%d-%H%M%S}-{job.NAME}", "time": f"{now:%Y-%m-%d %H:%M}", "job": job.NAME, "why": why, "title": note.title,
           "lines": list(note.lines), "quotes": [list(q) for q in note.quotes], "question": note.question,
           "secs": round(secs, 1), "trail": trail} | ({"prompts": note.prompts} if note.prompts else {})
    with finish_writing():
        add(space, row)
        did(world, job, note.used)
    return row


def add(space, row):
    """One row in both diaries."""
    space = Path(space)
    space.mkdir(parents=True, exist_ok=True)
    with open(space / "diary.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
    with open(space / "diary.md", "a", encoding="utf-8") as f:
        f.write(f"\n## {row['time']}  {row['title']}\n\n" + "\n".join(f"- {x}" for x in row["lines"])
                + f"\n\n`{' → '.join(row['trail'])}` · {row['why']} · {row['secs']}s\n")
    if row.get("prompts"):                                   # also in a file you can open anywhere
        with open(space / "prompts.md", "a", encoding="utf-8") as f:
            f.write("".join(f"\n## {row['time']}  {p['title']}\n\n```\n{p['text']}\n```\n" for p in row["prompts"]))


def did(world, job, used=()):
    """Remember that this job was done, and what it used, so she never brings you the same thing twice."""
    s = world.state
    s.setdefault("done", []).append({"job": job.NAME, "time": f"{world.now():%Y-%m-%d %H:%M}"})
    s["done"] = s["done"][-KEEP:]
    mine = s.setdefault("used", {}).setdefault(job.NAME, [])
    mine += [u for u in used if u not in mine]
    Path(world.space).mkdir(parents=True, exist_ok=True)
    _swap(Path(world.space) / "state.json", json.dumps(s, ensure_ascii=False))
