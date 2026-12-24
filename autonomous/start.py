#!/usr/bin/env python
"""Winter's own time. She waits until you're away, picks one small job, checks it, writes it in her diary, and rests.

  python autonomous/start.py              keep going: a job every 20 minutes, 8 a day
  python autonomous/start.py --once       do one job right now, then stop

Stop her with Ctrl+C, or from another window:  python autonomous/stop.py
What she found is shown when you open her:     python decision-model-branch/start.py
"""
import argparse
import contextlib
import io
import json
import os
import socket
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import world as W                                          # first: it makes everything else findable

import A1_wake
import A2_choose
import A3_do
import A4_check
import A5_diary
import cage
import steplog
from core import colors
from pink import JOB, Pink
from tui import look
from tui.live import Live
from stop import born, running
from toolbox import K6_pc

RUNNING = "running.json"


def one_job(world, most=A2_choose.A_DAY, limit=A3_do.LIMIT, every=0.5, bar=None):
    """A2 to A5, once. Returns (what happened, her diary row or None)."""
    t0 = time.time()
    job, found, why = A2_choose.choose(world, most)
    if job is None:
        return why, None
    row_why = f"{job.NAME} · {why} · energy {A2_choose.energy(world.state, world.now(), most)}/{most}"
    with bar or Pink(JOB, live=False) as steps:
        steps.stage("choose", job.NAME)
        what, row = _steps(world, job, found, why, limit, every, steps, t0)
        steps.finish("" if row else what[:40], ok=bool(row))
    if row:
        row["how"] = row_why                                 # only for the screen, the diary has it already
    return what, row


def _steps(world, job, found, why, limit, every, bar, t0):
    bar.stage("do", job.NAME)
    try:
        note, stopped = A3_do.do(world, job, found, limit, every)
    except cage.Blocked as e:
        A5_diary.did(world, job)
        return f"🛑 {e}", None
    except Exception as e:
        A5_diary.did(world, job)                           # so a broken job doesn't come back every time
        return f"⚠️  {job.NAME} broke ({type(e).__name__}: {str(e)[:80]})", None
    if stopped:
        return stopped, None
    bar.stage("check", "every quote through the wheel")
    ok = A4_check.quotes(note, world.wheel)
    if ok is None:
        A5_diary.did(world, job, note.used)
        return "the wheel said NO MATCH, so it's not going in the diary", None
    bar.stage("diary", "writing it down")
    row = A5_diary.write(world, job, note, why, time.time() - t0, ["A1", "A2", "A3", "A4", *(["T1"] if note.quotes else []), "T6", "A5"])
    return "wrote it in her diary", row


def steps_of(what, row):
    """A1 to A5 for the step log. A job that was stopped because you came back didn't fail."""
    if row:
        return [("A2", True, row["job"]), ("A3", True, ""), ("A4", True, "every quote is real"), ("A5", True, row["id"])]
    if "NO MATCH" in what:
        return [("A2", True, ""), ("A3", True, ""), ("A4", False, what)]
    broke = "broke" in what or what.startswith("🛑") or "took longer" in what
    return [("A2", None, what)] if not broke else [("A2", True, ""), ("A3", False, what)]


def show(row):
    print(look.answer(row["title"]))
    for x in row["lines"]:
        print(look.hang("  ", x))
    print(look.under(look.soft(f"{row['time'][11:]} · {row.get('how', row['job'])} · {row['secs']}s")), flush=True)


def close_cage(world):
    """Everything is loaded now. From here on she can only write in her_space/."""
    host = ""
    if world.llm is not None:
        try:
            host = str(world.llm.client._client.base_url.host)
        except AttributeError:
            pass
    hosts = {host} if host else set()
    try:
        hosts |= {x[4][0] for x in socket.getaddrinfo(host, None)} if host else set()
    except OSError:
        pass
    cage.close(world.space, hosts, [K6_pc.smi()])


def rest(world, seconds):
    """Sleep, but wake up right away for stop.py. False = stop."""
    end = time.time() + seconds
    while time.time() < end:
        if (world.space / A3_do.STOP).exists():
            return False
        time.sleep(min(1, max(0.05, end - time.time())))
    return not (world.space / A3_do.STOP).exists()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true", help="one job right now, then stop")
    ap.add_argument("--every", type=int, default=20, help="minutes between jobs")
    ap.add_argument("--jobs", type=int, default=A2_choose.A_DAY, help="most jobs in a day")
    ap.add_argument("--night", action="store_true", help="started by night.py: she knows you just left")
    ap.add_argument("--no-ai", action="store_true", help="without Qwen: rules pick instead")
    args = ap.parse_args()
    space = W.HER_SPACE
    space.mkdir(parents=True, exist_ok=True)
    if running(space):
        sys.exit("She's already on her own time in another window. Stop her there first:  python autonomous/stop.py")
    (space / A3_do.STOP).unlink(missing_ok=True)
    with contextlib.redirect_stdout(io.StringIO()) as heard:  # the lines while she loads. Only problems are worth reading
        world = W.enter(ai=not args.no_ai)
    if "without Qwen" in heard.getvalue():
        print(look.under(look.soft("Qwen isn't there, so rules pick instead of him.")))
    world.state = A5_diary.load(space)
    log = steplog.StepLog(space, "own time")                 # opened before the cage closes, and it's in her own folder
    with contextlib.suppress(Exception):
        log._open()
    close_cage(world)
    (space / RUNNING).write_text(json.dumps({"pid": os.getpid(), "born": born(os.getpid())}))
    if not args.night:
        print("\n" + look.box([look.hot("her own time"), look.soft(f"{len(world.messages):,} of your messages, read only"), "", look.soft("Ctrl+C  stop, she sleeps")]) + "\n")
    waiting = ""
    try:
        while True:
            ok, why = (True, "") if args.once else A1_wake.ready(world, left=args.night)
            if not ok:
                if why.split(" ")[0] != waiting:           # say it once, not every minute
                    print(look.under(look.soft(f"{time.strftime('%H:%M')} waiting: {why}")), flush=True)
                    waiting = why.split(" ")[0]
                if not rest(world, 60):
                    break
                continue
            waiting = ""
            what, row = one_job(world, args.jobs, every=0.5, bar=Live(JOB))
            steps = steps_of(what, row)
            failed = any(s[1] is False for s in steps)
            log.save(row["title"] if row else what, "job" if row or failed else "rest", steps, what if failed else "", row["secs"] if row else 0.0, [a for a, _ in row["quotes"]] if row else ())
            if row:
                show(row)
            else:
                print(look.under(look.soft(f"{time.strftime('%H:%M')} {what}")), flush=True)
            if args.once or what == "stop":
                break
            if row:
                print(look.soft(f"     next one around {time.strftime('%H:%M', time.localtime(time.time() + args.every * 60))}") + "\n", flush=True)
            if not rest(world, 60 if what == "you came back" else args.every * 60):
                break
    except KeyboardInterrupt:
        pass
    finally:
        for name in (RUNNING, A3_do.STOP):
            (space / name).unlink(missing_ok=True)
    if not args.night:
        print(look.answer("She's asleep. What she did is on the morning page:  python decision-model-branch/start.py"))


if __name__ == "__main__":
    main()
