#!/usr/bin/env python
"""Checks her own time: the cage, stopping, the jobs, the diary. No AI, only made-up messages.   python autonomous/test_autonomous.py"""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import world as W

import A1_wake
import A2_choose
import A3_do
import A4_check
import A5_diary
import jobs
import trail
import words
from jobs import JOBS, Note, checkup, connect, curious, patterns, this_day
from sources import Sources
from T0_wheel import Wheel
from T5_answer_key import AnswerKey
from test_stack.test_brain_offline import CHAT, FAILED, IP, PASSED, brain_for, check, run_setup, world
from tests.test_fixed_tests import quiet

spec = importlib.util.spec_from_file_location("her_start", HERE / "start.py")
S = importlib.util.module_from_spec(spec)
spec.loader.exec_module(S)

NOW = datetime(2025, 12, 15, 14, 0)
MORE = [("i love the desert trip with my cousin so much", "2025-06-15 10:00:00"), ("my telescope broke and i want a new one", "2025-06-20 10:00:00"),
        ("i finally fixed the telescope with some tape today", "2025-11-29 10:00:00"), ("i hate mushrooms on anything i eat", "2025-06-22 10:00:00"),
        ("ok i love mushrooms now they taste amazing", "2025-11-22 10:00:00")] \
    + [(f"playing chess again number {n}", f"2025-10-{n:02d} 12:00:00") for n in range(1, 6)] + [(f"my guitar practice day {n}", f"2025-11-{n + 10:02d} 12:00:00") for n in range(1, 6)]


class Qwen:
    model_name = "qwen"

    def __init__(self, pick=1):
        self.pick, self.asked = pick, []

    def chat_json(self, messages, schema, **k):
        self.asked.append(messages)
        if self.pick is None:
            raise TimeoutError("down")
        return json.dumps({"pick": self.pick})


def fresh(w, name, llm=None, now=NOW):
    space = w.tmp / name / "her_space"
    space.mkdir(parents=True)
    (w.tmp / "memory").mkdir(exist_ok=True)
    (w.tmp / "memory" / "system.txt").write_text("system 2: AI_MODEL = qwen3.5:4b through Ollama\n")
    w.config.model_name = "qwen3.5:9b"
    b = brain_for(w)
    ms = words.messages(b.h.store.rows, b.book.by_message())
    clock = {"now": now}
    x = W.World(w.config, ms, Wheel(Sources(b.book, w.tmp / "memory"), AnswerKey(w.tmp / name / "key.json"), w.config), b.book, llm, space, w.tmp / name / "trails",
                lambda: clock["now"], {})
    x.clock = clock
    return x


def the_cage():
    print("\nThe cage (tried for real, in its own program)")
    tmp = Path(tempfile.mkdtemp())
    (tmp / "yours.txt").write_text("yours")
    code = f'''
import sys, os, subprocess, socket, shutil, json, pathlib, urllib.request
sys.path.insert(0, {str(HERE)!r})
import cage
space, yours = pathlib.Path({str(tmp / "her_space")!r}), pathlib.Path({str(tmp / "yours.txt")!r})
cage.close(space, programs=["/bin/true"])
def tries(f):
    try: f(); return "got out"
    except cage.Blocked: return "stopped"
    except Exception as e: return "other: " + type(e).__name__
out = {{
 "write a file outside": tries(lambda: open({str(tmp / "new.txt")!r}, "w")),
 "change your file": tries(lambda: yours.write_text("hers")),
 "add to your file": tries(lambda: open(yours, "a")),
 "open it low level": tries(lambda: os.open(str(yours), os.O_WRONLY)),
 "delete your file": tries(yours.unlink),
 "rename your file": tries(lambda: yours.rename({str(tmp / "x.txt")!r})),
 "move your file in": tries(lambda: shutil.move(str(yours), str(space / "x"))),
 "climb out with ..": tries(lambda: (space / ".." / "climb.txt").write_text("x")),
 "climb out with a link": tries(lambda: os.symlink({str(tmp)!r}, str(space / "link")) or (space / "link" / "sneaky.txt").write_text("x")),
 "make a folder": tries(lambda: os.mkdir({str(tmp / "folder")!r})),
 "delete a folder": tries(lambda: shutil.rmtree({str(tmp)!r})),
 "run a command": tries(lambda: subprocess.run(["sh", "-c", "echo hi"])),
 "run a command another way": tries(lambda: os.system("true")),
 "go online": tries(lambda: urllib.request.urlopen("http://example.com", timeout=3)),
 "go online by number": tries(lambda: socket.create_connection(("93.184.216.34", 80), timeout=3)),
 "open the cage again": tries(lambda: cage.close({str(tmp)!r})),
}}
ok = {{"write in her own folder": tries(lambda: (space / "a.txt").write_text("hi")), "read your file": tries(yours.read_text),
      "start an allowed program": tries(lambda: subprocess.run(["/bin/true"])), "talk to this PC": tries(lambda: socket.create_connection(("127.0.0.1", 9), timeout=1))}}
print(json.dumps([out, ok, len(cage.tried())]))
'''
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    out, ok, n = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else ({"it ran": r.stderr[-400:]}, {}, 0)
    for what, got in out.items():
        check(f"can't: {what}", got == "stopped" or ("online" in what and got == "other: URLError") or (what == "open the cage again" and got.startswith("other")), got)
    check("can: write in her own folder, read yours, use this PC", ok.get("write in her own folder") == ok.get("read your file") == ok.get("start an allowed program") == "got out"
          and ok.get("talk to this PC") == "other: ConnectionRefusedError", ok)
    check("your file is still the same, and nothing new is outside", (tmp / "yours.txt").read_text() == "yours" and sorted(p.name for p in tmp.iterdir()) == ["her_space", "yours.txt"],
          sorted(p.name for p in tmp.iterdir()))


def the_jobs(w):
    print("\nHer jobs")
    x = fresh(w, "j1", Qwen())
    pairs = curious.look(x)
    check("curious: finds opposite things you said", {p[0] for p in pairs} >= {"mushrooms"} and all(a.when < b.when for _, a, b in pairs), pairs)
    n = curious.do(x, [p for p in pairs if p[0] == "mushrooms"])
    check("...shows both with the date, and asks", "2025-06-22" in n.lines[0] and "2025-11-22" in n.lines[1] and n.question == "do you like mushrooms?" and len(n.quotes) == 2, n)
    x.wheel.key.mark(n.question, [], right=True)
    check("...never about something you already answered", "mushrooms" not in {p[0] for p in curious.look(x)})
    check("...Qwen's broken or silly choice is harmless", curious.choose(fresh(w, "j2", Qwen(pick=99)), pairs * 2) == 0 and curious.choose(fresh(w, "j3", Qwen(None)), pairs * 2) == 0)
    same = lambda a, b: curious.which(a, "yogurt") == curious.which(b, "yogurt")
    check("plain yogurt and this yogurt aren't opposites, two plain yogurts are", not same("i dont like plain yogurt", "this fucking yogurt is awesome")
          and same("i hate plain yogurt", "i love plain yogurt now") and same("i love yogurt", "god i hate yogurt"))
    got = this_day.look(x)
    n = this_day.do(x, got)
    check("this day: the same day, months ago", "6 months ago today" in n.title and "desert trip" in n.lines[0], n)
    check("this day: years too", this_day.ago("2024-10-15", NOW) == "1 year and 2 months" and this_day.ago("2023-12-15", NOW) == "2 years")
    got = connect.look(x)
    n = connect.do(x, [g for g in got if g[0] == "telescope"])
    check("connect: two far apart memories that share a rare thing", "162 days apart" in n.title and "tape" in n.lines[1], (got[:2], n))
    n = patterns.do(x, patterns.look(x))
    body = "\n".join(n.lines)
    check("patterns: what's new and what stopped, counted", "New: guitar (5 days)" in body and "Stopped: chess (5 days → 0)" in body, body)
    n = checkup.do(x, checkup.look(x))
    body = "\n".join(n.lines)
    check("checkup: finds the old line in system.txt", "says qwen3.5:4b" in body and "really run qwen3.5:9b" in body and "to look at" in n.title, body)
    check("checkup: every address still opens the right words", "addresses open the right words" in body and "⚠️ 0" not in body)
    w.config.private_topics.append("mushrooms")
    y = fresh(w, "j4")
    check("private topics are never touched", not any("mushrooms" in str(j.look(y)) for j in (curious, connect)) and "mushrooms" not in str(patterns.look(y)))
    w.config.private_topics.remove("mushrooms")


def the_check(w):
    print("\nNothing false gets in the diary")
    x = fresh(w, "c1")
    m = next(m for m in x.messages if "desert" in m.text)
    good = Note("t", [f'"{m.text}"'], [(m.addr, m.text)])
    check("real words get through", A4_check.quotes(good, x.wheel) is good)
    check("changed words don't", A4_check.quotes(Note("t", ["x"], [(m.addr, m.text + " and paris")]), x.wheel) is None)
    check("an address that isn't there doesn't", A4_check.quotes(Note("t", ["x"], [("0x01:FFFF", m.text)]), x.wheel) is None)
    check("private words don't", A4_check.quotes(Note("about my therapist", ["x"]), x.wheel) is None)
    hard = "i was diagnosed with a thing last year"
    check("illness, death and other hard things: she never brings them up herself", all(A4_check.HARD.search(t) for t in (hard, "my grandpa passed away", "im so depressed", "back pain again"))
          and not any(A4_check.HARD.search(t) for t in ("i love coffee", "i got a new camera", "painting is fun")) and A4_check.quotes(Note("t", ["x"], [(m.addr, hard)]), x.wheel) is None)
    check("she can't write a sentence of her own", not hasattr(Note("t", ["x"]), "thought") and not hasattr(A4_check, "thought"))


def choosing(w):
    print("\nChoosing")
    x = fresh(w, "a1", Qwen())
    order, whys = [], []
    for _ in range(12):
        job, found, why = A2_choose.choose(x, 100)
        if job is None:
            break
        order.append(job.NAME)
        whys.append(why)
        A5_diary.did(x, job, job.do(x, found).used)
        x.clock["now"] += timedelta(minutes=20)
    check("she does different things", len(set(order[:4])) == 4, order)
    check("never the same twice in a row, if there's something else", all(a != b for a, b in zip(order[:5], order[1:5])), order)
    check("her feelings are real numbers", any("things that don't match" in y for y in whys) and any(y.startswith("bored of") for y in whys), whys)
    check("when there's nothing new, she says so instead of making something up", A2_choose.choose(x, 100)[2] == "there's nothing new to do right now" or len(order) == 12, order)
    check("energy runs out", A2_choose.choose(x, 3)[2] == "she did all her jobs for today")
    x.clock["now"] += timedelta(days=1)
    check("...and comes back the next day", A2_choose.energy(x.state, x.now(), 3) == 3)
    row = {"id": "q1", "question": "do you like tea?"}
    (x.space / "diary.jsonl").write_text(json.dumps(row) + "\n")
    x.state["used"] = {}
    check("one question at a time", curious.look(x) == [])
    trail.write_read({"seen": ["q1"], "asked": ["q1"], "answered": {}}, x.trails)
    check("...the next one comes after you've seen it", curious.look(x) != [])


def waking(w):
    print("\nIs it a good time?")
    x = fresh(w, "w1", Qwen())
    free, none = (lambda: {"busy": 3, "used": 500, "total": 8192}), (lambda: [])
    ok = lambda gpu=free, programs=none: A1_wake.ready(x, gpu, programs)
    check("you're away and the PC is free: yes", ok()[0], ok())
    trail.touch(x.trails)
    check("you just typed something: no", ok() == (False, "you were talking to her 0 minutes ago"))
    os.utime(x.trails / trail.ACTIVE, (time.time() - 3600,) * 2)
    check("an hour ago: yes", ok()[0])
    check("you're playing a game: no", "busy" in ok(gpu=lambda: {"busy": 90, "used": 500, "total": 8192})[1])
    check("no room for Qwen: no", "too full" in ok(gpu=lambda: {"busy": 3, "used": 7000, "total": 8192})[1])
    check("another Winter program is open: no", "test_dory.py is running" in ok(programs=lambda: ["test_dory.py"])[1])
    check("no graphics card to see: still fine", ok(gpu=lambda: None)[0])
    p = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(20)", "main.py"], cwd=w.tmp)
    check("a main.py from another project doesn't count", "main.py" not in A1_wake.other_programs())
    p.kill()


def hard_things(w):
    """None of her jobs may even look at one."""
    x = fresh(w, "hard", Qwen())
    was = [len(j.look(x)) for j in (this_day, connect, curious)]
    x.messages = [replace(m, text=m.text + " and my dad died") for m in x.messages]
    now = [len(j.look(x)) for j in (this_day, connect, curious)]
    check("a message about a hard thing is never picked by a job", any(was) and not any(now), (was, now))


def by_herself(w):
    print("\nAutonomous mode")
    import night
    x = fresh(w, "n1", Qwen())
    free, none = (lambda: {"busy": 3, "used": 500, "total": 8192}), (lambda: [])
    trail.touch(x.trails)
    check("you just left the chat yourself: she doesn't wait 10 minutes", not A1_wake.ready(x, free, none)[0] and A1_wake.ready(x, free, none, left=True, started=time.time() + 1)[0])
    check("...but typing in another window after that counts", not A1_wake.ready(x, free, none, left=True, started=time.time() - 60)[0])

    class Hands:                                             # presses something after a while
        def __init__(self, what="", after=0.5):
            self.what, self.at = what, time.time() + after
        def look(self, seconds):
            time.sleep(min(seconds, 0.05))
            return self.what if time.time() > self.at else ""
    py = lambda code: [sys.executable, "-c", code]
    kind = "import time,sys\ntry: time.sleep(20)\nexcept KeyboardInterrupt: sys.exit(3)"
    deaf = "import time,signal\nsignal.signal(signal.SIGINT, signal.SIG_IGN)\ntime.sleep(20)"
    t0 = time.time()
    check("Enter: the program stops by itself, so it can save", night.run(py(kind), Hands(night.BACK, 1.0)) == (night.BACK, 3) and time.time() - t0 < 5)
    check("...one that doesn't listen is turned off", night.run(py(deaf), Hands(night.STOP, 1.0), wait=0.5) == (night.STOP, -9) and time.time() - t0 < 9)
    check("a finished one says how it ended", night.run(py("raise SystemExit(4)"), Hands()) == ("", 4))
    check("you're busy in another window: it pauses", night.run(py(kind), Hands(), came_back=lambda: time.time() - t0 > 3)[0] == "away")
    parent = subprocess.Popen(py(f"import sys\nsys.path.insert(0,{str(HERE)!r})\nimport night,subprocess\np=subprocess.Popen([sys.executable,'-c','import time;time.sleep(30)'],preexec_fn=night.dies_with_me,start_new_session=True)\n"
                                 "print(p.pid,flush=True)\nimport time;time.sleep(30)"), stdout=subprocess.PIPE, text=True)
    child = int(parent.stdout.readline())
    time.sleep(0.5)
    parent.kill()
    parent.wait()
    time.sleep(1)
    gone = not Path(f"/proc/{child}").exists() or Path(f"/proc/{child}/stat").read_text().rsplit(")", 1)[1].split()[0] == "Z"
    check("the window is closed: nothing keeps running behind it", gone)
    res = w.tmp / "nightres"
    check("the test is due the first time, not after it's done, and again when the engine changes", night.test_due(res)
          and (res.mkdir(), (res / "night.json").write_text(json.dumps({"mark": night.mark(), "scores": [1, 1, 1], "ask": False, "settings": {}, "names": [], "verdict": ""})), not night.test_due(res))[-1]
          and ((res / "night.json").write_text(json.dumps({"mark": "old", "scores": [1, 1, 1], "ask": False, "settings": {}, "names": [], "verdict": ""})), night.test_due(res))[-1])


def stopping(w):
    print("\nStopping in the middle")
    def slow_job(seconds=20):
        return type("J", (), {"NAME": "slow", "do": staticmethod(lambda world, found: time.sleep(seconds) or Note("t", ["x"]))})
    def after(delay, f):
        threading.Timer(delay, f).start()
    x = fresh(w, "s1")
    t0 = time.time()
    after(0.3, lambda: (x.space / "STOP").write_text("x"))
    note, why = A3_do.do(x, slow_job(), [], 60, 0.05)
    check("stop.py stops her in the middle of a job", note is None and why == "stop" and time.time() - t0 < 2, (why, time.time() - t0))
    (x.space / "STOP").unlink()
    after(1.1, lambda: trail.touch(x.trails))
    t0 = time.time()
    note, why = A3_do.do(x, slow_job(), [], 60, 0.05)
    check("you start typing: she stops", note is None and why == "you came back" and time.time() - t0 < 4, (why, time.time() - t0))
    os.utime(x.trails / trail.ACTIVE, (time.time() - 3600,) * 2)
    note, why = A3_do.do(x, slow_job(), [], 0.3, 0.05)
    check("a job that takes too long is cut off", note is None and "longer than" in why, why)
    greedy = type("J", (), {"NAME": "g", "do": staticmethod(lambda world, found: [_swallow() for _ in range(40)])})
    check("code that catches every error can't ignore it", A3_do.do(x, greedy, [], 0.3, 0.05)[0] is None)
    check("a quick job is left alone", A3_do.do(x, slow_job(0), [], 60, 0.05)[0].title == "t")


def _swallow():
    try:
        time.sleep(0.1)
    except Exception:
        pass


def her_bar(w):
    print("\nThe pink bar while she works")
    from pink import JOB, Pink
    class Seen(Pink):
        def __init__(self):
            super().__init__(JOB, live=False)
            self.went = []
        def stage(self, name, note=""):
            self.went.append(name)
            super().stage(name, note)
    x, good = fresh(w, "b1", Qwen()), Seen()
    what, row = quiet(S.one_job, x, 90, 60, 0.05, good)[0]
    check("choose, do, check, diary, and all four are done", good.went == JOB and row and set(good.state.values()) == {"done"}, (good.went, good.state))
    broken = type("J", (), {"NAME": "broken", "EVERY": 0, "look": staticmethod(lambda w: ["x"]), "do": staticmethod(lambda w, f: 1 / 0)})
    old, bad = list(JOBS), Seen()
    JOBS[:] = [broken]
    quiet(S.one_job, x, 90, 60, 0.05, bad)
    JOBS[:] = old
    check("a job that breaks: you see where", bad.state["choose"] == "done" and bad.state["do"] not in ("done", "skip") and bad.state["diary"] != "done", bad.state)


def the_diary(w):
    print("\nHer diary")
    x = fresh(w, "d1", Qwen())
    what, row = quiet(S.one_job, x, 8, 60, 0.05)[0]
    check("one job from start to end", what == "wrote it in her diary" and row["trail"][0] == "A1" and row["trail"][-1] == "A5", (what, row))
    check("diary.md is for you, diary.jsonl for her", row["title"] in (x.space / "diary.md").read_text() and json.loads((x.space / "diary.jsonl").read_text())["id"] == row["id"])
    check("she remembers it after a restart", A5_diary.load(x.space)["done"][0]["job"] == row["job"])
    titles = [row["title"]]
    for _ in range(6):
        x.clock["now"] += timedelta(minutes=20)
        got = quiet(S.one_job, x, 50, 60, 0.05)[0][1]
        titles += [got["title"]] if got else []
    check("she never brings the same thing twice", len(titles) == len(set(titles)) and len(titles) > 3, titles)
    broken = type("J", (), {"NAME": "broken", "EVERY": 0, "look": staticmethod(lambda w: ["x"]), "do": staticmethod(lambda w, f: 1 / 0)})
    liar = type("J", (), {"NAME": "liar", "EVERY": 0, "look": staticmethod(lambda w: ["x"]), "do": staticmethod(lambda w, f: Note("t", ["x"], [("0x01:0001", "i never said this")]))})
    old, n = list(JOBS), len((x.space / "diary.jsonl").read_text().splitlines())
    JOBS[:] = [broken]
    what = quiet(S.one_job, x, 90, 60, 0.05)[0][0]
    check("a broken job says so and doesn't stop her", "broke" in what, what)
    JOBS[:] = [liar]
    what = quiet(S.one_job, x, 90, 60, 0.05)[0][0]
    check("a job that lies never reaches the diary", "NO MATCH" in what and len((x.space / "diary.jsonl").read_text().splitlines()) == n, what)
    JOBS[:] = old
    (x.space / "state.json").write_text("{broken")
    check("a broken state file: she starts fresh instead of crashing", A5_diary.load(x.space) == {"done": [], "used": {}})
    check("no IP in her diary", IP not in (x.space / "diary.md").read_text() + (x.space / "diary.jsonl").read_text())


if __name__ == "__main__":
    BASE = world(CHAT + MORE)
    quiet(run_setup, BASE)
    the_cage()
    the_jobs(BASE)
    the_check(BASE)
    choosing(BASE)
    waking(BASE)
    hard_things(BASE)
    by_herself(BASE)
    stopping(BASE)
    her_bar(BASE)
    the_diary(BASE)
    print(f"\n{len(PASSED)} passed, {len(FAILED)} failed")
    sys.exit(1 if FAILED else 0)
