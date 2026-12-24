"""A1 - is this a good time? She only works when you're away and the PC is free. Rules only."""
import os
import re
import time
from pathlib import Path

import trail
from paths import ROOT
from toolbox import K6_pc

AWAY = 10 * 60                     # seconds without a message from you
BUSY = 50                          # % the graphics card may be used by something else, like a game
ROOM = 6500                        # MB Qwen needs, if he isn't loaded yet
PROGRAMS = ("main.py", "winter.py", "chat.py", "test_brain.py", "test_joined.py", "test_dory.py", "test_code.py", "test_answers.py",
            "setup_brain.py", "llama-server", "score_coding.py", "score_chat.py", "run.py", "homework.py")


def last_message(trails):
    """Seconds since you typed something to Winter, or a very big number."""
    try:
        return max(0, time.time() - (Path(trails) / trail.ACTIVE).stat().st_mtime)
    except OSError:
        return 1e9


def other_programs(proc="/proc", more=()):
    """Other Winter programs that are open right now. (Her new chat isn't one of them: that one says when you type.)
    more = names that also count, shown with their folder. The truth test needs the graphics card for itself, so there her chat does count."""
    found = []
    for p in Path(proc).glob("[0-9]*/cmdline"):
        if p.parent.name == str(os.getpid()):
            continue
        try:
            parts = p.read_bytes().decode(errors="replace").split("\0")
        except OSError:
            continue
        names = [Path(x).name for x in parts[:3] if x]
        if names and names[0] == "llama-server":
            if not from_ollama(p.parent, parts[0]):          # Ollama's own one is Qwen himself
                found.append(names[0])
        elif names and names[0].startswith("python") and ours(p.parent, parts[1:3]):
            found += [n for n in names if n in PROGRAMS]
            found += ["/".join(Path(x).parts[-2:]) for x in parts[1:3] if x and Path(x).name in more and Path(x).name not in PROGRAMS]
    return sorted(set(found))


def from_ollama(process, program):
    """Newer Ollama versions run Qwen in a program that's called llama-server too, just like Dory's."""
    if "ollama" in program.lower():
        return True
    try:
        parent = re.search(r"^PPid:\s*(\d+)", (process / "status").read_text(), re.M)[1]
        return "ollama" in (process.parent / parent / "cmdline").read_bytes().decode(errors="replace").lower()
    except (OSError, TypeError):
        return False


def ours(process, args):
    """Is this one from the winter-assistant folder? You can have a main.py in other projects too."""
    try:
        here = os.path.realpath(process / "cwd")
    except OSError:
        return False
    return any(os.path.realpath(os.path.join(here, a)).startswith(str(ROOT.resolve()) + os.sep) for a in args if a)


def qwen_loaded(llm):
    try:
        return any(str(getattr(m, "model", "")) == llm.model_name for m in llm.client.ps().models)
    except Exception:
        return False


def ready(world, gpu=K6_pc.gpu, programs=other_programs, left=False, started=time.time()):
    """(True, why) or (False, why). left = you just left the chat yourself, so only what you typed after that counts."""
    quiet = last_message(world.trails)
    if quiet < AWAY and not (left and quiet > time.time() - started):
        return False, f"you were talking to her {int(quiet // 60)} minutes ago"
    open_ = programs()
    if open_:
        return False, f"{open_[0]} is running"
    g = gpu()
    if g and world.llm is not None:
        if g["busy"] >= BUSY:
            return False, f"the graphics card is {g['busy']}% busy"
        if not qwen_loaded(world.llm) and g["total"] - g["used"] < ROOM:
            return False, "the graphics card is too full for Qwen"
    return True, "you're away and the PC is free"
