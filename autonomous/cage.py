"""The cage. Once it's closed, this program can only write inside her_space/. It can't be opened again.

It uses Python's audit hooks: Python calls this before it opens a file, deletes something, starts a program or connects
anywhere, and this says no. It isn't a rule she's asked to follow, the action really fails.

What it covers: everything Python does. What it can't see: code inside compiled libraries. That's why everything
is loaded before the cage closes, and why her jobs only read.
"""
import os
import sys
from pathlib import Path

WRITE = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_TRUNC
CHANGES = {"os.remove": 1, "os.rename": 2, "os.rmdir": 1, "os.mkdir": 1, "os.link": 2, "os.symlink": 2, "os.truncate": 1, "os.chmod": 1,
           "os.chown": 1, "os.utime": 1, "shutil.rmtree": 1, "shutil.move": 2, "shutil.copyfile": -1, "shutil.copymode": -1, "shutil.copytree": -1}
NEVER = {"os.system", "os.exec", "os.posix_spawn", "os.spawn", "os.fork", "os.forkpty", "pty.spawn", "os.startfile", "webbrowser.open",
         "ftplib.connect", "smtplib.connect", "imaplib.open", "poplib.connect", "telnetlib.Telnet.open"}
HOME = {"127.0.0.1", "::1", "localhost"}


class Blocked(PermissionError):
    """She tried something that isn't allowed."""


_state = {"space": None, "hosts": set(HOME), "programs": set(), "tried": []}


def _no(what):
    _state["tried"].append(what)
    raise Blocked(f"the cage stopped this: {what}")


def _inside(path):
    if isinstance(path, int):                              # already open
        return True
    p = os.path.realpath(os.fsdecode(path))
    space = _state["space"]
    return p == space or p.startswith(space + os.sep) or p in ("/dev/null", "/dev/tty")


def _hook(event, args):
    if _state["space"] is None:
        return
    if event == "open":
        path, mode, flags = args
        writes = any(c in mode for c in "wax+") if isinstance(mode, str) else bool((flags or 0) & WRITE)
        if writes and path is not None and not _inside(path):
            _no(f"write {os.fsdecode(path)}")
    elif event in CHANGES:
        n = CHANGES[event]
        for p in (args[1:2] if n < 0 else args[:n]):
            if not _inside(p):
                _no(f"{event} {p}")
    elif event == "subprocess.Popen":
        if os.path.realpath(str(args[0])) not in _state["programs"]:
            _no(f"start {args[0]}")
    elif event in ("socket.connect", "socket.sendto", "socket.bind"):
        where = args[1]
        host = where[0] if isinstance(where, tuple) else str(where)
        if str(host) not in _state["hosts"]:
            _no(f"connect to {host}")
    elif event == "socket.getaddrinfo":
        if args[0] is not None and os.fsdecode(args[0]) not in _state["hosts"]:
            _no(f"look up {os.fsdecode(args[0])}")
    elif event in NEVER:
        _no(event)


def close(space, hosts=(), programs=()):
    """From now on: write only in space, talk only to this PC (and hosts, for Ollama), start only these programs."""
    space = Path(space)
    space.mkdir(parents=True, exist_ok=True)
    sys.dont_write_bytecode = True
    if _state["space"] is not None:
        raise RuntimeError("the cage is already closed")
    _state["hosts"] |= {str(h) for h in hosts}
    _state["programs"] = {os.path.realpath(p) for p in programs if p}
    sys.addaudithook(_hook)
    _state["space"] = os.path.realpath(space)


def tried():
    """Everything the cage stopped."""
    return list(_state["tried"])
