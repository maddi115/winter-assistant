"""A3 - do the job, with a time limit. Stops in the middle if you start chatting, run stop.py, or time is up."""
import os
import signal
import threading
import time
from pathlib import Path

import A1_wake

LIMIT = 180                        # seconds for one job
STOP = "STOP"


class Interrupted(BaseException):
    """Not an Exception on purpose: no "except Exception" in the middle of a job can swallow it."""


class Watch:
    """Looks around every half second while she works."""
    def __init__(self, world, limit=LIMIT, every=0.5):
        self.world, self.limit, self.every, self.why = world, limit, every, ""
        self.over = threading.Event()

    def reason(self, started):
        if (Path(self.world.space) / STOP).exists():
            return "stop"
        if A1_wake.last_message(self.world.trails) < time.time() - started:
            return "you came back"
        if time.time() - started > self.limit:
            return f"it took longer than {self.limit} seconds"
        return ""

    def _look(self, started):
        while not self.over.wait(self.every):
            self.why = self.reason(started)
            if self.why:
                if not self.over.is_set():
                    os.kill(os.getpid(), signal.SIGUSR1)       # also wakes her up while she's waiting for Qwen
                return

    def __enter__(self):
        def ring(*_):
            if not self.over.is_set():
                self.over.set()
                raise Interrupted(self.why)
        self.old = signal.signal(signal.SIGUSR1, ring)
        self.thread = threading.Thread(target=self._look, args=(time.time(),), daemon=True)
        self.thread.start()
        return self

    def __exit__(self, *_):
        self.over.set()
        self.thread.join()
        signal.signal(signal.SIGUSR1, self.old)
        return False


def do(world, job, found, limit=LIMIT, every=0.5):
    """(note or None, why it stopped or '')"""
    try:
        with Watch(world, limit, every):
            return job.do(world, found), ""
    except Interrupted as e:
        return None, str(e)
