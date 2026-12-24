#!/usr/bin/env python
"""Checks her own time: the cage, stopping, the jobs, the diary. No AI, only made-up messages.   python autonomous/test_autonomous.py"""
import importlib.util
import json
import os
import shutil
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
from jobs import JOBS, Note, checkup, connect, curious, patterns, prompter, this_day
from settings import Settings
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
    sign = {"i hate mondays :( look at my baby": 0, "i love you with all my heart": 0, "i hate it when my heart races": 0, "i like video games": 0, "i tried sushi again and i love it now": 1, "i tried sushi. i hate it": -1, "i love my dog": 1}
    got = {t: curious.feels(t, w_) for t, w_ in zip(sign, ("baby", "heart", "heart", "video", "sushi", "sushi", "dog"))}
    check("...only if the feeling is really about that word", got == sign, got)
    talk = [("i love your hair", 1), ("i hate my hair", 3), ("i love trains", 2), ("i hate trains now", 4)]
    y = fresh(w, "j1b", Qwen())
    y.messages = [words.Message(t, f"0x01:{900 + d:04X}", f"2025-10-0{d} 10:00:00") for t, d in talk]
    check("...'i love your hair' and 'i hate my hair' aren't opposites, trains are", [p[0] for p in curious.look(y)] == ["trains"], curious.look(y))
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


def the_prompter():
    print("\nThe prompter: prompts from your own ideas")
    truck = "we should make an app that shows every taco truck on a map"
    w = world(CHAT + MORE + [(truck, "2025-07-04 10:00:00"), ("@viewer1 taco truck by my house had a line around the block", "2025-07-20 10:00:00"), ("nobody knows where the taco truck is until its gone", "2025-08-02 10:00:00"),
                             ("i would pay for a taco truck map ngl", "2025-08-03 10:00:00"), ("business idea sell umbrellas when it rains", "2025-09-01 10:00:00"), ("my map of the zoo is wet", "2025-09-07 10:00:00"),
                             ("app idea: something for my back pain and tacos", "2025-09-08 10:00:00"), ("is a taco truck map a good idea?", "2025-09-09 10:00:00")])
    quiet(run_setup, w)
    x = fresh(w, "pr1", None)
    found = prompter.look(x)
    check("your ideas are found, the ones with more behind them first", [m.text for m, _ in found] == [truck, "business idea sell umbrellas when it rains"], [m.text for m, _ in found])
    n = prompter.do(x, found)
    texts = [p["text"] for p in n.prompts]
    check("without Qwen only lines that really share something with it go in", [q for _, q in n.quotes] == [truck, "i would pay for a taco truck map ngl", "@viewer1 taco truck by my house had a line around the block",
                                                                                                            "nobody knows where the taco truck is until its gone"], n.quotes)
    check("your lines are in every form word for word, with the date, and without the @name", all(f'- "{truck}"   (2025-07-04)' in t and '- "taco truck by my house had a line around the block"   (2025-07-20)' in t for t in texts) and "viewer1" not in "".join(texts), texts[0])
    check("an app gets the form for apps first, and there's always another one", n.prompts[0]["form"] == "1_first_version" and len(texts) == prompter.VERSIONS == len(set(texts)), [p["form"] for p in n.prompts])
    fixed = {name: body for name, _, _, body in prompter.forms()}
    check("everything else in it is the fixed form, not one word more", all(p["text"] == fixed[p["form"]].replace("{lines}", "\n".join(f'- "{words.clean(q)}"   ({m.day})' for m, (_, q) in ((next(m for m in x.messages if m.addr == a), (a, q)) for a, q in n.quotes)))
                                                                                                             for p in n.prompts))
    check("every quote goes through the wheel, also the ones in the prompt", A4_check.quotes(n, x.wheel) is n and A4_check.quotes(replace(n, quotes=[(n.quotes[0][0], "i never said this")]), x.wheel) is None
          and A4_check.quotes(replace(n, prompts=[{"text": "about my therapist"}]), x.wheel) is None)
    row = A5_diary.write(x, prompter, n, "because", 1.0, ["A1"])
    check("it's in her diary, and in a file you can open anywhere", row["prompts"] == n.prompts and texts[0] in (x.space / "prompts.md").read_text() and json.loads((x.space / "diary.jsonl").read_text())["prompts"][0]["form"] == "1_first_version")
    check("the same idea never comes twice", [m.text for m, _ in prompter.look(x)] == ["business idea sell umbrellas when it rains"])

    y = fresh(w, "pr2", Qwen(pick=2))
    got = prompter.choose(y, found)
    asked = y.llm.asked[0]
    check("Qwen picks which idea is a real one, by its number", got[0].text.startswith("business idea") and "pick" in asked[0]["content"] and "[2]" in asked[1]["content"], got[0].text)
    check("...a broken or silly answer is harmless", prompter.choose(fresh(w, "pr3", Qwen(pick=99)), found) == found[0] == prompter.choose(fresh(w, "pr4", Qwen(pick=None)), found))
    check("...and which lines belong to it: none is fine too", [m.text for m in prompter.belongs(fresh(w, "pr5", Qwen(pick=[2])), *found[0])] == [found[0][1][1][0].text] and prompter.belongs(fresh(w, "pr6", Qwen(pick=[])), *found[0]) == [])
    z = fresh(w, "pr7", None)
    trail.write_read({"seen": [], "asked": [], "answered": {f"n{k}": "copy:4_worth_it" for k in range(4)} | {"m1": "no:1_first_version", "m2": "no:1_first_version", "q": "1"}}, z.trails)
    check("she learns which form you copy: that one comes first the next time", prompter.do(z, found).prompts[0]["form"] == "4_worth_it", [p["form"] for p in prompter.do(z, found).prompts])
    own = w.tmp / "forms"
    own.mkdir()
    (own / "mine.txt").write_text("title: Mine\nwords: any\n\nMy form:\n{lines}\n")
    (own / "broken.txt").write_text("title: No place for lines\nwords: any\n\nhello\n")
    check("you can add your own form. One without a place for your lines is skipped", [f[1] for f in prompter.forms(own)] == ["Mine"])
    check("the forms are plain and complete", len(fixed) == 5 and all("Don't make up facts about me" in b and "own words" in b for b in fixed.values()) and any("any" in ws for _, _, ws, _ in prompter.forms()))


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

    old = night.read_notes, night.homework, night.run, night.test_due, night.K6_pc.gpu, night.R6_ask.read
    def a_night(saved):
        """The truth test ends with trouble. saved = after the score was already there"""
        due, ran = [True], []
        def one(command, *a, **k):
            ran.append(Path(command[1]).name)
            if ran[-1] == "run.py":
                due[0] = not saved
                return "", 1
            return night.STOP, 0
        night.read_notes = night.homework = lambda keys: ""
        night.run, night.test_due, night.K6_pc.gpu = one, lambda: due[0], lambda: None
        night.R6_ask.read = lambda: {"scores": [7, 5, 9], "ask": False} if saved else None
        try:
            return quiet(night.night, None)[1], ran
        finally:
            night.read_notes, night.homework, night.run, night.test_due, night.K6_pc.gpu, night.R6_ask.read = old
    said, ran = a_night(True)
    check("something breaks after the score was saved: you still get the score, and she says it broke", "start.py 7 right, main.py 5" in said and "broke after that" in said
          and "One more try" not in said and ran == ["run.py", "start.py"], (said, ran))
    said, ran = a_night(False)
    check("...it breaks before there's a score: one more try, then her own time", "One more try" in said and "couldn't run now" in said and "Done" not in said and ran == ["run.py", "run.py", "start.py"], (said, ran))


def her_log(w):
    print("\nHer own step log")
    import steplog
    log = steplog.StepLog(w.tmp / "own", "own time")
    good, rest_ = {"job": "curious", "id": "x", "title": "t", "secs": 1}, "nothing to do"
    failed = lambda what: any(s[1] is False for s in S.steps_of(what, None))
    check("a job that broke or lied is a fail, you coming back isn't", failed("⚠️  x broke (E)") and failed("the wheel said NO MATCH, so") and not failed("you came back") and not failed(rest_)
          and all(s[1] for s in S.steps_of("", good)))
    a = log.save("t", "job", S.steps_of("", good), "", 1.0, ["0x01:0001"])
    log.save("the wheel said NO MATCH, so it's not going in the diary", "job", S.steps_of("the wheel said NO MATCH", None), "NO MATCH")
    out = log.read("own")
    check("her jobs have addresses too", a == "OWN:0001:01" and "OWN:0001:02  ✗" in out and "A4" in log.read("OWN:0001:02"), out)

    print("\nNotes that changed, before the night")
    import night
    import test_stack.setup_brain as setup
    old, ran = (setup.notes_changed, night.run), []
    keys = type("K", (), {"look": lambda s, n: ""})()
    night.run = lambda cmd, *a, **k: (ran.append(cmd), ("", 0))[1]
    try:
        setup.notes_changed = lambda: False
        night.read_notes(keys)
        check("nothing changed: nothing runs", not ran)
        setup.notes_changed = lambda: True
        quiet(night.read_notes, keys)
        check("a note changed: only the notes are read", len(ran) == 1 and ran[0][-1] == "--only-notes", ran)
        night.run = lambda *a, **k: (night.BACK, 0)
        check("you're back while she reads: she stops", quiet(night.read_notes, keys)[0] == night.BACK)
        setup.notes_changed = lambda: 1 / 0
        check("the notes folder is gone: the night goes on", night.read_notes(keys) == "")
    finally:
        setup.notes_changed, night.run = old


def her_homework(w):
    print("\nHomework, before her own time")
    import homework
    import night
    import steplog
    space, trails = w.tmp / "hwspace", w.tmp / "hwtrails"
    from test_stack.brain.callosum import AddressBook
    book, key = AddressBook(w.data / "addresses.db"), AnswerKey(w.tmp / "hw.json")
    todo = lambda: homework.todo(space, trails, key, w.config, book)[0]
    check("no log yet: no homework, and no file is made", todo() == [] and not trails.exists())
    log = steplog.StepLog(trails)
    log.save("what happened with the bike?", "maddi", ["S1"], "thin")
    log.save("what happened with my grandpas funeral?", "maddi", ["S1"], "thin")
    log.save("did my therapist call?", "maddi", ["S1"], "thin")
    log.save("what pizza do you love?", "maddi", ["S1"], "")
    check("only what went wrong. Private and hard things are left alone", todo() == ["what happened with the bike?"], todo())
    a = homework.replace_bars(Settings(bars=((0, 3, 1, 9),)))
    check("what a bar meant doesn't count as a change", steplog.knows(book, 0, a) == steplog.knows(book, 0, Settings()) != steplog.knows(book, 1, Settings()))
    old, ran = (homework.todo, night.run, night.K6_pc.gpu), []
    keys = type("K", (), {"look": lambda s, n: ""})()
    night.run = lambda cmd, *a, **k: (ran.append(cmd), ("", 0))[1]
    night.K6_pc.gpu = lambda: {"busy": 2, "used": 1, "total": 9}
    try:
        homework.todo = lambda: ([], "", None)
        night.homework(keys)
        check("no homework: no models are loaded", not ran)
        homework.todo = lambda: (["a", "b"], "", None)
        out = quiet(night.homework, keys)[1]
        check("two questions: she does them", len(ran) == 1 and "homework.py" in ran[0][1] and "2 questions" in out, (ran, out))
        night.K6_pc.gpu = lambda: {"busy": 95, "used": 1, "total": 9}
        night.homework(keys)
        check("a game is running: not now", len(ran) == 1)
        night.K6_pc.gpu = lambda: None
        night.run = lambda *a, **k: (night.BACK, 3)
        check("you're back in the middle: she stops", quiet(night.homework, keys)[0] == night.BACK)
        homework.todo = lambda: 1 / 0
        check("homework that breaks doesn't stop the night", night.homework(keys) == "")
    finally:
        homework.todo, night.run, night.K6_pc.gpu = old
    keep, copy = night.ENGINE, w.tmp / "engine_copy"
    shutil.copytree(keep, copy, ignore=shutil.ignore_patterns("__pycache__", "trails", "*.json", ".env"))
    night.ENGINE, marks = copy, []
    same = night.mark()
    for name in ("README.md", "tui/look.py", "engine.py", "S4_bar.py", "stack/E6_pile.py", "picker/P5_both.py", "healing/H4_check.py", "judge/J4_decide.py"):
        with open(copy / name, "a") as f:
            f.write("\n# changed\n")
        marks.append(night.mark())
    night.ENGINE = keep
    check("a change in how she answers starts a new truth test, a change in a text or the colors doesn't", marks[:2] == [same, same] and len({same, *marks[2:]}) == 7, marks)
    check("the test isn't done again because your notes changed, only for new messages", night.mark() == night.mark() and "count()" in Path(night.__file__).read_text())

    print("\nThe ideas job")
    x = fresh(w, "ideas", Qwen())
    from jobs import ideas as job
    x.messages = [replace(m, text=t) for m, t in zip(x.messages, ("i should make an app that finds taco trucks", "i should make an app about my dads funeral", "i should make an app for my therapist"))]
    got = job.look(x)
    check("an idea from your messages, nothing hard or private", len(got) == 1 and "taco" in got[0].text, got)
    note = job.do(x, got)
    x.state.setdefault("used", {})["ideas"] = note.used
    check("the same idea never comes twice", job.look(x) == [] and note.quotes[0][0] == got[0].addr)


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
    the_prompter()
    the_check(BASE)
    choosing(BASE)
    waking(BASE)
    hard_things(BASE)
    by_herself(BASE)
    her_log(BASE)
    her_homework(BASE)
    stopping(BASE)
    her_bar(BASE)
    the_diary(BASE)
    print(f"\n{len(PASSED)} passed, {len(FAILED)} failed")
    sys.exit(1 if FAILED else 0)
