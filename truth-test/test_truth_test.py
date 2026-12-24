#!/usr/bin/env python
"""Checks the truth test itself. No AI, no downloads, only made-up messages.   python truth-test/test_truth_test.py"""
import hashlib
import json
import random
import re
import sys
from dataclasses import replace
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "decision-model-branch"))
import paths                                                 # noqa: F401  first: it makes everything else findable

sys.path.insert(0, str(HERE))
import R1_make as make
import R2_run
import R3_score as score
import R4_learn as learn
import R5_sheet as blind
import run
import settings
from core.colors import strip
from R2_run import LEARNED, NEW, NO_QWEN, OLD, ONE_ROUND, STASIS, VOTES, Shown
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
    fits = R2_run.goes_to_her_search(world_.config)
    check("every question really goes to her search", all(fits(q) for q in cases), [q for q in cases if not fits(q)])
    check("yes / no, tools and small talk are left out", not any(fits(q) for q in ("do you like soda?", "coffee or tea?", "how many times did i say soda?", "good morning")))
    many = [make.Case(f"q{n}", k, f"g{n // 2}", frozenset({n})) for n in range(400) for k in [list(make.SHARE)[n % 4]]]
    table = make.choose(many, 100)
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
    names = {"old": OLD, "new": NEW, "one": ONE_ROUND, "votes": VOTES, "stasis": STASIS, "learned": LEARNED, "none": NO_QWEN, "both": score.TOGETHER}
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
    two = lambda a, b, limit=score.SURE: score.against(cases_of(100), *(outcome(old=a, new=b).results[k] for k in (OLD, NEW)), limit).says
    check("clearly more right answers: better. The other way around: worse", two("rrrrrnnnnn", "rrrrrrrrnn") == score.BETTER and two("rrrrrrrrnn", "rrrrrnnnnn") == score.WORSE)
    check("the same right answers, but clearly fewer wrong ones: better", two("rrrrrwwwnn", "rrrrrnnnnn") == score.BETTER)
    check("more right, but also more wrong: mixed, never sold as better", two("rrrrrnnnnn", "rrrrrrrrww"[:10]) == score.MIXED, two("rrrrrnnnnn", "rrrrrrrrww"))
    check("a small gap is luck", two("rrrrrnnnnnrrrrrnnnnn", "rrrrrnnnnnrrrrrrnnnn") == score.LUCK)
    check("a switch needs stronger proof than old against new", two("r" * 50 + "n" * 50, "r" * 60 + "n" * 40) == score.BETTER and two("r" * 50 + "n" * 50, "r" * 59 + "n" * 41, 0.001) == score.LUCK)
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
    check("old Winter wins: nothing is switched on, and it says to use her", o.decide()[0] == Settings() and "python main.py" in "\n".join(score.meaning(o)))
    o = outcome(20, old="rrrnnnnnnn", new="rrrrrrrrrr", votes=good)
    check("too few questions: it decides nothing", o.decide()[1] == [] and "can't decide" in "\n".join(score.meaning(o)))
    o = outcome(old="rrrnnnnnnn", new=base, votes=good, stasis="rrrrrrrrrn", both="rrrrrrnnnn")
    check("two things help, but not together: only the best one", o.decide()[1] == [STASIS], o.decide())
    o = outcome(old="rrrnnnnnnn", new=base, votes=good, stasis="rrrrrrrrrn", both="rrrrrrrrrr")
    check("...and together they're best: both", set(o.decide()[1]) == {VOTES, STASIS} and o.decide()[0] == Settings(votes=3, stasis=True) and o.decide()[2] == score.TOGETHER)

    def points(guess, new, marks=(), qwen=None):
        o = outcome(old="rrrnnnnnnn", new=base, **({"learned": qwen} if qwen else {}))
        x = outcome(old=guess, new=new)
        return replace(o, points={"guess": x.results[OLD], "learned": x.results[NEW]}, learned=(1.0,) * 7, marks=marks)
    check("learned points: on, if they're clearly better on questions they never saw", points(base, good).decide()[0].learned == (1.0,) * 7)
    check("...not if it can be luck", points(base, "rrrrrrnnnn").decide()[1] == [] or score.against(cases_of(100), *points(base, "rrrrrrnnnn").points.values(), score.SURE).says == score.BETTER)
    check("...not if your own marks say they're worse", points(base, good, ((9.0, 12), (7.0, 12))).decide()[1] == [] and points(base, good, ((9.0, 12), (9.5, 12))).decide()[1] == [LEARNED])
    check("...not if they're clearly worse with Qwen on top", points(base, good, qwen="rrnnnnnnnn").decide()[1] == [])
    text = strip("\n".join(score.report(outcome(old="rrrunwwnnn", new=base, votes=good, none="rrrrruuuww"))))
    check("the table has every version, and what that means for you", all(k in text for k in (OLD, NEW, VOTES, NO_QWEN, "What that means for you", "✅ Real", "🟡 Not proven")), text)
    check("a bar means something: how often it was right", score.bars(cases_of(4), {f"q{n}": Shown((), r, 0, "", b) for n, (r, b) in enumerate(((1, 9), (3, 9), (1, 7), (None, 5)))})
          == ((0, 3, 0, 0), (4, 6, 0, 0), (7, 8, 1, 1), (9, 10, 1, 2)))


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
    check("it doesn't say who found what", not any(x in text for x in (OLD, NEW, "Winter", "engine")), text)
    many = score.Outcome([make.Case(f"q{n}", make.FEEL, "x", frozenset({1}), None) for n in range(60)],
                         {OLD: {f"q{n}": Shown((100 + n,), 100 + n) for n in range(60)}, NEW: {f"q{n}": Shown((900 + n,), 900 + n) for n in range(60)}})
    first = sum(rows[0] < 900 for _, _, rows in blind.open_lines(many))
    check("...also not by the order of the lines", 15 <= first <= 45, first)
    f = blind.apply(o, "3a, 1A")
    check("marked = right, not marked = wrong, nothing left open", [score.mark(c, f.results[NEW][c.q]) for c in f.cases][:4] == [score.RIGHT, score.WRONG, score.RIGHT, score.WRONG]
          and sum(score.count(f.cases, f.results[OLD], score.UNKNOWN)) == 0 and f.judged and not o.judged, [score.mark(c, f.results[NEW][c.q]) for c in f.cases])
    try:
        blind.apply(o, "9z")
        strange = False
    except ValueError as e:
        strange = "9z" in str(e)
    check("a mark that isn't on the sheet is noticed", strange)
    o = replace(o, points={"guess": o.results[OLD]}, learned=(0.5,) * 7, marks=((1.0, 2), (2.0, 2)), qwen={"main": "x"}, broke=["y"])
    blind.save(o, tmp / "sheet")
    back = blind.load(tmp / "sheet")
    check("saved and opened again: exactly the same", back == replace(o, texts=back.texts) and back.texts == o.texts and blind.tags(back) == tags)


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
        user = m[1]["content"]
        right = self.cases[re.search(r"Question: (.*)", user).group(1)].right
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
    t, judge, qwens = new_test("full")
    o = t.run()
    whole = qwens["main"].n
    want = {OLD, NEW, ONE_ROUND, VOTES, STASIS, NO_QWEN, "Qwen 4B, not 9B"}
    check("every version answered every question", want <= set(o.results) and not o.stopped and all(set(got) >= {c.q for c in o.cases} for got in o.results.values()), (list(o.results), o.stopped))
    check("the real loop ran, it never broke", not o.broke, o.broke)
    check("Winter's data and your messages are exactly the same as before", files_of(w) == before)
    plain = TransportModel(b.c, EvidenceSearch(b.h.store, w.emb, b.c.evidence_k), llm=Qwen("x", cases, rows))
    differ = [c.q for c in o.cases if tuple(plain.answer(c.q).used_ids) != o.results[OLD][c.q].rows]
    check("old Winter in the test picks exactly what main.py picks", not differ, differ)
    check("without Qwen, he really isn't asked. Old Winter asks 3 times", all(o.results[NO_QWEN][c.q].asked == 0 for c in o.cases) and max(o.results[OLD][c.q].asked for c in o.cases) == 3)
    from T5_answer_key import FILE as YOURS
    normal = R2_run.Arena.__init__.__defaults__[-1]
    check("your corrections aren't used, that would be cheating", len(t.arena.wheel.key) == 0 and not (w.tmp / "full" / "none.json").exists()
          and YOURS not in (t.arena.wheel.key.path, normal) and not normal.exists())

    folder, file = w.tmp / "full", w.tmp / "set.json"
    settings.save(Settings(votes=3), "from before", file)
    old_file = file.read_text()
    _, shown = quiet(run.finish, o, folder, file)
    check("it shows the table and says what was switched", "What that means for you" in shown and "🔧" in shown and OLD in shown, shown)
    check("the switches are written, with what a bar meant", settings.load(file).bars and settings.load(file).votes == (3 if VOTES in o.decide()[1] else 1), file.read_text())
    check("undo puts back exactly what was there", "back to how they were" in run.undo(file, folder) and file.read_text() == old_file and "no test to undo" in run.undo(file, folder))
    run.switch(o, file, folder)
    run.switch(o, file, folder)
    run.undo(file, folder)
    check("...also after two tests in a row", file.read_text() == old_file)
    check("stopped after old and new were done: still nothing is switched", "Nothing was switched" in run.switch(replace(o, stopped="you stopped it"), file, folder)[0] and file.read_text() == old_file)
    kept = "".join((folder / f).read_text() for f in ("table.txt", "answers.txt", "runs.jsonl"))
    check("no IP or city in anything it writes", IP not in kept and "Springfield" not in kept and OLD in kept)

    alone, file2 = w.tmp / "alone", w.tmp / "set2.json"
    switch, touched = run.switch, []
    run.switch = lambda *a, **k: touched.append(a) or []
    _, shown = quiet(run.finish, o, alone, file2, "mark1")
    run.switch = switch
    d = run.R6_ask.read(alone)
    check("she ran it alone: nothing on screen, nothing switched, the score is waiting for you", not touched and not shown.strip() and d["scores"] == [o.right(NEW), o.right(OLD), len(o.cases)] and d["mark"] == "mark1"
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
    the_whole_thing(world_)
    busy_windows(world_.tmp)
    print(f"\n{len(PASSED)} passed, {len(FAILED)} failed")
    sys.exit(1 if FAILED else 0)
