#!/usr/bin/env python
"""Checks the truth test itself. No AI, no downloads, only made-up messages.   python truth-test/test_truth_test.py"""
import hashlib
import json
import random
import shutil
import re
import sys
from dataclasses import replace
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "decision-model-branch"))
import paths                                                 # noqa: F401  first: it makes everything else findable

sys.path.insert(0, str(HERE))
import S0_question
import R1_make as make
import R2_run
import R3_score as score
import R4_learn as learn
import R5_sheet as blind
from judge import J2_judge, J3_practice
import run
import settings
from core.colors import strip
from marks import Pick
from R2_run import ALONE, V7, JUDGE, LEARNED, START, NO_QWEN, NOTES, MAIN, ONCE, ONE_ROUND, STASIS, VOTES, WINS, Shown
from retrieval.evidence_search import EvidenceSearch
from saved import Asked, Book, Reader, Stopped, remember_vectors
from settings import Settings
from storage.evidence_store import EvidenceStore
from test_stack.brain import thalamus
from test_stack.test_brain_offline import CHAT, FAILED, IP, NOW, PASSED, brain_for, check, run_setup, world
from tests.test_fixed_tests import quiet
from transport import TransportModel
from transport.packer import cosmetic


def the_questions():
    print("\nR1. Questions from your own messages")
    likes = {"i love black coffee": ("coffee", 1), "god i hate fuckign soda now": ("soda", -1), "i dont like plain yogurt": ("yogurt", -1), "this fucking yogurt is awesome": ("yogurt", 1),
             "i really like noodle soup from restaurants": ("soup", 1), "ewww redbull": ("redbull", -1), "im not a big fan of sushi": ("sushi", -1), "burritos are my favorite": ("burrito", 1),
             "pizza sucks lol": ("pizza", -1), "traffic isnt fun": ("traffic", -1), "i love eating my burrito with cheese": ("burrito", 1), "im so tired of rain": ("rain", -1)}
    got = {t: make.feeling(t, w)[0] for t, (w, _) in likes.items()}
    check("clear opinions are found, the right way around", all(got[t] == s for t, (_, s) in likes.items()), {t: g for t, g in got.items() if g != likes[t][1]})
    unclear = {"i had soda yesterday": "soda", "do you like soda?": "soda", "i love ice cream": "ice", "i love your hair": "hair", "his car is awesome": "car", "i like my moms cooking show": "mom",
               "i bought pizza and the movie was awesome": "pizza", "i dont hate soda": "soda", "if i like soda i drink it": "soda", "i was like soda whatever": "soda",
               "i would love soda": "soda", "i love how she eats soda": "soda", "i hate sweet overly sugared shit": "sugared"}
    wrong = {t: make.feeling(t, w)[0] for t, w in unclear.items() if make.feeling(t, w)[0]}
    check("unclear ones aren't", not wrong, wrong)
    yes = {"what did you buy?": "bro i just bought a new camera", "what did you eat?": "i had tacos for dinner", "what do you miss?": "i miss my old job", "what are you scared of?": "im really scared of spiders",
           "where did you go?": "i went to vegas", "what did you use to do?": "i used to skate everyday", "when did you wake up?": "i woke up at 6"}
    no = {"what did you buy?": "i want to buy a camera", "where did you go?": "i went to sleep", "what do you miss?": "i miss you", "what did you eat?": "did i eat?", "what did you learn?": "you learned that"}
    by = {q: ps for q, _, ps in make.DO}
    check("what you did: clear lines are found", all(make.does(t, by[q]) for q, t in yes.items()), [q for q, t in yes.items() if not make.does(t, by[q])])
    check("...and lines that only sound like it aren't", not any(make.does(t, by[q]) for q, t in no.items()), [q for q, t in no.items() if make.does(t, by[q])])

    rows = [{"text": t, "ts": d} for t, d in [
        ("i love ice cream", "2025-06-01 10:00:00"), ("ice cream truck outside", "2025-06-02 10:00:00"), ("where is the ice cream", "2025-06-03 10:00:00"), ("i hate soda", "2025-06-04 10:00:00"),
        ("soda in the fridge", "2025-07-04 10:00:00"), ("i bought a blue bike", "2025-06-05 10:00:00"), ("i bought socks", "2025-07-05 10:00:00"), ("just got a new lamp", "2025-07-06 10:00:00"),
        ("i love this song", "2025-06-06 10:00:00"), ("that song again", "2025-06-07 10:00:00"), ("my favorite game is chess", "2025-06-08 10:00:00"), ("my computer is trash", "2025-06-09 10:00:00"),
        ("new computer soon", "2025-06-10 10:00:00"), ("i love viewer1", "2025-06-11 10:00:00"), ("@viewer1 hi viewer1", "2025-06-12 10:00:00")]]
    cases = {c.q: c for c in make.make(rows, {"viewer1"})}
    find = lambda word: next((c for q, c in cases.items() if word in q and c.kind == make.FEEL), None)
    check("two words that always go together stay together", find("ice cream") and find("ice cream").right == {0}, list(cases)[:8])
    check("the right lines and the ones that can't be judged", find("soda").right == {3} and find("soda").maybe == {4})
    check("your own things are called yours", find("your computer") is not None)
    check("'this song' isn't an opinion about songs, and people aren't topics", find("song") is None and find("viewer1") is None)
    check("a favorite is a question too", cases["what's your favorite game?"].right == {10} and cases["what's your favorite game?"].maybe is None)
    june = cases["what did you buy in june 2025?"]
    check("a month: only lines from then are right, another month is wrong", june.right == {5} and 6 not in june.maybe and 0 in june.maybe and 7 not in june.maybe, june)
    check("what the rules don't see isn't called wrong", cases["what did you buy?"].right == {5, 6} and cases["what did you buy?"].maybe is None)
    never = [c for c in cases.values() if c.kind == make.NEVER]
    check("never said: only things that aren't in any message", len(never) > 60 and not any("chess" in c.q or "socks" in c.q for c in never) and
          len(make.never(["i saw a golfer and a puppet"])) < len(never), len(never))
    check("S0 changes nothing in a question of the test, so main.py and start.py get the same words", all(S0_question.read(q) == q for q in cases), [(q, S0_question.read(q)) for q in cases if S0_question.read(q) != q])
    fits = R2_run.goes_to_her_search(world_.config)
    check("every question really goes to her search", all(fits(q) for q in cases), [q for q in cases if not fits(q)])
    check("tools, small talk and 'coffee or tea?' are left out", not any(fits(q) for q in ("coffee or tea?", "how many times did i say soda?", "good morning")) and fits("do you like soda?"))
    yes = {c.q: c for c in cases.values() if c.kind == make.YESNO}
    check("yes or no: about the same things, and right is a line that says so", yes["do you like soda?"].right == {3} and yes["do you like ice cream?"].right == {0} and "do you like your computer?" in yes, list(yes))
    later = make.make([{"text": t, "ts": d} for t, d in (("i love soda", "2025-06-01 10:00:00"), ("soda in the fridge", "2025-06-02 10:00:00"), ("i hate soda", "2025-08-01 10:00:00"))])
    later = {c.q: c for c in later}
    check("you changed your mind: only what you said last is right", later["do you like soda?"].right == {2} and 0 not in later["do you like soda?"].maybe and later["how do you feel about soda?" if "how do you feel about soda?" in later else make.ask("soda")].right == {0, 2}, later["do you like soda?"])
    many = [make.Case(f"q{n}", k, f"g{n // 2}", frozenset({n})) for n in range(400) for k in [list(make.SHARE)[n % 4]]]
    table = make.choose(many, 100)
    extra = [make.Case(f"do you like {n}?", make.YESNO, f"g{n}", frozenset({n})) for n in range(200)]
    more = make.choose(many + extra, 100)
    check("the yes / no questions come on top, so the others stay the same as before", len(more) == len(table) + 25 and [c for c in more if c.kind != make.YESNO] == table and sum(c.kind == make.YESNO for c in more) == 25, len(more))
    check("at most as many as asked, always the same ones, and never too many 'never said'", len(table) <= 100 and table == make.choose(list(reversed(many)), 100)
          and sum(c.kind == make.NEVER for c in table) <= 20, len(table))
    check("the same thing is never on both sides", all(make.side(a) == make.side(b) for a, b in zip(many[::2], many[1::2])) and 100 < sum(map(make.side, many)) < 300)


def the_memory(tmp):
    print("\nIt remembers what's done")
    class Real:
        device, n = "cuda", 0
        def scores(self, q, x):
            self.n += len(x)
            return [len(t) / 100 for t in x]
    book, real = Book(tmp / "a" / "saved.db"), Real()
    r = Reader(real, book)
    first = r.scores("q", ["aa", "bbb", "aa"])
    check("a line is only read once for a question", first == [0.02, 0.03, 0.02] and real.n == 2 and r.scores("q", ["bbb"]) == [0.03] and real.n == 2 and r.scores("other", ["bbb"]) and real.n == 3)
    book.keep()
    again = Real()
    check("...also after you stopped and started again", Reader(again, Book(tmp / "a" / "saved.db")).scores("q", ["aa", "bbb"]) == [0.02, 0.03] and again.n == 0)
    check("your messages aren't in that file", b"bbb" not in (tmp / "a" / "saved.db").read_bytes())

    class Llm:
        model_name = "qwen3.5:9b"
        def __init__(self, down=0): self.n, self.down = 0, down
        def chat_json(self, m, s, max_tokens=0, temperature=0):
            self.n += 1
            if self.n <= self.down:
                raise TimeoutError("busy")
            return json.dumps({"pick": [self.n]})
    llm = Llm()
    a = Asked(llm, book, wait=0)
    ask = lambda heat, what="hi": a.chat_json([{"role": "user", "content": what}], {"x": 1}, temperature=heat)
    one = [ask(0.0), ask(0.0)]
    check("the same question gets the same answer, without asking again", one[0] == one[1] and llm.n == 1 and a.asked == 2)
    votes = [ask(0.7), ask(0.7), ask(0.7)]
    check("but 3 votes are 3 real votes", len(set(votes)) == 3 and llm.n == 4)
    a.fresh()
    check("every version gets the same votes, so none has better luck", [ask(0.7), ask(0.7), ask(0.7)] == votes and llm.n == 4 and a.asked == 3)
    other = Llm()
    other.model_name = "qwen3.5:4b"
    Asked(other, book).chat_json([{"role": "user", "content": "hi"}], {"x": 1})
    check("another Qwen has his own answers", other.n == 1)
    slow = Llm(down=2)
    check("he's busy twice: she tries again", json.loads(Asked(slow, book, wait=0).chat_json([{"role": "user", "content": "slow"}], {"x": 1})) == {"pick": [3]})
    try:
        Asked(Llm(down=99), book, wait=0).chat_json([{"role": "user", "content": "gone"}], {"x": 1})
        gone = False
    except Exception:
        gone = False
    except Stopped:
        gone = True
    check("he's really gone: the test stops, instead of quietly answering without him", gone)


def cases_of(n, kind=make.FEEL):
    return [make.Case(f"q{i}", kind, f"g{i}", frozenset({1}), frozenset({2})) for i in range(n)]


def outcome(n=100, **versions):
    """An Outcome from a drawing: r = right, u = the rules can't tell, w = wrong, n = not sure"""
    cs, row = cases_of(n), {"r": 1, "u": 2, "w": 3, "n": None}
    names = {"old": MAIN, "new": START, "one": ONE_ROUND, "votes": VOTES, "stasis": STASIS, "learned": LEARNED, "none": NO_QWEN, "both": score.TOGETHER}
    fill = lambda text: {c.q: Shown((), row[x], 1, "", 8) for c, x in zip(cs, (text * n)[:n])}
    return score.Outcome(cs, {names[k]: fill(v) for k, v in versions.items()}, {1: "yes", 2: "maybe", 3: "no"}, cs)


def the_score():
    print("\nR3. The score")
    c = make.Case("q", make.FEEL, "g", frozenset({1}), frozenset({2}))
    m = lambda first, case=c: score.mark(case, Shown((), first))
    check("right, can't tell, wrong, not sure", [m(1), m(2), m(3), m(None)] == [score.RIGHT, score.UNKNOWN, score.WRONG, score.UNSURE])
    check("the rules can't see it: never 'wrong'", m(3, replace(c, maybe=None)) == score.UNKNOWN)
    silent = replace(c, kind=make.NEVER, right=frozenset())
    check("never said: 'not sure' is the right answer, any line is wrong", m(None, silent) == score.RIGHT and m(1, silent) == score.WRONG)
    check("the luck math is right", score.luck([1] * 3 + [0] * 17, [0] * 3 + [1] * 17)[:2] == (3, 17) and abs(score.luck([1] * 3 + [0] * 17, [0] * 3 + [1] * 17)[2] - 0.002577) < 1e-5
          and score.luck([1], [1])[2] == 1.0 and score.luck([1, 0], [0, 1])[2] == 1.0)
    two = lambda a, b, limit=score.SURE: score.against(cases_of(100), *(outcome(old=a, new=b).results[k] for k in (MAIN, START)), limit).says
    check("clearly more right answers: better. The other way around: worse", two("rrrrrnnnnn", "rrrrrrrrnn") == score.BETTER and two("rrrrrrrrnn", "rrrrrnnnnn") == score.WORSE)
    check("the same right answers, but clearly fewer wrong ones: better", two("rrrrrwwwnn", "rrrrrnnnnn") == score.BETTER)
    check("more right, but also more wrong: mixed, never sold as better", two("rrrrrnnnnn", "rrrrrrrrww"[:10]) == score.MIXED, two("rrrrrnnnnn", "rrrrrrrrww"))
    check("a small gap is luck", two("rrrrrnnnnnrrrrrnnnnn", "rrrrrnnnnnrrrrrrnnnn") == score.LUCK)
    check("a switch needs stronger proof than main.py against start.py", two("r" * 50 + "n" * 50, "r" * 60 + "n" * 40) == score.BETTER and two("r" * 50 + "n" * 50, "r" * 59 + "n" * 41, 0.001) == score.LUCK)
    random.seed(5)
    fooled = 0
    for _ in range(400):
        a, b = ("".join(random.choices("ruwn", (5, 2, 1, 2), k=100)) for _ in range(2))
        fooled += two(a, b) != score.LUCK
    check("two versions that are equally good are almost never called different", fooled <= 24, fooled)

    good, base = "rrrrrrrrnn", "rrrrrnnnnn"
    o = outcome(old="rrrnnnnnnn", new=base, votes=good, stasis=base, one=good)
    check("only what clearly helps is switched on", o.decide()[1] == [VOTES] and o.decide()[0] == Settings(votes=3), o.decide())
    check("the loop is your rule: even if 1 round is better, it's only said", o.decide()[0].rounds == 3 and "Tell me if you want it off" in "\n".join(score.meaning(o)))
    o = outcome(old="rrrrrrrrrr", new=base, votes=good)
    check("main.py wins: nothing is switched on, and it says to use that", o.decide()[0] == Settings() and "python main.py" in "\n".join(score.meaning(o)))
    o = outcome(20, old="rrrnnnnnnn", new="rrrrrrrrrr", votes=good)
    check("too few questions: it decides nothing", o.decide()[1] == [] and "can't decide" in "\n".join(score.meaning(o)))
    o = outcome(old="rrrnnnnnnn", new=base, votes=good, stasis="rrrrrrrrrn", both="rrrrrrnnnn")
    check("two things help, but not together: only the best one", o.decide()[1] == [STASIS], o.decide())
    o = outcome(old="rrrnnnnnnn", new=base, votes=good, stasis="rrrrrrrrrn", both="rrrrrrrrrr")
    check("...and together they're best: both", set(o.decide()[1]) == {VOTES, STASIS} and o.decide()[0] == Settings(votes=3, stasis=True) and o.decide()[2] == score.TOGETHER)

    def points(guess, new, marks=(), qwen=None):
        o = outcome(old="rrrnnnnnnn", new=base, **({"learned": qwen} if qwen else {}))
        x = outcome(old=guess, new=new)
        return replace(o, points={"guess": x.results[MAIN], "learned": x.results[START]}, learned=(1.0,) * 7, marks=marks)
    check("learned points: on, if they're clearly better on questions they never saw", points(base, good).decide()[0].learned == (1.0,) * 7)
    check("...not if it can be luck", points(base, "rrrrrrnnnn").decide()[1] == [] or score.against(cases_of(100), *points(base, "rrrrrrnnnn").points.values(), score.SURE).says == score.BETTER)
    check("...not if your own marks say they're worse", points(base, good, ((9.0, 12), (7.0, 12))).decide()[1] == [] and points(base, good, ((9.0, 12), (9.5, 12))).decide()[1] == [LEARNED])
    check("...not if they're clearly worse with Qwen on top", points(base, good, qwen="rrnnnnnnnn").decide()[1] == [])
    text = strip("\n".join(score.report(outcome(old="rrrunwwnnn", new=base, votes=good, none="rrrrruuuww", stasis=base))))
    check("the table has every version, and what that means for you", all(k in text for k in (MAIN, START, VOTES, NO_QWEN, "What that means for you", "✅ Real", "🟡 Not proven")), text)
    check("a bar means something: how often it was right", score.bars(cases_of(4), {f"q{n}": Shown((), r, 0, "", b) for n, (r, b) in enumerate(((1, 9), (3, 9), (1, 7), (None, 5)))})
          == ((0, 3, 0, 0), (4, 6, 0, 0), (7, 8, 1, 1), (9, 10, 1, 2)))


    o = outcome(old=base, new=base)
    check("a switch that wasn't tested stays how it is", replace(o, now=Settings(votes=3, wins=True, learned=(1.0,) * 7)).decide()[0] == Settings(votes=3, wins=True, learned=(1.0,) * 7)
          and replace(outcome(old=base, new=base, votes=base), now=Settings(votes=3, wins=True)).decide()[0] == Settings(wins=True))
    lost = lambda text: {c.q: Shown((), {"r": 1, "n": None}[x], 0, "", 8) for c, x in zip(o.cases, text * 100)}
    o = replace(o, results=o.results | {NO_QWEN: lost("rrrrrrnnnn")}, parts={"without gradient": lost("rrnnnnnnnn"), "without stasis": lost("rrrrrrnnnn"), "without cabinet": lost("rrrrrrrrrn")})
    told = "\n".join(score.meaning(o))
    check("your stack, part by part: what clearly helps, what can be luck", "clearly help: gradient" in told and "What these parts add by themselves: stasis" in told, told)
    check("...a part that's in the way is only said, never switched off: it's your stack", "better without: cabinet" in told and "It's your stack" in told and not o.decide()[0].off and "without gradient" in "\n".join(score.report(o)), told)
    whole = replace(outcome(old=base, new=good), results=outcome(old=base, new=good).results | {R2_run.V9: lost("rrrrnnnnnn"), R2_run.BLIND: lost("rrrrrrrrnn"), R2_run.UNCHECKED: lost("rrrrrrrrrr")})
    told = "\n".join(score.meaning(whole))
    check("the whole stack against a part of it, and the self-check", "Your whole stack helps" in told and "Showing Qwen the evidence: that it helps" in told and "The self-check makes it worse" in told, told)
    check("nobody's stack is called old in anything you read", not re.search(r"\bold\b|\bnew engine\b", "\n".join(score.report(whole) + score.everything(replace(whole, texts={1: "yes"}))).lower()))


def the_learning():
    print("\nR4. Learning the points")
    random.seed(1)
    true, data = (-1.5, 0.9, 0.2, -0.1, 0.3, -1.2, 1.5), []
    for _ in range(4000):
        e = learn.as_learned((random.random(), random.randint(0, 1), random.choice((0, 0, 1, 2)), random.randint(0, 1), int(random.random() < 0.1), random.random()))
        total = true[0] + sum(a * b for a, b in zip(true[1:], e))
        data.append((e, float(random.random() < 1 / (1 + 2.718281828 ** -total)), 1.0))
    got = learn.fit(data)
    check("it finds the real numbers back", all(abs(a - b) < 0.25 for a, b in zip(got, true)), [round(x, 2) for x in got])
    check("with almost nothing to learn from, it stays at my guesses", all(abs(a - b) < 0.2 for a, b in zip(learn.fit(data[:1]), learn.GUESS)))
    same = [(e, r, w) for e, r, w in data if not e[4]][:800]
    check("evidence it never saw keeps its guess", abs(learn.fit(same)[5] - learn.GUESS[5]) < 1e-6)
    cs = [make.Case(f"q{i}", make.NEVER if i % 5 == 0 else make.FEEL, f"g{i}", frozenset({1})) for i in range(200)]
    seen = {}
    real, learn.fit = learn.fit, lambda d, **k: (seen.setdefault(len(seen), len(d)), (1.0,) * 7)[1]
    stack = lambda i: type("S", (), {"evidence": (0.5, 0, 0, 0, 0, 0.5), "top": type("T", (), {"item": i})()})()
    fights = {c.q: [type("F", (), {"stacks": [stack(1)]})()] for c in cs}
    halves = learn.halves(cs, fights)
    learn.fit = real
    check("every half is learned from the other half only", set(halves) == {0, 1} and seen[0] == sum(make.side(c) != 0 for c in cs) and seen[1] == sum(make.side(c) != 1 for c in cs), (seen, len(cs)))
    check("too little to learn from: no learned points", learn.halves(cs[:12], fights) == {})

    judged = type("J", (), {"get": lambda s, q, t: {"i like tea": True, "nice stream": False}.get(t) if q == "what do you drink?" else None})()
    key = type("K", (), {"data": {"x": {"question": "what do you eat?", "right": [["0x01:0001", "I eat rice"]], "wrong": [["0x01:0002", "nice stream"]]}}})()
    rows = [{"text": t} for t in ("i like tea", "nice stream", "i eat rice", "hello")]
    marks = learn.your_marks(rows, judged, key, ["what do you drink?", "who are you?"])
    check("your own marks and corrections are found back", marks == {"what do you drink?": ({0}, {1}), "what do you eat?": ({2}, {1})}, marks)
    fight = lambda **bars: [type("F", (), {"stacks": [type("S", (), {"points": p, "chance": None, "trust": 0, "hits": [type("H", (), {"item": int(k[1:])})()]})() for k, p in bars.items()]})()]
    check("does your right line have the fuller bar?", learn.agrees({"q": ({0}, {1, 2})}, {"q": fight(r0=7, r1=3, r2=7)}) == (1.5, 2) and learn.agrees({"q": ({0}, {1})}, {"q": []}) == (0, 0))


def the_sheet(tmp):
    print("\nR5. The blind sheet")
    o = outcome(6, old="uwnruu", new="rwuunn")
    o = replace(o, cases=[replace(c, q=c.q, kind=make.NEVER if n == 5 else c.kind) for n, c in enumerate(o.cases)])
    text, tags = "\n".join(blind.sheet(o)), blind.tags(o)
    check("only lines the rules can't judge for sure, once each", len(tags) == 5 and not any(r == 1 for _, r in tags.values()) and "6a" not in tags, tags)
    check("it doesn't say who found what", not any(x in text for x in (MAIN, START, "Winter", "engine")), text)
    many = score.Outcome([make.Case(f"q{n}", make.FEEL, "x", frozenset({1}), None) for n in range(60)],
                         {MAIN: {f"q{n}": Shown((100 + n,), 100 + n) for n in range(60)}, START: {f"q{n}": Shown((900 + n,), 900 + n) for n in range(60)}})
    first = sum(rows[0] < 900 for _, _, rows in blind.open_lines(many))
    check("...also not by the order of the lines", 15 <= first <= 45, first)
    f = blind.apply(o, "3a, 1A")
    check("marked = right, not marked = wrong, nothing left open", [score.mark(c, f.results[START][c.q]) for c in f.cases][:4] == [score.RIGHT, score.WRONG, score.RIGHT, score.WRONG]
          and sum(score.count(f.cases, f.results[MAIN], score.UNKNOWN)) == 0 and f.judged and not o.judged, [score.mark(c, f.results[START][c.q]) for c in f.cases])
    try:
        blind.apply(o, "9z")
        strange = False
    except ValueError as e:
        strange = "9z" in str(e)
    check("a mark that isn't on the sheet is noticed", strange)
    o = replace(o, judge=(0.5,) * 8, where={"q0": R2_run.READ}, points={"guess": o.results[MAIN]}, learned=(0.5,) * 7, marks=((1.0, 2), (2.0, 2)), qwen={"main": "x"}, broke=["y"])
    blind.save(o, tmp / "sheet")
    back = blind.load(tmp / "sheet")
    check("saved and opened again: exactly the same", back == replace(o, texts=back.texts) and back.texts == o.texts and blind.tags(back) == tags)
    kept = json.loads((tmp / "sheet" / blind.LAST).read_text())
    kept["results"] = {{MAIN: "old Winter (main.py)", START: "new engine"}.get(k, k): v for k, v in kept["results"].items()}
    kept = {k: v for k, v in kept.items() if k not in ("parts", "learned_on", "now")}
    (tmp / "sheet" / blind.LAST).write_text(json.dumps(kept))
    check("...also one that was saved before v10, and it gets its real names", {MAIN, START} <= set(blind.load(tmp / "sheet").results))
    note, about = Pick("0x02:0001", "opera makes me quokka happy"), {5: "opera", 4: "skiing"}
    noted = replace(o, cases=[replace(c, kind=make.NEVER if n in about else c.kind, group=about.get(n, c.group)) for n, c in enumerate(o.cases)], pool=[])
    noted = replace(noted, results=o.results | {NOTES: {c.q: Shown((note, 1), note, 1, "", 8) for c in o.cases}}, texts=o.texts | {note: note.words})
    blind.save(noted, tmp / "noted")
    back, kept = blind.load(tmp / "noted"), "".join(f.read_text() for f in (tmp / "noted").iterdir())
    marks = lambda x: {k: [score.mark(c, got[c.q]) for c in x.cases] for k, got in x.results.items()}
    check("a note won: the run can still be saved, and opened again it has the same score", marks(back) == marks(noted) and marks(noted)[NOTES][4:] == [score.WRONG, score.UNKNOWN]
          and back.results[NOTES][o.cases[0].q].rows[0].addr == note.addr, marks(back)[NOTES])
    check("...and what's in your notes is in neither file, so it can't end up in a chat", "quokka" not in kept and blind.tags(noted) == blind.tags(replace(noted, results=o.results)) and blind.tags(noted), kept[-300:])


def the_practice():
    print("\nJ3. Practice for the tiny judge")
    import numpy as np
    luck = np.random.default_rng(1)
    def questions(n, clue):                                  # 10 lines each. The right one is where this clue is highest
        out = []
        for _ in range(n):
            x = luck.normal(size=(10, len(settings.JUDGE)))
            out.append((x, np.arange(10) == int(np.argmax(x[:, clue] + luck.normal(size=10) * 0.3))))
        return out
    good = lambda w, qs: sum(y[int(np.argmax(J2_judge.chances(w, x)))] for x, y in qs) / len(qs)
    w, unseen = J3_practice.fit(questions(50, 2)), questions(200, 2)
    check("it learns which number matters, also for questions it never saw", good(w, unseen) > 0.65 > 0.3 > good(J2_judge.START, unseen), (good(w, unseen), good(J2_judge.START, unseen), w))
    w = J3_practice.fit(questions(50, 0))
    check("if the small reading model is right already, it keeps listening to it", good(w, questions(200, 0)) > 0.65 and w[0] > max(abs(v) for v in w[1:]), w)
    few = {f"q{n}": s for n, s in enumerate(questions(14, 2))}
    check("too few good questions: it doesn't learn anything", J3_practice.learn(cases_of(14), few) == () and J3_practice.halves(cases_of(14), few) == {})
    o = outcome(40, old="r", new="r")
    sure = replace(o, results=o.results | {ALONE: {c.q: Shown((1,), 1 if n < 27 else 3, 0, "", 8, 0.9) for n, c in enumerate(o.cases)}})
    check("its % is checked against what was right", "80-100%: right 27 of 40" in "\n".join(score.honest(sure)), score.honest(sure))
    o = replace(outcome(40, new="rnuw"), where={c.q: R2_run.READ if n % 4 == 1 else R2_run.BEST for n, c in enumerate(cases_of(40))})
    told = "\n".join(score.misses(o))
    check("misses are counted where they happened", f"0  {R2_run.NEVER}" in told and f"10  {R2_run.READ}" in told and f"20  {R2_run.BEST}" in told and "30 times" in told, told)
    win = replace(outcome(100, old="rn", new="rn"), judge=(1.0,) * 8)
    win.results[JUDGE] = outcome(100, new="r").results[START]
    check("it wins clearly: it's switched on, with the numbers it learned", win.decide()[1] == [JUDGE] and win.decide()[0].judge == (1.0,) * 8, win.decide())
    win.results[JUDGE] = win.results[START]
    check("it doesn't: it stays off", win.decide()[1] == [] and win.decide()[0].judge == ())


class Judge:
    """A stand-in reranker that knows the right lines, most of the time."""
    device = "cpu"

    def __init__(self, cases, rows):
        self.n, self.right = 0, {}
        self.at = {r["text"]: i for i, r in enumerate(rows)}
        for c in cases:
            t = thalamus.route(__import__("test_stack.brain.thought", fromlist=["Thought"]).Thought(c.q), NOW)
            self.right.setdefault(t.clean, set()).update(c.right)

    def scores(self, q, texts):
        self.n += len(texts)
        return [0.9 if self.at.get(x.split("\n(said")[0]) in self.right.get(q, ()) else 0.1 + int(hashlib.md5((q + x).encode()).hexdigest()[:4], 16) / 200000 for x in texts]


class Qwen:
    """A stand-in chat model that picks right lines."""
    def __init__(self, name, cases, rows, stop_after=None):
        self.model_name, self.cases, self.n, self.stop = name, {c.q: c for c in cases}, 0, stop_after
        self.text = {i: {" ".join(r["text"].split())[:220], cosmetic(r["text"])} for i, r in enumerate(rows)}

    def chat_json(self, m, schema, max_tokens=0, temperature=0):
        self.n += 1
        if self.stop and self.n > self.stop:
            raise KeyboardInterrupt
        user = re.sub(r"  \(evidence [^)]*\)$", "", m[1]["content"], flags=re.M)
        if "check" in schema["properties"]:
            return json.dumps({"check": [1] * len(re.findall(r"^\[\d+\] ", user, re.M))})
        asked = re.search(r"Question: (.*)", user).group(1)    # for "in july" he only hears the question without the month
        right = self.cases[asked].right if asked in self.cases else {r for q, c in self.cases.items() if q.startswith(asked[:-1] + " in ") for r in c.right}
        good = [int(n) for n, t in re.findall(r"^\[(\d+)\] (.*)$", user, re.M) if any(t in self.text[i] for i in right)]
        return json.dumps({"pick": good[:3], "style": 1, "direct": True} if "style" in schema["properties"] else {"pick": good[:3]})


def files_of(w):
    return {str(p): hashlib.md5(p.read_bytes()).hexdigest() for d in (w.tmp / "storage", w.tmp / "graph", w.data) for p in d.rglob("*") if p.is_file()} | {
        str(w.path): hashlib.md5(w.path.read_bytes()).hexdigest()}


def the_whole_thing(w):
    print("\nThe whole test, from start to finish")
    b = brain_for(w, reranker=object())
    remember_vectors(b.senses.embedder)
    rows, before = b.h.store.rows, files_of(w)
    cases = run.questions(b.h.store, b.c, b.book.by_message())
    check("there's something to ask", len([c for c in cases if c.kind != make.NEVER]) >= 30, len(cases))
    def new_test(folder, main=None, other=None, judge=None, most=60):
        judge = judge or Judge(cases, rows)
        arena = R2_run.Arena(b, Reader(judge, Book(w.tmp / folder / "saved.db")), NOW, w.tmp / folder / "none.json")
        qwens = {"main": main or Qwen("qwen3.5:9b", cases, rows), "other": other or Qwen("qwen3.5:4b", cases, rows)}
        return run.TruthTest(arena, cases, qwens.get, most, {"what happened with the bike?": ({0}, {1})}), judge, qwens
    J3_practice.LEAST = 5                                    # this chat is tiny
    t, judge, qwens = new_test("full")
    o = t.run()
    whole = qwens["main"].n
    want = {MAIN, START, R2_run.V9, R2_run.BLIND, R2_run.UNCHECKED, ONE_ROUND, VOTES, STASIS, ONCE, NOTES, WINS, NO_QWEN, ALONE, JUDGE, V7, "Qwen 4B, not 9B"}
    check("every version answered every question", want <= set(o.results) and not o.stopped and all(set(got) >= {c.q for c in o.cases} for got in o.results.values()), (list(o.results), o.stopped))
    check("every part of your stack was switched off once, on every question", set(o.parts) == set(R2_run.PARTS) and all(set(got) == {c.q for c in t.out.pool} for got in o.parts.values())
          and all(s.asked == 0 for got in o.parts.values() for s in got.values()))
    differ = {name: sum(got[q] != o.results[NO_QWEN][q] for q in got) for name, got in o.parts.items()}
    check("...and that's real: without a part, the bars are different", sum(map(bool, differ.values())) >= 3, differ)
    yes_no = [c for c in o.cases if c.kind == make.YESNO]
    check("yes / no questions are in it too, and she's right about most of them", len(yes_no) >= 5 and o.right(START, yes_no) >= len(yes_no) * 0.8, (o.right(START, yes_no), len(yes_no), [(c.q, o.results[START][c.q]) for c in yes_no if score.mark(c, o.results[START][c.q]) != score.RIGHT][:5]))
    check("...and that's not by chance: notes are really off in the others", not t.arena.engine(None).set.notes and t.arena.engine(None, notes=True).set.notes)
    ex = t._with_wins(t.arena.engine(None, Settings(wins=True)))
    group, side = {c.q: c.group for c in t.out.pool}, {c.q: make.side(c) for c in t.out.pool}
    pairs = [(c, w) for c in o.cases for w in ex._examples(c.q)]
    check("past wins: the examples are never about the same thing as the question", pairs and all(side[q] != make.side(c) and group[q] != c.group for c, (q, _) in pairs))
    check("...and the other versions get none", not t.arena.engine(None)._examples(o.cases[0].q))
    check("only that one version has your notes, so the others are about your messages alone", b.h.is_note.any() and all(not isinstance(s.first, Pick) for k, got in o.results.items() if k != NOTES for s in got.values()))
    check("the judge practiced, and every question is judged by numbers that never saw it", len(o.judge) == len(settings.JUDGE) and t.sides and all(
        t.unseen(c, {JUDGE}).judge == t.sides[make.side(c)] == J3_practice.learn([x for x in t.out.pool if make.side(x) != make.side(c)], t.practice) for c in o.cases))
    check("...also when it's tested together with other switches", t.unseen(o.cases[0], {JUDGE, VOTES}).judge == t.sides[make.side(o.cases[0])] and t.unseen(o.cases[0], {JUDGE, VOTES}).votes == 3)
    check("the judge alone never asks Qwen, and says how sure it was", all(s.asked == 0 for s in o.results[ALONE].values()) and any(s.sure for s in o.results[ALONE].values()))
    lost = [c for c in o.cases if c.right and score.mark(c, o.results[START][c.q]) != score.RIGHT]
    told = score.misses(replace(o, where={c.q: R2_run.READ for c in o.cases if c.right}))
    check("every miss says where the right line got stuck", set(o.where) == {c.q for c in o.cases if c.right} and set(o.where.values()) <= {R2_run.NEVER, R2_run.READ, R2_run.BEST}
          and f"{len(lost)}  {R2_run.READ}" in "\n".join(told), told)
    e = t.arena.engine(None)
    bike = {r for r, x in enumerate(rows) if "fell off" in x["text"]}
    e.answer("what happened with the bike?")
    check("...and that's true", R2_run.where(e, bike) in (R2_run.BEST, R2_run.READ) or not bike)
    case, words = next(c for c in o.cases if c.kind != make.NEVER), Pick("0x02:0001", "opera is loud")
    never = make.Case("what do you think about opera?", make.NEVER, "opera", frozenset())
    from_a_note = R2_run.Shown((words,), words)
    check("a note as the answer: the rules can't tell, unless it's about something else", score.mark(case, from_a_note) == score.UNKNOWN == score.mark(never, from_a_note)
          and score.mark(replace(never, group="skiing"), from_a_note) == score.WRONG)
    lose = replace(o, results=o.results | {NOTES: {c.q: R2_run.Shown((), None) for c in o.cases}})
    check("notes only go out of the fight if they clearly get in the way", o.decide()[0].notes == (o.switch(NOTES).says != score.WORSE) and lose.decide()[0].notes == (lose.switch(NOTES).says != score.WORSE))
    check("the real loop ran, it never broke", not o.broke, o.broke)
    check("Winter's data and your messages are exactly the same as before", files_of(w) == before)
    plain = TransportModel(b.c, EvidenceSearch(b.h.store, w.emb, b.c.evidence_k), llm=Qwen("x", cases, rows))
    differ = [c.q for c in o.cases if tuple(plain.answer(c.q).used_ids) != o.results[MAIN][c.q].rows]
    check("main.py in the test picks exactly what the real main.py picks", not differ, differ)
    check("without Qwen, he really isn't asked. main.py asks 3 times", all(o.results[NO_QWEN][c.q].asked == 0 for c in o.cases) and max(o.results[MAIN][c.q].asked for c in o.cases) == 3)
    from T5_answer_key import FILE as YOURS
    normal = R2_run.Arena.__init__.__defaults__[-1]
    check("your corrections aren't used, that would be cheating", len(t.arena.wheel.key) == 0 and not (w.tmp / "full" / "none.json").exists()
          and YOURS not in (t.arena.wheel.key.path, normal) and not normal.exists())

    folder, file = w.tmp / "full", w.tmp / "set.json"
    settings.save(Settings(votes=3), "from before", file)
    old_file = file.read_text()
    _, shown = quiet(run.finish, o, folder, file)
    check("it shows the table and says what was switched", "What that means for you" in shown and "🔧" in shown and MAIN in shown, shown)
    check("the switches are written, with what a bar meant", settings.load(file).bars and settings.load(file).votes == (3 if VOTES in o.decide()[1] else 1), file.read_text())
    check("undo puts back exactly what was there", "back to how they were" in run.undo(file, folder) and file.read_text() == old_file and "no test to undo" in run.undo(file, folder))
    run.switch(o, file, folder)
    run.switch(o, file, folder)
    run.undo(file, folder)
    check("...also after two tests in a row", file.read_text() == old_file)
    check("stopped after main.py and start.py were done: still nothing is switched", "Nothing was switched" in run.switch(replace(o, stopped="you stopped it"), file, folder)[0] and file.read_text() == old_file)
    kept = "".join((folder / f).read_text() for f in ("table.txt", "answers.txt", "runs.jsonl"))
    check("no IP or city in anything it writes", IP not in kept and "Springfield" not in kept and MAIN in kept)

    alone, file2 = w.tmp / "alone", w.tmp / "set2.json"
    switch, touched = run.switch, []
    run.switch = lambda *a, **k: touched.append(a) or []
    _, shown = quiet(run.finish, o, alone, file2, "mark1")
    run.switch = switch
    d = run.R6_ask.read(alone)
    check("she ran it alone: nothing on screen, nothing switched, the score is waiting for you", not touched and not shown.strip() and d["scores"] == [o.right(START), o.right(MAIN), len(o.cases)] and d["mark"] == "mark1"
          and (d["ask"] == bool(o.decide()[1])) and settings.load(file2).votes == 1 and (alone / "table.txt").exists(), d)
    check("...and a stopped one leaves nothing", (quiet(run.finish, replace(o, stopped="you stopped it"), w.tmp / "alone2", file2, "m"), run.R6_ask.read(w.tmp / "alone2"))[1] is None)

    t, judge, qwens = new_test("half", Qwen("qwen3.5:9b", cases, rows, stop_after=80))
    o1 = t.run()
    check("you stop it halfway: what's finished is still there, and nothing is switched", o1.stopped == "you stopped it" and "Nothing was switched" in run.switch(o1, file, w.tmp / "half")[0] and file.read_text() == old_file, o1.stopped)
    check("...and it says so", "Not finished" in "\n".join(score.report(o1)))
    t, judge, qwens = new_test("half")
    o2 = t.run()
    same = all(o2.results[k] == o.results[k] for k in o.results)
    check("run it again: it goes on where it was, and the answers are the same", not o2.stopped and judge.n == 0 and same and qwens["main"].n == whole - 80, (judge.n, same, qwens["main"].n, whole))
    t, judge, qwens = new_test("half")
    t.run()
    check("a third time asks nobody anything", judge.n == 0 and qwens["main"].n == 0 and qwens["other"].n == 0, (judge.n, qwens["main"].n))

    class LikesNotes(Judge):
        def scores(self, q, texts):
            return [0.97 if x.split("\n(said")[0] not in self.at else s for x, s in zip(texts, super().scores(q, texts))]
    t, *_ = new_test("noted", judge=LikesNotes(cases, rows), most=20)
    o5, folder5 = t.run(), w.tmp / "noted"
    won = [s.first for s in o5.results[NOTES].values() if isinstance(s.first, Pick)]
    quiet(run.finish, o5, folder5, w.tmp / "set5.json", "mark5")
    blind.save(o5, folder5)
    back = blind.load(folder5)
    _, shown = quiet(run.finish, blind.apply(back, next(iter(blind.tags(back)), "")), folder5, w.tmp / "set5.json")
    kept = b"".join(f.read_bytes() for f in folder5.iterdir()).decode("utf-8", "ignore")
    check("notes win in the whole test: it still ends well, also with marks from the sheet", won and not o5.stopped and not o5.broke and "What that means for you" in shown
          and all(score.count(back.cases, back.results[k], x) == score.count(o5.cases, o5.results[k], x) for k in o5.results for x in (score.RIGHT, score.WRONG, score.UNSURE)), (len(won), o5.broke))
    check("...and none of the files it leaves has a line from a note", not [p for p in won if p.words in kept], [p.words for p in won if p.words in kept][:2])

    class Online:                                            # a stand-in for the online picker, better than nobody
        def __init__(self, local, broke=False):
            self.local, self.broke, self.model_name, self.n, self.spent = local, broke, "Span-02" if broke else "MiniMax M3", 0, "10 tokens, $0.0001"
        def chat_json(self, *a, **k):
            self.n += 1
            if self.broke:
                raise RuntimeError("no credits")
            return self.local.chat_json(*a, **k)
    t, *_ = new_test("online", most=20)
    t.online = {"MiniMax M3 picks": Online, "Span-02 picks": lambda local: Online(local, True)}
    slow, run.Asked = run.Asked, lambda llm, book, tries=3, wait=0: slow(llm, book, tries, 0)
    try:
        o6 = t.run()
    finally:
        run.Asked = slow
    check("an online picker gets the same questions, alone and together with Qwen, and one that stops doesn't stop the test", not o6.stopped and {"MiniMax M3 picks", "MiniMax M3 and Qwen", "Qwen 4B, not 9B"} <= set(o6.results)
          and not any(k.startswith("Span-02") for k in o6.results)
          and "tokens" in t.used["MiniMax M3 picks"] and "no credits" in t.used["Span-02 picks"], (list(o6.results), t.used))
    both = o6.results["MiniMax M3 and Qwen"]
    check("...together they're both really asked", max(s.asked for s in both.values()) >= 2 and o6.right("MiniMax M3 and Qwen") >= o6.right(START) - 1, (o6.right("MiniMax M3 and Qwen"), o6.right(START)))
    check("without --online nothing is sent", new_test("offline")[0].online == {} and "online" not in Path(paths.ALONE / "night.py").read_text().replace("--online", "online"))

    t, *_ = new_test("none")
    t.get_qwen = lambda which: None
    o3 = t.run()
    check("Qwen isn't running: it says so and switches nothing", "Qwen isn't running" in o3.stopped and "Nothing was switched" in run.switch(o3, file, w.tmp / "none")[0])
    t, *_ = new_test("only")
    t.get_qwen = lambda which: Qwen("qwen3.5:9b", cases, rows) if which == "main" else None
    o4 = t.run()
    check("no second Qwen: the rest still works", not o4.stopped and not any("4B" in k for k in o4.results))
    left = run.Left(10, [3, 1])
    for _ in range(10):
        left.read(6.0)
    check("it says about how long it takes", str(run.Left(100, [100])) == "about 3 min left" and str(run.Left(1, [])) == "almost done" and left.per_read > 5, str(left))


def busy_windows(tmp):
    print("\nOther windows")
    sys.path.append(str(paths.ALONE))
    import A1_wake
    proc = tmp / "proc"
    def program(pid, *args):
        (proc / str(pid)).mkdir(parents=True)
        (proc / str(pid) / "cmdline").write_bytes("\0".join(args).encode() + b"\0")
        (proc / str(pid) / "cwd").symlink_to(paths.ROOT)
    program(11, "python", "decision-model-branch/start.py")
    program(12, "python", "truth-test/run.py")
    check("the test sees that her chat is open, and says which window", "decision-model-branch/start.py" in A1_wake.other_programs(proc, ("start.py",)), A1_wake.other_programs(proc, ("start.py",)))
    program(20, "/usr/local/bin/ollama", "serve")
    program(21, "/usr/local/lib/ollama/llama-server", "--model", "qwen")
    program(22, "llama-server", "--model", "qwen")
    (proc / "22" / "status").write_text("Name:\tllama-server\nPPid:\t20\n")
    check("Ollama runs Qwen in a llama-server of its own: that's no other window", "llama-server" not in A1_wake.other_programs(proc), A1_wake.other_programs(proc))
    program(23, "/home/viewer1/dory/bin/llama-server", "-m", "dory")
    (proc / "23" / "status").write_text("Name:\tllama-server\nPPid:\t1\n")
    check("...but Dory's is", "llama-server" in A1_wake.other_programs(proc))
    shutil.rmtree(proc / "23")
    def says(busy, qwens):
        old = run.open_now, run.qwens
        run.open_now, run.qwens = lambda: busy, qwens
        try:
            run.test(10)
        except SystemExit as e:
            return str(e)
        finally:
            run.open_now, run.qwens = old
    check("another window is open: it stops before it starts, and names it", "autonomous/start.py is open" in says(["autonomous/start.py"], lambda: 1 / 0))
    check("Ollama isn't running: you hear that right away", "Ollama isn't running" in says([], lambda: 1 / 0))
    check("she waits with her own jobs while the test runs, but not for her chat window", A1_wake.other_programs(proc) == ["run.py"], A1_wake.other_programs(proc))


if __name__ == "__main__":
    random.seed(9)
    things = "coffee soda yogurt pizza burrito hiking rain sushi kombucha chess guitar camera laptop garden soup traffic".split()
    chat, day = [], 0
    def add(text):
        global day
        day += 1
        chat.append((text, f"2025-{5 + day // 28 % 7:02d}-{day % 28 + 1:02d} {8 + day % 12:02d}:00:00"))
    for n, x in enumerate(things):
        add(f"i {'love' if n % 2 else 'hate'} {x}")
        for y in ("saw some {} at the store", "someone asked me about {} today", "the {} thing again"):
            add(y.format(x))
    for y in ("i bought a new {}", "i ate {} last night", "i miss {} so much", "i watched a {} video", "i played {} with my cousin", "i went to the {} place", "i lost my {}", "i found {} online",
              "i need a {} asap", "i want a {} now", "i forgot my {} again", "i made a {} once"):
        for x in random.sample(things, 3):
            add(y.format(x))
    world_ = world(CHAT + chat)
    quiet(run_setup, world_)
    the_questions()
    the_memory(world_.tmp)
    the_score()
    the_learning()
    the_sheet(world_.tmp)
    the_practice()
    the_whole_thing(world_)
    busy_windows(world_.tmp)
    print(f"\n{len(PASSED)} passed, {len(FAILED)} failed")
    sys.exit(1 if FAILED else 0)
