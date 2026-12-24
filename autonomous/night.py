#!/usr/bin/env python
"""Autonomous mode. She goes on by herself in this window: first the truth test, then her own jobs.

  python autonomous/night.py          (or type /auto in the chat, or just quit it)

Enter   = back to the chat          Ctrl+C = stop, she sleeps

This program only starts the others, one at a time, and stops them when you're back. Her jobs still run in their cage.
"""
import argparse
import ctypes
import hashlib
import json
import os
import select
import signal
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "decision-model-branch"))
from paths import ENGINE, HER_SPACE, ROOT, TEST, TRAILS       # first: it makes everything else findable

if str(HERE) not in sys.path:
    sys.path.append(str(HERE))
import A1_wake
import R6_ask
from stop import NIGHT, born, running
from toolbox import K6_pc
from tui import look

BACK, STOP = "back", "stop"                                 # what you did
FINISHED, PAUSED = 0, 3                                      # what truth-test/run.py --night ends with. Anything else is trouble
WAIT = 20                                                    # seconds a program gets to stop by itself


class Keys:
    """Notices Enter without showing what you type. Ctrl+C and stop.py end up here too."""
    def __init__(self):
        self.old, self.stopped, self.tty = None, False, sys.stdin.isatty()

    def __enter__(self):
        for s in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
            signal.signal(s, self._stop)
        if self.tty:
            import termios
            self.old = termios.tcgetattr(sys.stdin)
            new = termios.tcgetattr(sys.stdin)
            new[3] &= ~(termios.ECHO | termios.ICANON)
            termios.tcsetattr(sys.stdin, termios.TCSADRAIN, new)
            termios.tcflush(sys.stdin, termios.TCIFLUSH)
        return self

    def _stop(self, *_):
        self.stopped = True

    def __exit__(self, *_):
        if self.old is not None:
            import termios
            termios.tcsetattr(sys.stdin, termios.TCSAFLUSH, self.old)
        sys.stdout.write("\033[?25h" if self.tty else "")

    def look(self, seconds):
        """BACK, STOP or "" after at most this long."""
        end = time.time() + seconds
        while not self.stopped:
            left = end - time.time()
            if left <= 0:
                return ""
            if not self.tty:
                time.sleep(min(0.2, left))
            elif select.select([sys.stdin], [], [], min(0.2, left))[0]:
                got = os.read(sys.stdin.fileno(), 64)
                if not got:
                    return STOP
                if b"\r" in got or b"\n" in got:
                    return BACK
        return STOP


def dies_with_me():
    """If this window is closed, the program in it stops too."""
    ctypes.CDLL(None).prctl(1, signal.SIGINT)


def run(command, keys, came_back=lambda: False, wait=WAIT):
    """Runs one program until it's done or you're back. (BACK / STOP / "away" / "", what it ended with)"""
    p = subprocess.Popen(command, cwd=ROOT, stdin=subprocess.DEVNULL, start_new_session=True, preexec_fn=dies_with_me)
    why = ""
    while p.poll() is None and not why:
        why = keys.look(0.4) or ("away" if came_back() else "")
    if p.poll() is None:
        p.send_signal(signal.SIGINT)
        try:
            p.wait(wait)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()
    return why, p.returncode


# ---------------------------------------------------------------- is there something to test?
def mark():
    """Changes when the engine, the test or your messages change. Then an old result says nothing anymore."""
    h = hashlib.sha1()
    files = [*ENGINE.glob("S*.py"), *(ENGINE / "healing").glob("H*.py"), ENGINE / "engine.py", ENGINE / "deeds.py", *(ENGINE / "judge").glob("J*.py"), *(ENGINE / "stack").glob("E*.py"), ENGINE / "picker" / "P5_both.py", *TEST.glob("R[1-4]_*.py"), *(ROOT / "test_stack" / "brain").glob("*.py")]
    for f in sorted(files):
        h.update(f.read_bytes())
    book = ROOT / "test_stack" / "brain_data" / "addresses.db"
    if book.exists():                                        # your messages count, your notes don't: the test isn't about those
        from test_stack.brain.callosum import AddressBook
        h.update(str(AddressBook(book).count()).encode())
    return h.hexdigest()[:16]


def test_due(results=R6_ask.RESULTS):
    d = R6_ask.read(results)
    return d is None or d.get("mark") != mark()


def say(text, sign="●"):
    print(look.answer(text, sign), flush=True)


def small(text):
    print(look.under(look.soft(text)), flush=True)


def read_notes(keys):
    """New or changed notes are read first, so the rest of the night knows them. "" = go on, or BACK / STOP."""
    from test_stack.setup_brain import notes_changed
    try:
        if not notes_changed():
            return ""
    except Exception:                                        # the folder is busy or gone. That's no reason to stop
        return ""
    say("Your notes changed, so I read the new ones first.")
    why, code = run([sys.executable, str(ROOT / "test_stack" / "setup_brain.py"), "--only-notes"], keys)
    if code and why not in (BACK, STOP):
        small("That didn't work. The notes from before are still there.")
    return why


def homework(keys):
    """Questions that went wrong, tried again. "" = go on, or BACK / STOP."""
    from homework import todo
    try:
        n = len(todo()[0])
    except Exception:                                        # no homework is no reason to stop the night
        return ""
    g = K6_pc.gpu()
    if not n or (g and g["busy"] >= A1_wake.BUSY):
        return ""
    say(f"Homework: {n} question{'s' if n > 1 else ''} that went wrong before.")
    since = time.time()
    why, code = run([sys.executable, str(HERE / "homework.py")], keys, lambda: A1_wake.last_message(TRAILS) < time.time() - since)
    from learning.L3_homework import read
    last = read(HER_SPACE)["last"]
    if code and why == "":
        small("That didn't work now. She tries it another night.")
    elif last and last["time"] >= time.strftime("%Y-%m-%d %H:%M", time.localtime(since)):
        small(f"Tried {last['tried']}, found {last['found']}." + (" She asks you if they're right." if last["found"] else "") + (" The rest comes later." if why else ""))
    return why


def night(keys):
    """BACK or STOP"""
    what = read_notes(keys)
    if what in (BACK, STOP):
        return what
    since, tries = time.time(), 0
    away = lambda: A1_wake.last_message(TRAILS) < time.time() - since          # you typed something in another window
    while test_due() and tries < 2:
        g = K6_pc.gpu()
        if g and g["busy"] >= A1_wake.BUSY:
            what = keys.look(30)                             # a game. Try again in a bit
            if what:
                return what
            continue
        say("First, the truth test: main.py against start.py.")
        small("It pauses when you're back, and goes on from there next time.")
        since = time.time()
        why, code = run([sys.executable, str(TEST / "run.py"), "--night", mark()], keys, away)
        if why in (BACK, STOP):
            small("Paused. What's done is saved.")
            return why
        if why == "away" or code == PAUSED:
            small("Paused, because you're busy in another window.")
            while A1_wake.last_message(TRAILS) < A1_wake.AWAY:
                what = keys.look(20)
                if what:
                    return what
            since = time.time()
            continue
        if code == FINISHED or not test_due():               # not due anymore = the score is saved, even if something broke after that
            d = R6_ask.read()
            if d:
                small(f"Done: {R6_ask.START} {d['scores'][0]} right, {R6_ask.MAIN} {d['scores'][1]}, of {d['scores'][2]} questions." + (" She has a question for you about it." if d["ask"] else ""))
            if code != FINISHED:
                small("Something broke after that, but the score is saved. Paste the lines above to Claude.")
            break
        tries += 1
        small("The test couldn't run now, so she goes on with her own jobs." if tries > 1 else "That didn't work. One more try.")
    what = homework(keys)
    if what in (BACK, STOP):
        return what
    say("Now her own time.")
    why, code = run([sys.executable, str(HERE / "start.py"), "--night"], keys)
    if why:
        return why
    return STOP if code == 0 else keys_only(keys, "Something went wrong there. Press Enter to go back to the chat.")


def keys_only(keys, text):
    say(text, "✗")
    while True:
        what = keys.look(3600)
        if what:
            return what


def main():
    ap = argparse.ArgumentParser(description="Autonomous mode")
    ap.add_argument("--chat", default="new", help="the chat to go back to")
    args = ap.parse_args()
    HER_SPACE.mkdir(parents=True, exist_ok=True)
    if running(HER_SPACE) or running(HER_SPACE, NIGHT):
        sys.exit("She's already on her own time in another window.")
    mine = HER_SPACE / NIGHT
    mine.write_text(json.dumps({"pid": os.getpid(), "born": born(os.getpid())}))
    print("\n" + look.box([look.hot("autonomous mode"), look.soft("She goes on by herself now. Leave this window open."), "",
                           look.soft("Enter  back to the chat        Ctrl+C  stop, she sleeps")]) + "\n", flush=True)
    try:
        with Keys() as keys:
            what = night(keys)
    finally:
        mine.unlink(missing_ok=True)
    if what == BACK:
        print()
        sys.stdout.flush()
        os.execv(sys.executable, [sys.executable, str(ENGINE / "start.py"), "--back", args.chat])
    say("She's asleep. What she did is on the morning page when you open her.")


if __name__ == "__main__":
    main()
