"""W10 - the lock. She can look at your files, but Linux itself stops her from changing, moving or deleting them.

The part that reads your files is its own program (worker.py). Before it opens anything it locks itself with Landlock, which is
built into Linux. From then on it can only write in what_I_learned/ and storm_data/. It can't undo that, not even by mistake.
No lock = no reading.
"""
import ctypes
import os
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
LIMIT_WORDS = "$0.50 a day"                                    # the same limit as for the pickers (P1_choose.LIMIT), counted together

WRITE, TRUNCATE = 1 << 1, 1 << 14
FIRST = sum(1 << n for n in (1, 4, 5, 6, 7, 8, 9, 10, 11, 12))  # write, remove a folder or a file, and make anything new


class NoLock(RuntimeError):
    """Linux can't lock this program, so it may not read anything."""


class Place:
    """Where she keeps her own things. Tests use another folder."""
    def __init__(self, base=None):
        self.base = Path(base or HERE).resolve()
        self.learned, self.data = self.base / "what_I_learned", self.base / "storm_data"
        self.db, self.saw, self.off = self.data / "storm.db", self.data / "what_minimax_saw.log", self.data / "OFF"

    def make(self):
        self.learned.mkdir(parents=True, exist_ok=True)
        self.data.mkdir(parents=True, exist_ok=True)
        return self

    def mine(self, path):
        """The path, if it's in one of her two folders."""
        p = Path(path).resolve()
        if not any(p == d or d in p.parents for d in (self.learned, self.data)):
            raise PermissionError(f"she only writes in {self.learned.name} and {self.data.name}, not in {p}")
        return p

    def write(self, path, text):
        """A whole file at once, so a half-written one never stays behind."""
        p = self.mine(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        new = p.with_name("." + p.name + ".new")
        new.write_text(text, encoding="utf-8")
        os.replace(new, p)
        return p


# ---------------------------------------------------------------- the lock
class _Rules(ctypes.Structure):
    _fields_ = [("fs", ctypes.c_uint64)]


class _Beneath(ctypes.Structure):
    _pack_ = 1
    _fields_ = [("allowed", ctypes.c_uint64), ("fd", ctypes.c_int32)]


def _call(number, *a):
    libc = ctypes.CDLL(None, use_errno=True)
    libc.syscall.restype = ctypes.c_long
    got = libc.syscall(ctypes.c_long(number), *a)
    if got < 0:
        raise NoLock(os.strerror(ctypes.get_errno()))
    return got


def version():
    """Which Landlock this Linux has. 0 = none."""
    try:
        return _call(444, None, ctypes.c_size_t(0), ctypes.c_uint32(1))
    except (NoLock, OSError, AttributeError):
        return 0


def lock(folders):
    """From now on this program, and everything it starts, can only write inside these folders. Call it before anything else starts."""
    v = version()
    if v < 3:                                                 # before 3 a file could still be emptied
        raise NoLock("this Linux has no Landlock, or an old one")
    rights = FIRST | (1 << 13) | TRUNCATE                     # 13 = moving something to another folder
    rules = _Rules(rights)
    ruleset = _call(444, ctypes.byref(rules), ctypes.c_size_t(ctypes.sizeof(rules)), ctypes.c_uint32(0))
    try:
        for path, allowed in [(f, rights) for f in folders] + [("/dev/null", WRITE | TRUNCATE)]:
            fd = os.open(path, os.O_PATH | os.O_CLOEXEC)
            try:
                _call(445, ctypes.c_int(ruleset), ctypes.c_int(1), ctypes.byref(_Beneath(allowed, fd)), ctypes.c_uint32(0))
            finally:
                os.close(fd)
        libc = ctypes.CDLL(None, use_errno=True)
        if libc.prctl(38, 1, 0, 0, 0):                        # no new rights later, also not through sudo
            raise NoLock("Linux said no")
        _call(446, ctypes.c_int(ruleset), ctypes.c_uint32(0))
    finally:
        os.close(ruleset)
    if not holds():
        raise NoLock("the lock was set, but writing still works")


def holds(where=None):
    """Proof: try to make a file outside her folders. True = Linux stopped it."""
    for folder in [where] if where else [str(ROOT), str(Path.home()), "/tmp"]:
        try:
            fd, name = tempfile.mkstemp(prefix=".lock-test-", dir=folder)
        except OSError:
            continue
        os.close(fd)
        os.unlink(name)                                       # it worked, so there's no lock. Only our own empty test file goes
        return False
    return True
