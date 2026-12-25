#!/usr/bin/env python
"""Checks your stack on the pile, the two pickers, the self-check and "yes against no". No AI, no downloads, only made-up messages.

  python decision-model-branch/test_pile.py
"""
import json
import os
import sys
import threading
import time
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from paths import ROOT                                       # noqa: F401  first: it makes everything else findable

import S0_question
import S2_find
import S3_rank
import S4_bar
import S5_pick
import settings
import steplog
from core.colors import strip
from healing import H1_finish, H4_check
from only_picks import OnlyPicks
from picker import P1_choose, P2_minimax, P3_span, P5_both, P6_other
from retrieval.evidence_search import EvidenceSearch
from settings import Settings
from stack import E1_search, E2_graph, E4_stasis, E5_about, E6_pile, E7_sides
from test_engine import MORE, Qwen, Reader, raises, winter
from test_stack.brain.thought import Hit
from test_stack.test_brain_offline import CHAT, FAILED, NOW, PASSED, brain_for, check, run_setup, world
from tests.test_fixed_tests import quiet

answer = lambda out: out.split("🧭")[0].split("⏱")[0].strip()
first = lambda out: answer(out).split("\n")[0]


class Net:
    """A stand-in for an online picker. say = what it picks, or a function of the lines it gets."""
    NAME, KEY, JOBS, PRICE = "MiniMax M3", P2_minimax.KEY, ("line", "tool", "check"), P2_minimax.PRICE

    def __init__(self, say=(1,), grades=None, wait=0.0):
        self.say, self.grades, self.wait, self.got = say, grades, wait, []

    def ask(self, key, messages, schema, job, send=None):
        time.sleep(self.wait)
        text = messages[-1]["content"]
        self.got.append((job, messages))
        if isinstance(self.say, Exception):
            raise self.say
        lines = [x.split("] ", 1)[1] for x in text.split("\n\n")[-1].split("\n") if x.startswith("[")]
        if job == "check":
            return {"check": [next((n for part, n in (self.grades or {}).items() if part in x), 1) for x in lines]}, (100, 5)
        return {"pick": self.say(lines) if callable(self.say) else list(self.say)}, (400, 10)


def online(ad, net, both=True):
    ad.picker.name, ad.picker.service, ad.picker.key, ad.picker.both = "minimax", net, "x" * 20, both


def the_stack(w):
    print("\nE. Your stack on one pile")
    b = brain_for(w)
    q = "what happened with the bike?"

    def looked(question=q, on=Settings()):
        t = S2_find.start(b, question, NOW)
        S2_find.look(b, t, 1, on)
        return t
    t = looked()
    yours = EvidenceSearch(b.h.store, w.emb, w.config.evidence_k).search(q)
    check("your search and your 60/40 ranker: exactly the list main.py gets, in the same order", [c["idx"] for c in t.own] == [c["idx"] for c in yours] and yours
          and [round(c["combo"], 6) for c in t.own] == [round(c["combo"], 6) for c in yours])
    check("your graph is asked with the whole question, like in main.py", t.walk.get("evidence") and t.walk["evidence"][0]["text"] == b.graph.w.walk(q)["evidence"][0]["text"])
    check("...its best 3 are the ones that get a point for it", t.top3 == {b.h.same[c["idx"]] for c in yours[:3]} and len(yours) > 4)
    top = max(t.hits.values(), key=lambda h: h.score)
    check("one line can be found by every part, and it's one line on the pile", {"meaning", "rare words", "60/40", "PageRank"} <= set(top.found) and E6_pile.names([top])[:4] == ["vector", "gradient", "60/40", "PageRank"], top)
    count = lambda t, how: sum(how in h.found for h in t.hits.values())
    for part, how in (("gradient", "rare words"), ("60/40", "60/40"), ("PageRank", "PageRank")):
        check(f"{part} can be switched off, and then it's really gone", count(t, how) and not count(looked(on=Settings(off=(part,))), how))
    check("...without gradient, your 60/40 ranker doesn't get it either", all("gradient" not in c["found_by"] for c in looked(on=Settings(off=("gradient",))).own))
    july = looked("what did you do in july 2025?")
    days = {b.h.store.rows[c["idx"]]["ts"][:7] for c in july.own}
    check("you ask about a month: every part only brings lines from then", days == {"2025-07"} and all(b.h.items[i]["kind"] == "note" or b.h.store.rows[i]["ts"][:7] == "2025-07" for i in july.hits), days)

    real, b.graph.w.walk = b.graph.w.walk, lambda q: 1 / 0
    b.__dict__.pop("own_walks", None)
    broken = looked()
    b.graph.w.walk = real
    check("one part breaks: the others go on, and /details says which one", "ZeroDivisionError" in broken.broke.get("graph", "") and count(broken, "60/40") and any("graph broke" in x for x in E6_pile.show(b, broken, str)))
    b.__dict__.pop("own_walks", None)

    facts = {f["id"]: f for f in b.graph.w.facts}
    two = [i for i in facts if b.graph.w.fact_msgs.get(i)][:3]
    fake = {"evidence": [{"kind": "fact", "id": i, "n": n, "text": facts[i]["text"], "labels": ["lasting"]} for n, i in enumerate(two, 1)] + [{"kind": "viewer", "id": 1, "n": 9, "text": "x", "labels": []}],
            "path": {"steps": [(1, "fact", "start"), (3, "fact", "same thing")], "covered": [], "missing": []}}
    b.own_walks = {q: fake}
    t = S2_find.start(b, q, NOW)
    E2_graph.look(b, t)
    hop = [h.item for h in t.hits.values() if "Hopscotch" in h.found]
    check("Hopscotch: the facts on its path get a vote of their own, and a viewer's line never does", len(hop) == 2 and count(t, "PageRank") == 3 and "Hopscotch: [1] same thing → [3]" in "\n".join(E6_pile.show(b, t, str)), t.hits)
    t = S2_find.start(b, q, NOW)
    E2_graph.look(b, t, ("Hopscotch",))
    check("...and it can be switched off alone", not count(t, "Hopscotch") and count(t, "PageRank") == 3)
    keep = b.graph.w.fact_msgs.get(two[0])
    ids = sorted((m for m in b.h.by_id if isinstance(m, int)), key=lambda m: b.h.secs[b.h.by_id[m]])
    b.graph.w.fact_msgs[two[0]] = [ids[0], ids[-1], ids[1]]
    check("a fact you said more than once points to the newest time you said it", E2_graph.places(b, t, fake["evidence"][:1]) == [b.h.by_id[ids[-1]]])
    b.graph.w.fact_msgs[two[0]] = keep

    cabinet, b.cabinet = b.cabinet, type("Cabinet", (), {"ready": True, "link": lambda s, t: b.h.vote(t, "cabinet", [3]), "facts": lambda s, q: ("bikes", ["the blue one"])})()
    look = looked()
    check("your cabinet has a vote of its own, and /details names the drawer", "cabinet" in look.hits[3].found and "bikes.json" in "\n".join(E6_pile.show(b, look, str)))
    check("...and it can be switched off", not count(looked(on=Settings(off=("cabinet",))), "cabinet"))
    b.cabinet = cabinet
    b.graph.old, keep = True, b.graph.old
    b.__dict__.pop("own_walks", None)
    check("a graph from before your newest messages isn't used", E2_graph.walk(b, q) == {})
    b.graph.old = keep

    # what gets read
    lone = Hit(5, "a", 0.001, {"rare words": 3})
    crowd = [Hit(100 + n, "a", 1 - n / 1000, {"meaning": 6 + n, "60/40": 6 + n}) for n in range(60)]
    t = type("T", (), {"hits": {h.item: h for h in [lone] + crowd}})()
    first_look = S3_rank.to_read(b, t, [], 1)
    check("a line that only one part found is read too, if it's in the top 5 of that part", first_look[0] is lone and len(first_look) == S3_rank.PILE and lone not in S3_rank.to_read(b, t, [], 1, Settings(stack=False)))
    for h in first_look:
        h.judged = 0.1
    fresh = Hit(999, "a", 0.0001, {"links": 9})
    t.hits[999] = fresh
    second = S3_rank.to_read(b, t, [fresh], 2)
    check("the next round reads what's new, and then goes on down the pile", second[0] is fresh and len(second) == S3_rank.NEXT and second[1] is crowd[25], [h.item for h in second][:4])

    # the bar
    at = {x["text"]: i for i, x in enumerate(b.h.items)}
    bike = at["i fell off the blue bike and hurt my knee"]
    hit = lambda found, judged=0.8, i=bike: Hit(i, "a", 0, dict.fromkeys(found, 1), "", judged)
    t = type("T", (), {"top3": set(), "for_you": True, "stasis": None})()
    score = lambda found, judged=0.8, i=bike, **k: E6_pile.points(b, t, [hit(found, judged, i)], **k)[0]
    check("the bar: how well it answers, up to 5", [score((), x) for x in (0.0, 0.3, 0.5, 0.91)] == [0, 2, 2, 5])
    check("...one more for vector and gradient, one for your graph or cabinet", score(("meaning",)) == 4 and score(("meaning", "rare words")) == 5 and score(("meaning", "rare words", "PageRank", "Hopscotch", "cabinet")) == 6)
    t.top3 = {b.h.same[bike]}
    check("...one for your 60/40's top 3, for other days, and for winning again", score(("meaning",)) == 5 and score(("meaning",), days=3) == 6 and score(("meaning",), days=3, won=True) == 7)
    check("...two off when a newer message says the opposite. Never under 0 or over 10", score(("meaning",), newer="0x") == 3 and score((), 0.0, newer="0x") == 0
          and score(("meaning", "rare words", "PageRank"), 1.0, days=9, won=True) == 10)
    note = next(i for i in range(len(b.h.items)) if b.h.is_note[i])
    t.top3 = set()
    check("...one for a line you wrote down in a note", score(("meaning",), i=note) == score(("meaning",)) + 1)
    t.top3 = {b.h.same[note], b.h.same[bike]}
    check("...and also with everything together it stops at 10", score(("meaning", "rare words", "PageRank"), 1.0, note, days=9, won=True) == 10)
    keep = b.h.items[bike]
    b.h.items[bike] = keep | {"text": "u fell off the blue bike lol"}
    theirs = score(("meaning",))
    t.for_you = False
    check("...two off if it's about someone else, but only if you asked about yourself", (theirs, score(("meaning",))) == (3, 5))
    t.for_you, b.h.items[bike] = True, keep
    why = E6_pile.points(b, t, [hit(("meaning", "rare words", "PageRank"))])[1]
    check("...and it says why, with your names", why == ["match 0.80", "vector and gradient agree", "top 3 of your 60/40", "PageRank found it too"], why)
    check("what the pickers see behind a line is short", E6_pile.tag(8, [hit(("meaning", "rare words", "60/40", "PageRank"))]) == "(evidence 8/10, found by 4 searches)" and E6_pile.tag(3, [hit(("meaning",))]) == "(evidence 3/10, found by 1 search)")

    # stasis
    good = S2_find.start(b, q, NOW)
    new = S2_find.look(b, good, 1)
    b.focus.reranker = Reader({"fell off": 0.8}, 0.05)
    wheel = type("W", (), {"check": lambda s, c: type("V", (), {"result": "ok", "all": []})()})()
    best = S3_rank.rank(b, good, new, 1, wheel, {})
    f = S4_bar.fight(b, good, best, new, 1)
    good.stasis = good.stasis | {"passed": False}
    g = S4_bar.fight(b, good, best, new, 1)
    check("your stasis gate says they don't agree: a line needs one more point to win", f.winner.points == g.winner.points and (f.says == S4_bar.WINS or f.winner.points < S4_bar.FULL) and
          (g.says != S4_bar.WINS or g.winner.points > S4_bar.FULL or g.far_ahead), (f.says, g.says, f.winner.points))
    import numpy as np
    same, mixed = np.ones((5, 8)) / np.sqrt(8), np.eye(8)[:5]
    five = lambda vectors, sem: [{"first_person": True, "is_question": False, "vector": v, "sem": sem, "kw": 1} for v in vectors]
    keep = b.c.stability_min, b.c.confidence_min
    b.c.stability_min, b.c.confidence_min = 0.60, 0.45       # the numbers you really use
    check("five lines that say the same pass, five that have nothing to do with each other don't", [E4_stasis.agree(b, five(v, s))["passed"] for v, s in ((same, 0.9), (mixed, 0.9), (same, 0.1))] == [True, False, False])
    b.c.stability_min, b.c.confidence_min = keep
    check("...and it's your own gate, on your best 5", E4_stasis.agree(b, good.own)["stability"] >= 0 and len(E4_stasis.agree(b, good.own)["top"]) <= w.config.vessels_k and E4_stasis.agree(b, []) is None)


def who_its_about(w):
    print("\nE5. Is it about you, and are they your words?")
    says = {"i love tacos": 1, "my dog is sick": 1, "im going to the gym": 1, "hes my favorite actor": 1, "u just ate a pizza": -1, "you should buy it": -1, "bro u know what i like tacos": 1, "she went home": -1, "tacos are great": 0,
            "@viewer1 you were right": -1, "yo dude i won": 1, "lol": 0}
    got = {x: E5_about.about(x) for x in says}
    check("who a line is about", got == says, {k: v for k, v in got.items() if v != says[k]})
    b = brain_for(w)
    asks = lambda q: E5_about.asks_about_you(S2_find.start(b, q, NOW))
    check("a question about you, or about something else", all(map(asks, ("what did you eat?", "where do you live?", "how do you feel about your hair?"))) and not any(map(asks, ("what do you think about the stream?", "what did you say about viewer1?"))))
    someone = {"what did viewer5 say?": "viewer5", "yo what did viewer5 say about the stream": "viewer5", "what does viewer1 think?": "viewer1", "what did you say about viewer5?": "", "what did i say?": "", "what did she say?": "", "what did maddi say?": "",
               "what did winter say about it": "", "what is love?": "", "what does that mean?": "", "what did viewer5 say about you?": ""}
    got = {q: E5_about.asks_about_someone(q, {"maddi", "winter"}) for q in someone}
    check("'what did viewer5 say?' is noticed, and only that", got == someone, {k: v for k, v in got.items() if v != someone[k]})
    ai = ["You're absolutely right! Here's the plan:", "**Step 1** open the file", "✅ Done", "def main():\n    return 1", "sudo apt install ffmpeg", "const x = document.querySelector('a');"]
    mine = ["buy milk and eggs", "idea: a map where people drop pictures", "call the bank on friday", "things i hate:\ntraffic", "workout: 20 pushups, 10 squats (every day)"]
    check("a saved AI chat or code isn't your words. Your own notes are", all(map(E5_about.not_your_words, ai)) and not any(map(E5_about.not_your_words, mine)), ([x for x in ai if not E5_about.not_your_words(x)], [x for x in mine if E5_about.not_your_words(x)]))

    fresh = world(CHAT + MORE)
    (fresh.tmp / "notes" / "saved chat.txt").write_text("You're right! Here's the thing about the quokka bridge:\n\nthe quokka bridge opens in may\n\n**Next step** call the quokka office\n")
    quiet(run_setup, fresh)
    ad, say, _ = winter(fresh, Reader({"quokka": 0.95}), Qwen([1]), "ai1")
    out = say("what happened with the quokka bridge?")
    check("a line from a saved AI chat never answers a question about you", "opens in may" not in answer(out) and "saved AI chat" in out, out)
    old = winter(fresh, Reader({"quokka": 0.95}), Qwen([1]), "ai2", switches=Settings(stack=False))[1]("what happened with the quokka bridge?")
    check("...in v9 it did, so this test really tests something", "opens in may" in answer(old), old)


def the_two(w):
    print("\nP5. Two pickers, one pile")
    B, V = P5_both.Ballot, P5_both.decide
    P, N, S = S5_pick.PICKED, S5_pick.NONE, S5_pick.SILENT
    two = lambda a, b, bar=(8, 6, 6, 3), **k: V([B("M", *a), B("Q", *b)], bar, **k)
    v = two((P, (1, 0)), (P, (1,)))
    check("both pick the same line: that's the answer, and it needs no second look", v.numbers == (1,) and v.agreed and "both picked it" in v.how, v)
    v = two((P, (2,)), (P, (0,)))
    check("they pick different lines: the bar decides, whoever picked it", v.numbers == (0,) and not v.agreed and "8 against 6" in v.how and two((P, (0,)), (P, (2,))).numbers == (0,), v)
    v = two((P, (1,)), (P, (2,)))
    check("...and with the same bar you get both", v.numbers == (1, 2) and "you get both" in v.how, v)
    v = two((P, (0,)), (N, ()))
    check("only one picks: it counts if the bar is at least half full", v.what == P and v.numbers == (0,) and not v.agreed and two((N, ()), (P, (3,))).what == N, v)
    check("both say none: she looks again", two((N, ()), (N, ())).what == N and two((N, ()), (N, ())).agreed)
    check("one doesn't answer: the other one's pick counts. Nobody answers: the evidence has to do it", two((S, ()), (P, (3,))).numbers == (3,) and two((S, ()), (N, ())).what == N and two((S, ()), (S, ())).what == S)
    v = two((P, (0, 2)), (P, (0, 1)), many=True)
    check("you ask for a list: what they agree on first, then the others with a good bar", v.numbers == (0, 1, 2), v)
    check("the best place in both lists comes first", two((P, (2, 0, 1)), (P, (0, 2, 1))).numbers == (0, 2, 1), two((P, (2, 0, 1)), (P, (0, 2, 1))).numbers)

    log = steplog.StepLog(w.tmp / "both")
    qwen, net = Qwen([2]), Net([1], wait=0.3)
    p = P1_choose.Picker(qwen, "minimax", ("knee",), log, key="x" * 20, service=net, both=True)
    llm = OnlyPicks(p)
    ask = lambda lines=("i bought a lamp", "i want a lamp"), q="what did @viewer1 buy?": P5_both.ask(llm, lambda x: S5_pick.pick(q, list(lines), x, "viewer1"))
    with P1_choose.offering(llm, ["0x01:0001", "0x01:0002"]):
        got = ask()
    check("both are asked, with exactly the same lines", [(b.who, b.what, b.numbers) for b in got] == [("MiniMax M3", P, (0,)), ("Qwen", P, (1,))] and net.got[0][1][1]["content"].split("\n\n")[1] == qwen.asked[0][1]["content"].split("\n\n")[1], got)
    check("...only the online one gets hidden @names", "viewer1 buy" not in net.got[0][1][1]["content"] and "@viewer1" in qwen.asked[0][1]["content"])
    rows = log.picks()
    check("both picks are in the history, each with its own address", {(r["who"], tuple(r["addresses"])) for r in rows} == {("MiniMax M3", ("0x01:0001",)), ("Qwen", ("0x01:0002",))}, rows)
    check("what it costs is counted once, and you see both names", p.last["tokens"] == 410 and P1_choose.who(llm) in ("MiniMax M3 and Qwen", "Qwen and MiniMax M3"), p.last)
    slow = type("Slow", (Qwen,), {"chat_json": lambda s, *a, **k: (time.sleep(0.3), Qwen.chat_json(s, *a, **k))[1]})([1])
    p.local, t0 = slow, time.time()
    ask()
    check("they're asked at the same time, not one after the other", time.time() - t0 < 0.55, time.time() - t0)
    p.local = qwen
    before = len(net.got)
    got = ask(("my knee hurts", "i want a lamp"))
    check("something private is on the list: only Qwen picks", len(net.got) == before and [(b.who, b.what) for b in got] == [("MiniMax M3", S), ("Qwen", P)] and p.used[-1]["why"] == "private things stay on this PC", (got, p.used[-1]))
    with P1_choose.offering(llm, ["0x02:0001", "0x01:0002"], notes=True):
        got = ask()
    check("a line from your notes is on the list: only Qwen picks", len(net.got) == before and [b.who for b in got] == ["Qwen"], got)
    net.say = P1_choose.Trouble("there are no credits left", True)
    got = ask()
    check("no credits: Qwen goes on alone, and the history says why", got[0].what == S and got[1].what == P and p.off and any(r["who"] == "MiniMax M3" and "credits" in r["why"] and not r["addresses"] for r in log.picks()), (got, log.picks()[-2:]))
    ask()
    check("...and it isn't tried again and again", len([1 for j, _ in net.got]) == before + 1 and "credits" in p.used[-1]["why"], p.used[-1])
    p.off, net.say, p.local = "", [1], Qwen(["down"])
    got = ask()
    check("Qwen is down: the online one goes on alone", got[0].numbers == (0,) and got[1].what == S and V(got, (3, 3)).numbers == (0,), got)
    p.local, net.say = Qwen([2]), [1]

    def breaks(x):
        if x.llm.name != "Qwen":
            raise ValueError("something nobody thought of")
        return S5_pick.pick("what did viewer1 buy?", ["i bought a lamp", "i want a lamp"], x, "viewer1")
    got = P5_both.ask(llm, breaks)
    check("the online one breaks in a way nobody thought of: Qwen's pick still counts", [(b.what, b.numbers) for b in got] == [(S, ()), (P, (1,))], got)

    def stopped(x):
        if x.llm.name != "Qwen":
            raise KeyboardInterrupt
        return P, (0,)
    check("you stop while the online one is thinking: it really stops", raises(lambda: P5_both.ask(llm, stopped), KeyboardInterrupt))
    p.local, net.say = Qwen(["down"]), P1_choose.Trouble("x")
    check("both are down: no crash, the evidence decides", V(ask(), (3, 3)).what == S)
    file = w.tmp / "v9.json"
    file.write_text('{"use": "minimax"}\n')
    check("the choice you made in v9 still counts, and from now on Qwen picks too", P1_choose.chosen(file) == "minimax" and P1_choose.with_qwen(file))
    P1_choose.choose("minimax", file, both=False, other={"url": "u", "model": "m"})
    P1_choose.choose("span", file, qwen="qwen3.5:4b")
    check("choosing again keeps the rest of the file", P1_choose.saved(file) == {"use": "span", "with_qwen": True, "other": {"url": "u", "model": "m"}, "qwen": "qwen3.5:4b"}, P1_choose.saved(file))
    file.write_text("[broken")
    check("a broken file is just Qwen", P1_choose.chosen(file) == "" and P1_choose.saved(file) == {})

    # in the chat
    pick = lambda part: lambda lines: [n for n, x in enumerate(lines, 1) if part in x][:1]
    table = {"fell off": 0.7, "bought the blue": 0.72}
    ad, say, _ = winter(w, Reader(table), Qwen([1]), "two1", switches=Settings(notes=False))
    near = type("Near", (Qwen,), {"chat_json": lambda s, m, schema, **k: (s.asked.append(m), json.dumps({"pick": pick("fell off")([x.split("] ", 1)[1] for x in m[1]["content"].split("\n\n")[-1].split("\n")])}))[1]})()
    ad.picker.local = near
    net = Net(pick("fell off"))
    online(ad, net)
    out = say("what happened with the bike?")
    seen = near.asked[-1][1]["content"].split("\n\n")[-1].split("\n")
    check("in the chat: both see how much evidence is behind every line", all("(evidence " in x and "/10, found by " in x for x in seen) and "(evidence " in net.got[0][1][1]["content"], seen)
    check("...both pick the same line, and /details says so", "MiniMax M3 and Qwen both picked it" in out and "fell off" in first(out).lower() and [j for j, _ in net.got] == ["line"], out)
    net.say = pick("bought")
    net.got.clear()
    out = say("what happened with the bike?")
    check("...they don't agree: the evidence bar decides, and then the answer is checked", "picked different lines" in out and [j for j, _ in net.got] == ["line", "check"] and "H4" in out.split("trail:")[1], out)
    check("the pickers can still only give numbers", raises(lambda: ad.transport.llm.chat_json([], {"type": "object", "properties": {"text": {"type": "string"}}}), RuntimeError))
    ad_, say_, _ = winter(w, Reader(table), Qwen([1]), "two2", switches=Settings(notes=False, wins=True))
    ad_.transport.wins = lambda q: [("what tea do you drink?", "green tea")]
    say_("what happened with the bike?")
    alone = ad_.picker.local.asked[0][1]["content"]
    net_ = Net([1])
    online(ad_, net_)
    say_("what happened with the bike?")
    check("examples of past wins are only for Qwen alone. They never go online", "green tea" in alone and net_.got and "green tea" not in str(net_.got), (alone, net_.got))
    out = say("k13")
    check("k13 shows both pickers and the check", "MiniMax M3 → 0x01:" in out and "Qwen → 0x01:" in out and "checked 0x01:" in out, out)


def her_own_check(w):
    print("\nH4. She checks her own answer")
    no = lambda: False
    R = lambda q, x, half=no: H4_check.by_rules(q, x, half)
    halves = ["whenever i eat spicy noodles", "i wanna say viewer5 is like", "my worst snack is", "every time i play chess", "if i win the lottery"]
    whole = ["whenever i eat spicy noodles my nose runs", "when i was a kid i loved tacos", "i like it", "if i want", "tacos and burritos", "when im tired"]
    check("half a sentence is seen, a whole one isn't", [R("what do you think?", x) for x in halves] == [2] * 5 and not any(R("what do you think?", x) == 2 for x in whole), [x for x in whole if R("what do you think?", x) == 2])
    check("...what you typed next finishes it: then it's fine", R("what do you think?", halves[0], lambda: True) == 1)
    check("...and 'when i was a kid' is a whole answer to 'when?'", R("when did you start?", "when i was a kid") == 1 and R("what did you do?", "when i was a kid") == 2)
    empty = {"any projects u working on?": "Im working on it", "what did you eat?": "i ate", "what are you scared of?": "im scared", "where did you go?": "i went there", "what games do you play?": "i play games lol"}
    full = {"any projects u working on?": "im working on a discord bot", "what did you eat?": "i ate tacos", "what do you think about soda?": "i never had soda", "how old are you?": "im 27", "do you like tacos?": "i like tacos", "do you play guitar?": "i play guitar", "what do you think about tea?": "i like tea"}
    check("a line that only repeats the question says nothing", all(R(q, x) == 3 for q, x in empty.items()), {x: R(q, x) for q, x in empty.items()})
    check("...and a line that adds something, a no, a number or a feeling does", all(R(q, x) == 1 for q, x in full.items()), {x: R(q, x) for q, x in full.items()})

    class Judge(Qwen):
        def __init__(self, grades): super().__init__(); self.grades = grades
        def chat_json(self, m, schema, **k):
            self.asked.append(m)
            return json.dumps({"check": self.grades})
    look = lambda grades, lines=("i ate tacos", "i ate"), **k: H4_check.look("what did you eat?", list(lines), k.get("half", lambda n: False), Judge(grades), "viewer1")
    check("a picker only sees what the rules let through", look([1]) == [1, 3] and look([4]) == [4, 3])
    check("...it says 'half', but the other half is there: fine", look([2], half=lambda n: True) == [1, 3])
    for name, bad in {"too few numbers": [], "a number that isn't on the list": [9], "words": ["good"], "true": [True]}.items():
        check(f"...it answers with {name}: that's no answer, so nothing is thrown out for it", look(bad) == [1, 3])
    asked = Judge([1, 1])
    H4_check.look("q", ["one lamp", "two lamps"], lambda n: False, asked, "viewer1")
    check("it's one small question, and every line gets a number", "[1] one lamp\n[2] two lamps" in asked.asked[0][1]["content"] and all(x in asked.asked[0][0]["content"] for x in ("1 = ", "2 = ", "3 = ", "4 = ")))
    check("an AI can't answer it with words", raises(lambda: OnlyPicks(None).chat_json([], S5_pick.SHAPE | {"properties": {"check": {"type": "array", "items": {"type": "string"}}}}), RuntimeError) is not None)

    # in the chat
    chat = CHAT + [("whenever i eat spicy noodles", "2025-09-20 10:00:00"), ("spicy noodles burn my mouth", "2025-10-02 10:00:00"), ("whenever i drink cold brew", "2025-10-05 10:00:00"), ("my heart goes crazy", "2025-10-05 10:00:20"),
                   ("im working on it", "2025-10-06 10:00:00"), ("im working on a map of taco trucks", "2025-10-07 10:00:00"), ("the zoo is fun", "2025-10-08 10:00:00"), ("zoo tickets went up", "2025-10-09 10:00:00")]
    h = world(chat)
    quiet(run_setup, h)
    ad, say, _ = winter(h, Reader({"whenever i eat": 0.9, "burn my mouth": 0.7}), Qwen([1]), "h1")
    out = say("what do you think about spicy noodles?")
    check("the best line is half a sentence: she drops it and takes the next one herself", "burn my mouth" in first(out) and "whenever" not in first(out).lower() and "that's only half a sentence" in out, out)
    check("...it's in the trail and in the step log", "H4" in out.split("trail:")[1].split("\n")[0] and "half a sentence" in say("log:1:1"), say("log:1:1"))
    check("...and it's never saved as your correction", len(ad.transport.wheel.key) == 0)
    off = first(winter(h, Reader({"whenever i eat": 0.9, "burn my mouth": 0.7}), Qwen([1]), "h1b", switches=Settings(heal=False))[1]("what do you think about spicy noodles?"))
    check("...with the check switched off it's shown, so this test really tests something", "whenever" in off.lower(), off)
    out = winter(h, Reader({"whenever i drink": 0.9}), Qwen([1]), "h2")[1]("what do you think about cold brew?")
    check("what you typed right after it is there: she finishes it instead", "Whenever I drink cold brew [1] my heart goes crazy [2]" in out, out)
    out = winter(h, Reader({"working on it": 0.9, "taco trucks": 0.8}), Qwen([1]), "h3")[1]("any projects u working on?")
    check("'im working on it' says nothing: she takes the line that does", "map of taco trucks" in first(out) and "it doesn't say anything" in out, out)
    ad, say, _ = winter(h, Reader({"zoo is fun": 0.6, "zoo tickets": 0.55}), Qwen([1]), "h4", switches=Settings(notes=False))
    net = Net(lambda lines: [n for n, x in enumerate(lines, 1) if "zoo is fun" in x] or [1], {"zoo is fun": 4})
    online(ad, net, both=False)
    out = say("what do you think about the zoo?")
    check("the picker itself says it's about something else: out, and the rest fights again", "tickets" in first(out) and "it's about something else" in out and [j for j, _ in net.got].count("check") >= 1, (net.got, out))
    checks = []
    ad, say, _ = winter(h, Reader({"zoo": 0.6, "noodles": 0.55, "working": 0.5, "brew": 0.45}), Qwen([1]), "h5", switches=Settings(notes=False))
    online(ad, Net([1], {"": 3}), both=False)
    real, H4_check.look = H4_check.look, lambda *a, **k: checks.append(1) or real(*a, **k)
    out = say("what do you think about the zoo?")
    H4_check.look = real
    check("everything she picks is bad: she stops trying and says she's not sure", "Not sure" in first(out) and len(checks) <= (1 + H4_check.AGAIN) * S2_find.ROUNDS and "half a sentence, or it didn't" in out, (len(checks), out))
    (h.tmp / "notes" / "zoo.txt").write_text("the zoo opens at nine\n")
    quiet(run_setup, h)
    net = Net(lambda lines: [1])
    ad, say, _ = winter(h, Reader({"zoo is fun": 0.6, "zoo opens": 0.59, "zoo tickets": 0.58}), Qwen([1]), "h7")
    online(ad, net)
    out = say("what do you think about the zoo?")
    check("one of the lines is from a note: that whole question stays home, also the check of a line that isn't", not net.got and "H4" in out.split("trail:")[1].split("\n")[0] and "zoo" in first(out).lower(), (net.got, out))
    quiet_net = Net([1])
    ad, say, _ = winter(h, Reader({"zoo is fun": 0.95}), Qwen([1]), "h6", switches=Settings(notes=False))
    online(ad, quiet_net, both=False)
    say("what do you think about the zoo?")
    check("one line is far ahead: nobody is asked anything, so it costs nothing", not quiet_net.got)


def two_sides(w):
    print("\nE7. Yes against no, cats against dogs")
    chat = CHAT + MORE + [("i love sushi", "2025-06-10 10:00:00"), ("sushi is my favorite", "2025-07-10 10:00:00"), ("sushi for dinner", "2025-08-10 10:00:00"), ("i hate olives", "2025-06-11 10:00:00"),
                          ("i love cats", "2025-06-12 10:00:00"), ("cats are the best", "2025-08-12 10:00:00"), ("i like dogs", "2025-06-13 10:00:00"), ("dogs over cats any day, i love dogs", "2025-09-13 10:00:00"),
                          ("i love trains", "2025-06-14 10:00:00"), ("i hate planes", "2025-06-15 10:00:00"), ("my dog is called rex", "2025-06-16 10:00:00"), ("i dont have a boat", "2025-06-17 10:00:00"),
                          ("i love soup", "2025-06-18 10:00:00"), ("i hate soup now", "2025-06-18 12:00:00"), ("i went to paris last year", "2025-06-19 10:00:00")]
    s = world(chat)
    quiet(run_setup, s)
    go = lambda table, name, pick=(1,), **k: winter(s, Reader(table), Qwen(list(pick)), name, **k)
    ad, say, _ = go({"sushi": 0.9}, "s1")
    out = say("do you like sushi?")
    check("only yes lines: yes, with your real lines and a full bar", first(out).split()[0].lower() in ("for", "oh", "yeah,", "hell", "yes.", "i") and "sushi" in first(out) and "yes against no" in out and "yes ████" in out and "no " + "█" not in out, out)
    check("...no AI was needed for that", not ad.picker.local.asked)
    out = go({"olives": 0.9}, "s2")[1]("do you like olives?")
    check("only no lines: no", any(x in first(out) for x in ("Nah", "Not really", "Nope", "No.", "I don't")) and "I hate olives [1]" in first(out), out)
    out = go({"olives": 0.9}, "s3")[1]("do you hate olives?")
    check("'do you hate olives?' turns it around: then that's a yes", not any(first(out).startswith(x) for x in ("Nah", "Not", "Nope", "No")) and "I hate olives" in first(out), out)
    ad, say, _ = go({"pineapple": 0.9}, "s4", (1, 2))
    out = say("do you like pineapple pizza?")
    check("you said both: the newest one comes first, the other one stays there with its date", ("back and forth" in first(out) or "Changed my mind" in first(out)) and first(out).index("I hate pineapple") < first(out).index("I love pineapple")
          and "If you mean November 2025" in first(out) and "If you mean August 2025" in first(out), out)
    check("...both sides have a bar, and it's truth against truth", "yes ██" in out and "no  ██" in out, out)
    out = go({"soup": 0.9}, "s5", (1, 2))[1]("do you like soup?")
    check("...the same month: then it's a 'but'", "I hate soup now [1], but I love soup [2]" in first(out), out)
    old_only = type("Old", (Qwen,), {"chat_json": lambda s, m, sc, **k: (s.asked.append(m), json.dumps({"pick": [n for n, x in enumerate(m[1]["content"].split("\n\n")[-1].split("\n"), 1) if "love pineapple" in x]}))[1]})()
    ad, say, _ = go({"pineapple": 0.9}, "s6")
    ad.picker.local = old_only
    out = say("do you like pineapple pizza?")
    check("the picker only takes the older one: she still tells you that you changed your mind", "I hate pineapple" in first(out) and "I love pineapple" in first(out), out)
    out = go({"rex": 0.8, "boat": 0.8}, "s7")[1]("do you have a dog?")
    check("'do you have a dog?': 'my dog is called rex' is a yes", "called rex" in first(out) and "Nah" not in first(out), out)
    out = go({"boat": 0.8}, "s8")[1]("do you have a boat?")
    check("...and 'i dont have a boat' is a no", "I dont have a boat" in first(out) and any(x in first(out) for x in ("Nah", "Not really", "Nope", "No.", "I don't")), out)
    ad, say, _ = go({"sushi": 0.9}, "s9")
    say("do you like sushi?")
    one, two, three = first(say("anything else?")), first(say("anything else?")), first(say("anything else?"))
    check("anything else? the same pile, never the same line twice, and then she says that's all", "sushi" in one.lower() and one != two and any("all" in x for x in (two, three)), (one, two, three))
    ad, say, _ = go({"i love sushi": 0.9, "sushi is my": 0.8}, "s10")
    behind = lambda: [ad.transport.brain.h.items[x.item]["text"] for s in ad.transport.fights[-1].stacks for x in s.hits]
    say("do you like sushi?")
    wrong, had = [ad.transport.brain.h.store.rows[r]["text"] for r in ad.transport.turn.rows], behind()
    say("that's wrong")
    say("neither")
    out = say("do you like sushi?")
    check("a line you called wrong isn't shown, and doesn't fill the bar of a side anymore", wrong and all(x in had for x in wrong) and not any(x in behind() or x.lower() in first(out).lower() for x in wrong), (wrong, had, behind(), out))
    ad, say, _ = go({"therapist": 0.9}, "s11")
    check("private stays private, also with yes or no", "private" in say("do you like your therapist?").lower() or "to myself" in say("do you like your therapist?"))
    out = go({"paris": 0.8}, "s12")[1]("have you been to paris?")
    check("no line clearly says yes or no: the normal loop finds one, and she doesn't claim a yes", "paris" in first(out) and "round 1" in out, out)
    out = go({"olives": 0.5}, "s13")[1]("do you like quantum physics?")
    check("you never said a word about it: not sure", "Not sure" in first(out), out)

    topic = w.config.private_topics[0]
    many = CHAT + [(f"i love ramen number {n}", f"2025-06-{n:02} 10:00:00") for n in range(1, 10)] + [("ramen is my favorite, i love it", "2025-10-10 10:00:00"), ("i love waffles", "2025-06-10 10:00:00"), (f"i love waffles after my {topic}", "2025-08-10 10:00:00")]
    h = world(many)
    quiet(run_setup, h)
    ad, say, _ = winter(h, Reader({"ramen": 0.8}), Qwen([1]), "m1")
    say("do you like ramen?")
    check("ten lines say yes: the newest one is always read, also if your search didn't put it on top", any("my favorite" in ad.transport.brain.h.items[x.item]["text"] for x in ad.transport.fights[-1].winner.hits), ad.transport.fights)
    out = winter(h, Reader({"waffles": 0.8}), Qwen([1]), "m2")[1]("do you like waffles?")
    check("a private line never takes a side, also if the question isn't private", "love waffles" in first(out).lower() and topic not in out and "said on 2 days" not in out, out)

    # cats or dogs?
    ad, say, _ = go({"trains": 0.9, "planes": 0.9}, "c1")
    out = say("trains or planes?")
    check("trains or planes: the one you like", first(out).startswith("Trains") and "I love trains [1]" in first(out) and "trains against planes" in out, out)
    out = go({"trains": 0.1, "planes": 0.9}, "c1b")[1]("cars or planes?")
    check("you only said that you hate the other one: it wins, but only a little, and there's no bar to show", first(out).startswith("Cars I guess, not big on planes") and "I hate planes [1]" in first(out) and "steering wheel" in out, out)
    ad, say, _ = go({"planes": 0.9, "olives": 0.9}, "c2")
    out = say("olives or planes?")
    check("you like neither, or never said: she doesn't make up a winner", not first(out).startswith(("Olives, for", "Planes, for")), out)
    dogs = type("Dogs", (Qwen,), {"chat_json": lambda s, m, sc, **k: (s.asked.append(m), json.dumps({"pick": [n for n, x in enumerate(m[1]["content"].split("\n\n")[-1].split("\n"), 1) if "i like dogs" in x]}))[1]})()
    ad, say, _ = go({"cats": 0.9, "dogs": 0.9}, "c3")
    ad.picker.local = dogs
    out = say("cats or dogs?")
    check("both close: the pickers read the best lines of both sides, and the lines about both come first", dogs.asked and "over cats" in dogs.asked[0][1]["content"].split("\n\n")[-1].split("\n")[0] and first(out).startswith("Dogs"), (dogs.asked[:1], out))
    out = go({"cats": 0.9, "dogs": 0.9}, "c4", ())[1]("cats or dogs?")
    check("...they can't decide: your own rule does, and both lines are shown", "cats" in first(out).lower() and "dogs" in first(out).lower(), out)
    ad, say, _ = go({"olives": 0.4}, "s15", ())
    online(ad, Net([1]))
    out = say("do you like olives?")
    check("your own rules say it's a clear no, and one of the two picks it: that's enough, also with a thin bar", "I hate olives [1]" in first(out) and "said none" in out, out)
    ad.transport.block = lambda: 1 / 0
    out = say("do you like olives?")
    ok = winter(s, Reader({"olives": 0.9}), Qwen([1]), "s16")
    ok[0].transport.show_stack = lambda: 1 / 0
    out_ = ok[1]("do you like olives?")
    check("only the list of what every part found breaks: the rest of the evidence is still there", "steering wheel" in out_ and "wins" in out_ and "can't be shown" not in out_, out_)
    check("showing the evidence breaks: you still get the answer", "I hate olives" in first(out) and "can't be shown (ZeroDivisionError" in out, out)
    kinds = [E7_sides.says(x, E7_sides.ask_about(q)) for q, x in (("do you like tea?", "i love tea"), ("do you like tea?", "i dont like tea"), ("do you like tea?", "do you like tea?"), ("do you like tea?", "tea time"), ("do you have a dog?", "my dad left the dog"))]
    check("what a line says is decided by your own rules", kinds == [1, -1, 0, 0, 0], kinds)
    per = {"i hate not sleeping. my dog wakes me up": 0, "i hate not sleeping :( my dog wakes me up": 0, "i love you so much! best dog on the planet": 0, "i saw the dog again. i love it now": 1, "i love my dog. he hates the rain": 1,
           "i love soup! but i hate my dog": -1, "that dog again... ugh i hate it": -1, "dog? yeah i love that": 1, "i had soup with dr. dog": 0, "i love my dog. i hate my dog": 0, "do i love my dog?": 0}
    got__ = {x: E7_sides.says(x, E7_sides.ask_about("do you like your dog?")) for x in per}
    check("a feeling only counts in the sentence that's about it, or right after it ('i love it now')", got__ == per, {k: v for k, v in got__.items() if v != per[k]})
    about = {"soda is gross": -1, "my computer is trash": -1, "that song slaps": 1, "soda isnt bad": 1, "soda is not good": -1, "soda is really really good lol": 1, "the soda was amazing!": 1, "is soda good?": 0, "his computer is trash": 0,
             "my moms soda is gross": 0, "my mom's computer is trash": 0, "soda is a bad idea": 0, "soda is good for cleaning": 0, "soda is just awful for me lately": -1, "soda is on the table": 0, "bad soda": 0}
    got = {x: E7_sides.opinion(x, ["soda", "comput", "song", E7_sides.stem("computer")]) for x in about}
    owners = {"i love your hair": "their", "i love my hair": "my", "hair is hair": "", "his hair is wild": "their", "my moms hair is red": "their", "i like ur hair and my hair": "my", "my friend's hair": "their"}
    got_ = {x: E7_sides.whose(x, ["hair"]) for x in owners}
    check("whose thing is it?", got_ == owners, {k: v for k, v in got_.items() if v != owners[k]})
    check("a forecast isn't the weather, and coffee every day is still coffee", E7_sides.other_thing("i just watched the weather forecast", ["weather"]) and not E7_sides.other_thing("i drink coffee everyday", ["coffee"])
          and not E7_sides.other_thing("i love coffee tho", ["coffee"]) and not E7_sides.other_thing("i drink coffee", ["coffee"]) and not E7_sides.other_thing("i drink coffee and tea", ["coffee"]))
    h = world(CHAT + [("i love your hair", "2025-06-10 10:00:00"), ("my hair is awful today", "2025-06-11 10:00:00"), ("i love your shoes", "2025-06-13 10:00:00"), ("i used computers at school", "2025-09-10 10:00:00"), ("my computer is trash", "2025-06-12 10:00:00")])
    quiet(run_setup, h)
    out = winter(h, Reader({"hair": 0.9}), Qwen([1]), "w1")[1]("do you like your hair?")
    check("'i love your hair' is about someone else's: it never answers a question about yours", "awful" in first(out) and "love your hair" not in out.split("trail:")[0].split("🧭")[0].lower(), out)
    out = winter(h, Reader({"shoes": 0.9}), Qwen([]), "w3")[1]("do you like your shoes?")
    check("...also if you never said a word about your own", "love your shoes" not in answer(out).lower() and "someone else's" in out, out)
    was = winter(h, Reader({"shoes": 0.9}), Qwen([1]), "w4", switches=Settings(off=("about you",)))[1]("how are your shoes?")
    check("...with that part switched off she'd say it, so this test really tests something", "love your shoes" in answer(was).lower() and "love your shoes" not in answer(winter(h, Reader({"shoes": 0.9}), Qwen([1]), "w5")[1]("how are your shoes?")).lower(), was)
    signed = lambda q: [ad.transport.brain.h.items[i]["text"] for i, _ in E7_sides.signed(ad.transport.brain, S2_find.start(ad.transport.brain, q, NOW), E7_sides.ask_about(q))]
    ad = winter(h, Reader({}), Qwen([]), "w6")[0]
    check("...'do you like shoes?': 'i love your shoes' isn't a yes for that either", signed("do you like shoes?") == [] and signed("do you like your shoes?") == [] and signed("do you like my shoes?") == ["i love your shoes"], [signed(q) for q in ("do you like shoes?", "do you like your shoes?", "do you like my shoes?")])
    check("...'my friends dog' isn't yours, 'my dog' is, and 'the dog' can be", [E5_about.whose(x, {"dog"}) for x in ("my friends dog bit me", "my dog bit me", "the dog bit me", "your dog and my dog")] == ["their", "my", "", "my"])
    out = winter(h, Reader({"computer": 0.9}), Qwen([1]), "w2")[1]("do you like your computer?")
    check("'your computer' is about 'my computer', not about computers", "my computer is trash" in first(out).lower() and "school" not in first(out), out)
    check("'my computer is trash' says something too, without an 'i' in it", got == about, {k: v for k, v in got.items() if v != about[k]})
    ad.transport.brain.__dict__.pop("own_found", None)
    real, E7_sides.yes_no = E7_sides.yes_no, lambda *a: 1 / 0
    out = go({"sushi": 0.9}, "s14")[1]("do you like sushi?")
    E7_sides.yes_no = real
    check("it breaks: your transport model answers by itself, and it says so", "sushi" in first(out) and "transport model by itself" in out, out)


def someone_else(w):
    print("\nSomeone else's words")
    from talk import C1_kinds
    barks = C1_kinds.Lines([("a", "woof woof"), ("b", "meow meow"), ("c", "moo")])
    check("'baow wow' is a dog too, so it gets a woof", all([x for _, x in barks.answers("animal", d)] == ["woof woof"] and C1_kinds.kind(d) == "animal" for d in ("baow wow", "bow wow", "baw wow", "wau wau", "borf borf")) and C1_kinds.kind("wow") == "wow")
    chat = CHAT + [("viewer5 is so funny", "2025-10-02 10:00:00"), ("i miss viewer5", "2025-10-03 10:00:00")]
    s = world(chat)
    quiet(run_setup, s)
    qwen = Qwen([1])
    ad, say, _ = winter(s, Reader({"viewer5": 0.7}), qwen, "x1")
    out = say("what did viewer5 say?")
    check("'what did viewer5 say?': she only has your side, says so, and shows what you said about viewer5", first(out).startswith("I only have what I typed, not what viewer5 said. What I said about viewer5:") and "[1]" in first(out), out)
    check("...and the pickers are asked the question they can really answer", "what did you say about viewer5?" in qwen.asked[0][1]["content"], qwen.asked[0][1]["content"])
    out = winter(s, Reader({}), Qwen([]), "x2")[1]("what did viewer9 say?")
    check("...nothing about them: then only that", "not what viewer9 said" in first(out) and "couldn't find anything" in first(out), out)


def your_own_service(w):
    print("\nP6. Your own service, and the /picker menu")
    import add_key
    from tui import who
    A = P6_other.address
    good = {"https://openrouter.ai/api/v1": "https://openrouter.ai/api/v1/chat/completions", "api.groq.com/openai/v1/": "https://api.groq.com/openai/v1/chat/completions", "http://localhost:1234/v1": "http://localhost:1234/v1/chat/completions",
            "https://api.deepseek.com": "https://api.deepseek.com/v1/chat/completions"}
    check("the address can be typed the way they show it", {x: A(x) for x in good} == good, {x: A(x) for x in good})
    check("...but your key never goes over plain http, or to something that isn't an address", not any(A(x) for x in ("http://evil.com/v1", "ftp://x.com", "https://me:pw@x.com/v1", "https://x.com/v1?key=1", "nonsense", "", "https://x.com:99999/v1")))
    check("the price: two numbers, or a high guess", P6_other.price("0.3 1.2") == [0.3, 1.2] and P6_other.price("$0,3 / $1,2") == [0.3, 1.2] and P6_other.price("no idea") == [5.0, 25.0] and P6_other.price("3") == [5.0, 25.0])
    file = w.tmp / "own.json"
    own = P6_other.Other(file)
    check("not set up yet: it has no address, and it says so", own.set == {} and own.NAME == "Other" and raises(lambda: own.ask("k", [], {}, "line"), P1_choose.Trouble))
    file.write_text(json.dumps({"other": {"url": "https://api.x.com/v1/chat/completions", "model": "maker/some-model", "price": [0.1, 0.2]}}))
    sent = []

    def send(url, key, body):
        sent.append((url, body))
        if "max_tokens" in body:
            raise P1_choose.Trouble("it answered with error 400", True)
        return {"choices": [{"message": {"content": '{"pick": [2]}'}}], "usage": {"prompt_tokens": 300, "completion_tokens": 8}}
    got = own.ask("k", [{"role": "user", "content": "hi"}], S5_pick.SHAPE, "line", send)
    check("it asks like OpenAI does, and tries the newer way if the first one isn't understood", got == ({"pick": [2]}, (300, 8)) and [("max_tokens" in b, "max_completion_tokens" in b) for _, b in sent] == [(True, False), (False, True)]
          and sent[0][1]["model"] == "maker/some-model" and own.NAME == "some-model" and own.PRICE == (0.1, 0.2), sent)
    check("Span-02 can check lines too, every line is its own question", P3_span.ask("k", [{"role": "system", "content": "x"}, {"role": "user", "content": "Question: q\n\n[1] a\n[2] b"}], S5_pick.CHECK, "check",
          lambda u, k, b: {"answers": {n: {"probabilities": {"1": .1, "3": .9} if n == "line2" else {"1": .8, "2": .2}} for n in b["questions"]}, "usage": {"input_tokens": 9}}) == ({"check": [1, 3]}, (9, 0)))

    # the menu
    ad, say, _ = winter(w, Reader({"fell off": 0.7}), Qwen([1]), "menu")
    keep = P1_choose.CHOICE, P1_choose.KEYS, P1_choose.SERVICES["other"], P1_choose.SERVICES["minimax"]
    P1_choose.CHOICE, P1_choose.KEYS = w.tmp / "menu.json", w.tmp / "menu.env"
    P1_choose.SERVICES["other"] = P6_other.Other(P1_choose.CHOICE)
    net = Net([2])
    P1_choose.SERVICES["minimax"] = net
    said, typed, seen = [], [], []

    def menu(title, about, rows, at, foot, more):
        seen.append((rows, at))
        want, key = typed.pop(0)
        return (None, "") if want is None else (next(n for n, r in enumerate(rows) if r[0].startswith(want)), key)

    def line(label, hint="", hide=False):
        said.append((label, hide))
        return typed.pop(0)
    run = lambda *t: (typed.clear(), typed.extend(t), said.clear(), who.run(ad, menu, line, lambda *a: said.append(a)))[-1]
    try:
        check("you close it: nothing changes", run((None, "")) == "" and not P1_choose.CHOICE.exists())
        titles = [r[0] for r in seen[-1][0]]
        check("the menu has every picker, and starts at the one that picks now", titles[0].startswith("MiniMax M3 and Qwen") and titles[-1].startswith("Qwen") and any(t.startswith("Span-02") for t in titles) and any(t.startswith("Other") for t in titles)
              and seen[-1][0][seen[-1][1]][2] == "● now", seen[-1])
        out = run(("MiniMax M3 and", "enter"), "sk-made-up-key-0001112223334")
        check("no key yet: you paste it right there, hidden. It's tried with a made-up line, and then both pick", said[-2][0:2] == ("Paste the key", True) and "It works" in out and "both pick" in out and ad.picker.both and ad.picker.name == "minimax"
              and "red lamp" in str(net.got[-1]), (said, out))
        check("...the key is in no answer, and only you can read the file", "0001112223334" not in out + str(said) and P1_choose.KEYS.stat().st_mode & 0o777 == 0o600 and P1_choose.key_of("minimax").endswith("3334"))
        check("...before that you see what goes online", any("Goes online" in str(x) and "Never" in str(x) for x in said), said)
        out = run(("MiniMax M3 alone", "enter"))
        check("now it can pick alone too", "alone" in out and not ad.picker.both and P1_choose.with_qwen() is False, out)
        out = run(("Qwen", "enter"))
        check("Qwen alone: everything stays here", "stays on this PC" in out and not ad.picker.service and P1_choose.chosen() == "")
        check("...the key stays, so you can go back with Enter", run(("MiniMax M3 and", "enter")).count("both pick") == 1 and not any(x[0] == "Paste the key" for x in said if len(x) == 2))
        out = run(("MiniMax M3 and", "k"), "remove")
        check("K takes a key off this PC, and then Qwen goes on alone", "gone from this PC" in out and not P1_choose.key_of("minimax") and not ad.picker.service, out)
        net.say = P1_choose.Trouble("the key isn't right", True)
        out = run(("MiniMax M3 and", "enter"), "sk-made-up-key-0001112223334")
        check("a wrong key: it says why, and nothing changes", "isn't right" in out and not P1_choose.key_of("minimax") and not ad.picker.service, out)
        real, P2_minimax.post = P2_minimax.post, lambda url, key, body, wait=0: {"choices": [{"message": {"content": '{"pick": [2]}'}}], "usage": {"prompt_tokens": 90, "completion_tokens": 5}}
        out = run(("Other", "enter"), "http://evil.com", "https://api.x.com/v1", "maker/some-model", "0.1 0.2", "sk-another-key-444555666777")
        check("your own service: a bad address is asked again, then model, price and key", [x[0] for x in said if isinstance(x[0], str) and len(x) == 2] == ["The address", "The address", "The model", "Dollars for 1M tokens, in and out", "Paste the key"]
              and "some-model and Qwen" in out and "both pick" in out and P1_choose.saved()["other"]["price"] == [0.1, 0.2], (said, out))
        P2_minimax.post = lambda url, key, body, wait=0: {"choices": [{"message": {"content": ""}}], "usage": {}}
        out = run(("some-model and", "k"), "", "https://api.x.com/v1", "thinks-first", "", "sk-another-key-444555666777")
        P2_minimax.post = real
        check("a model that thinks first gives no number: she tells you, and the one you had stays", "thinks first" in out and P1_choose.saved()["other"]["model"] == "maker/some-model", out)
        check("/picker with a name still works, for who likes typing", "both pick" in say("picker other") and "alone" in say("picker other alone") and "stays on this PC" in say("picker qwen"))
    finally:
        P1_choose.CHOICE, P1_choose.KEYS, P1_choose.SERVICES["other"], P1_choose.SERVICES["minimax"] = keep
    ad.picker.local.client = type("C", (), {"list": lambda s: {"models": [{"model": x} for x in ("qwen3.5:9b", "qwen3.5:4b", "llama3:8b")]}})()
    ad.picker.local.model_name = "qwen3.5:9b"
    check("the other Qwen on this PC is on the menu, other models aren't", ad.other_qwens() == ["qwen3.5:4b"] and [r[0] for r in who.rows(ad)[0]][-1] == "Qwen 4B" and ad.qwen_name() == "Qwen 9B")
    from tui import keys
    check("Tab and the list know the names: /picker m", keys.matching([], "/picker m") == [("picker minimax", "MiniMax M3 and Qwen, the bar decides")] and len(keys.matching([], "/picker ")) == 4 and keys.matching([], "/k3 coffee") == [])


ASKED = {
    "do you like soda": "do you like soda or something|do you like soda or nah|do you like soda or not|do you like soda or whatever lol|so do you like soda|lol so do you like soda or what|i have a question do you like soda|"
                        "can i ask you something, do you like soda|be honest do you like soda|viewer1 do you like soda|i just had some water, do you like soda|soda or nah|soda yes or no|yes or no: soda|fan of soda|i was wondering do you like soda|do you like soda tho|do you like soda bro lol|"
                        "ok so do you like soda or nah tho|dont you like soda|i heard you like soda|do you like soda, right",
    "do you like soda?": "do you like soda or something?|hey winter, do you like soda?|like soda?|fan of soda?|soda or nah?|do you like soda tho?|do you like soda huh?|don't you like soda?",
    "what do you think about soda": "thoughts on soda|any thoughts on soda|your opinion on soda|wdyt about soda|what do you think abt soda|wat do you think about soda|what about soda|how about soda|hows soda|how is the soda|is soda good|rate soda|"
                                    "tell me about soda|soda good or bad|ok but what do you think about soda|soda is good right|soda is pretty good, right",
    "what do you think about soda?": "soda?|the soda?|is soda any good?|lol soda?|wow, soda?",
    "did you go to the beach": "did you go to the beach or something|so did you go to the beach or somewhere like that",
    "what is your favorite drink": "fav drink|favorite drink|ur fav drink", "what is your favorite game?": "best game?", "what are your favorite games": "top 3 games",
    "do you have any pets": "got any pets|any pets", "have you ever had soda": "ever had soda", "have you tried soda?": "tried soda?", "are you hungry?": "hungry?", "do you like tea or soda": "do you like tea or soda or something",
    "tea or soda?": "tea or soda|tea vs soda|tea vs. soda?|tea > soda?|prefer tea or soda|ok tea or soda|tea or soda bro", "any plans u have?": "any plans u have|so any plans u have", "do you cook": "can u cook", "do you have a dog?": "have a dog?|got a dog?",
    "do you like that girl": "so do you like that girl", "how many times did i say lol": "so how many times did i say lol", "you like soda": "so you like soda huh",
    "what is 5*4": "real quick, what is 5*4", "show me my pc": "ok show me my pc", "how many times did i say Soda": "so how many times did i say Soda", "anything else?": "ok anything else?"}
LEFT_ALONE = ("meow|hi|ok thanks|lol what|so what|what?|why?|really?|seriously?|for real?|you sure?|right?|ok?|again?|today?|promise?|anyone?|since when?|how come?|and|hi and|huh?|???|...|how are you|what about you|how about no|is it good?|"
              "good morning|i like soda|so i bought a car|i went to the store or something|i need a nap or something|had a great day|tried soda it was gross|best day ever|any questions|any news|that's wrong|tell me a joke|tell me about yourself|best friend?|any of you here|how are things|"
              "tea or soda?|trick or treat|sooner or later|got a car|can you help me|dont you dare|do you like soda|what do you think about soda?|what did you do in july?|what did viewer5 say?|remember my favorite tea is green tea|k3 soda|0x01:1A2F|i told him, you like soda and he laughed|"
              "ok you win|yeah you got a point there|but when you call me i pick up|it got warm?|in my home?|life is good|is it raining|is this a good idea|my dog is hungry").split("|")
GOES_ON = [("what about tea", "do you like soda", "do you like tea"), ("and tea?", "do you like soda?", "do you like tea?"), ("ok and tea?", "do you like soda", "do you like tea?"), ("tea?", "what do you think about soda", "what do you think about tea?"),
           ("what about food", "what is your favorite drink", "what is your favorite food"), ("do you like it", "what do you think about soda", "do you like soda"), ("is it good?", "do you like soda", "what do you think about soda?"),
           ("when did you try it", "do you like soda", "when did you try soda"), ("what about tacos", "how many times did i say pizza", "how many times did i say tacos"), ("what about rome", "have you ever been to paris", "have you ever been to rome"),
           ("why did you say that", "do you like soda", "why did you say that"), ("do you like that girl", "do you like soda", "do you like that girl"), ("do you like it", "what is your favorite drink", "do you like it"), ("do you still like it tho", "do you like soda", "do you still like soda"),
           ("how about we play a game", "do you like soda", "how about we play a game"), ("what about when you went to rome", "do you like soda", "what about when you went to rome"), ("what about you", "do you like soda", "what about you"), ("is that true", "do you like soda", "is that true"), ("what about tea", "what did you do yesterday", "what do you think about tea")]


def the_question(w):
    print("\nS0. The question in what you typed")
    read = lambda x, last="": S0_question.read(x, last, {"viewer1"})
    bad = [(x, read(x), full) for full, ways in ASKED.items() for x in ways.split("|") if read(x) != full]
    check(f"{sum(len(x.split('|')) for x in ASKED.values())} ways to ask, all read right", not bad, bad)
    bad = [(x, read(x)) for x in LEFT_ALONE if read(x) != x]
    check(f"{len(LEFT_ALONE)} messages without a question she can read: not one letter is changed", not bad, bad)
    bad = [(a, b, read(a, b), c) for a, b, c in GOES_ON if read(a, b) != c]
    check("'what about tea' goes on with your last question", not bad, bad)
    check("reading it twice changes nothing more", all(read(full) == full for full in ASKED))
    check("a very long message or a link stays how it is", read("so do you like soda " + "really " * 40).startswith("so do") and read("so do you like https://x.y") == "so do you like https://x.y")

    h = world(CHAT + [("i like soda more", "2025-06-10 10:00:00"), ("soda is awesome", "2025-07-10 10:00:00"), ("i love something about rain", "2025-07-12 10:00:00"), ("i went to the beach today", "2025-08-12 10:00:00"),
                      ("i hate olives", "2025-08-13 10:00:00"), ("i like olives a lot", "2025-01-13 10:00:00"), ("my favorite drink is lemonade", "2025-08-14 10:00:00")])
    quiet(run_setup, h)
    ad, say, space = winter(h, Reader({"soda": 0.8, "beach": 0.8, "olives": 0.8, "something": 0.3, "lemonade": 0.8}), Qwen([1]), "q1")
    check("the header: your notes have their own place, so who picks always fits", ad.says_on.endswith(" tools") and "note" not in ad.says_on and ad.notes_line.split(" ")[1] in ("note", "notes"), (ad.says_on, ad.notes_line))
    out = say("did you go to the beach or something")
    check("'did you go to the beach or something' isn't beach against something", "went to the beach" in first(out) and "omething, for sure" not in out and "rain" not in first(out), out)
    check("...you can see how she read it, and S0 is in the trail", "S0 read it as: did you go to the beach" in out and "S0 S1" in out.split("trail:")[1].split("\n")[0].replace(" → ", " "), out)
    out = say("so do you like soda")
    check("one word in front: it's still yes against no, with the bar", "soda" in first(out).lower() and "yes against no" in out and ad.before == "maddi", out)
    out = say("what about olives")
    check("...and 'what about olives' asks the same about olives", "S0 read it as: do you like olives" in out and "hate olives" in first(out), out)
    check("...a hello in between is no problem", "do you like soda" in (say("hello"), say("ok and soda?"))[1])
    for x in ("hello", "lol", "nice", "ok"):
        say(x)
    check("...but after a few other messages it's a new question", "what do you think about soda" in say("what about soda"))
    check("no S0 if you typed it whole", "S0" not in say("do you like soda?"))
    say("that's right")
    check("your correction counts for every way to ask it", "T5" in say("so do you like soda or something").split("trail:")[1] and len(ad.transport.wheel.key) == 1, ad.transport.wheel.key.data)
    from talk import C1_kinds
    kinds = {"how was ur day": "how are you", "r u ok": "how are you", "what r u doing rn": "what are you doing", "whens ur bday": "", "hows soda": "", "hellop": "hello", "thanks jon": "thanks", "how are things": "how are you"}
    got = {x: C1_kinds.kind(x, lambda word: False) for x in kinds}
    check("a question word is never a typo of small talk: 'whens ur bday' isn't 'gday'", got == kinds, got)
    check("small talk stays small talk, and gets what you typed", all((say(x), ad.before)[1] == "chat" for x in ("hey how are you", "ok thanks", "so i bought a car", "meow")))
    check("what you typed is what gets saved", ad.log.last_tries()[0][0] == "so do you like soda or something", ad.log.last_tries()[:2])
    topic = h.config.private_topics[0]
    check("private stays private, also with words around it", all((say(x), ad.before)[1] == "private" for x in (f"so how is your {topic} or whatever", f"what about your {topic}")))
    check("someone who's in trouble still gets help first", "988" in say("lol i wanna die or something"))
    e = ad.transport
    check("her homework reads it the same way", [x for x in e.answer("ok do you like olives or nah").used_ids] == [x for x in e.answer("do you like olives").used_ids] and e.path[0] == "S1" and (e.answer("ok do you like olives or nah"), e.path[0])[1] == "S0")
    S0_question.read, keep = lambda *a, **k: 1 / 0, S0_question.read
    try:
        check("reading it breaks: you still get an answer", "soda" in ad._question("so do you like soda"))
    finally:
        S0_question.read = keep


def the_prompts(w):
    print("\nPrompts from your own ideas, in the chat")
    import start
    import trail
    space = w.tmp / "her_prompts"
    space.mkdir()
    made = lambda n, day: {"id": f"p{n}", "time": f"2026-12-{day} 03:00", "job": "prompter", "title": "I made a prompt from an idea of yours", "lines": [f'2025-07-04  "idea number {n}"'], "quotes": [["0x01:0001", "x"]],
                           "prompts": [{"form": f, "title": t, "text": f"{t} for idea {n}"} for f, t in (("1_first", "First"), ("4_worth", "Worth it"))]}
    (space / "diary.jsonl").write_text("\n".join(json.dumps(x) for x in (made(1, 22), made(2, 23))) + "\n")
    real, clip = start.to_clipboard, []
    start.to_clipboard = lambda text: clip.append(text) or True
    try:
        ad, say, _ = winter(w, Reader({}), Qwen(), "pr", space=space)
        out = strip(ad.news())
        check("the morning page shows the newest one, and what you can type", "A prompt from your idea: First" in out and "idea number 2" in out and "type copy, better (another form) or no" in out and "idea number 1" not in out, out)
        out = say("better")
        check("better: another form for the same idea, and you see all of it", "Worth it for idea 2" in out and "better" not in out.split("type copy")[1], out)
        out = say("copy")
        check("copy: it's on your clipboard, exactly what's on screen", clip == ["Worth it for idea 2"] and "Ctrl+V" in out and "Worth it for idea 2" in out, (clip, out))
        check("...and she remembers which form it was", trail.read(ad.trails)["answered"] == {"p2": "copy:4_worth"})
        check("she never shows that one by herself again", "idea number 2" not in strip(ad.news(again=True)))
        out = say("prompts")
        check("prompts: all of them, the newest first, and what you did with them", out.index("idea number 2") < out.index("idea number 1") and "✓ copied" in out and "new" in out, out)
        check("prompt 2 opens it", "First for idea 1" in say("prompt 2") and "There's no prompt 7" in say("prompt 7"))
        check("no: not that one again", "not that one" in say("no") and trail.read(ad.trails)["answered"]["p1"] == "no:1_first" and ad.prompt is None)
        say("prompt 1")
        say("meow")
        before = len(clip)
        check("after something else, copy and no are just words again", "clipboard" not in say("copy") and len(clip) == before and "not that one" not in say("no"))
        start.to_clipboard = lambda text: False
        say("prompt 1")
        check("no clipboard here: then it's on the screen", "copy it from the screen" in say("copy") and "First for idea 2" in say("copy"))
        empty = winter(w, Reader({}), Qwen(), "pr0", space=w.tmp / "nothing")[1]
        check("none yet: she says how to get one", "/auto" in empty("prompts") and "/auto" in empty("prompt 1"))
    finally:
        start.to_clipboard = real
    path = os.environ.get("PATH", "")
    try:
        os.environ["PATH"] = str(w.tmp / "nothing")                  # your PC does have clip.exe: hide it, so your real clipboard isn't touched
        check("a PC without a clipboard is no crash", start.to_clipboard("x") is False)
        (w.tmp / "nothing").mkdir(exist_ok=True)
        tool, got = w.tmp / "nothing" / "xclip", w.tmp / "copied.txt"
        tool.write_text(f'#!/bin/sh\nwhile IFS= read -r x || [ -n "$x" ]; do printf "%s" "$x"; done > "{got}"\n')
        tool.chmod(0o755)
        check("Linux: it goes on the clipboard with xclip", start.to_clipboard("hi ü") is True and got.read_text(encoding="utf-8") == "hi ü")
    finally:
        os.environ["PATH"] = path


def the_tidy(w):
    print("\nThe clean up")
    import hashlib
    import tidy
    root = w.tmp / "house"
    for name in [n for names in tidy.MOVES.values() for n in names if n != "other"] + ["other/a.txt", "main.py", "questions.txt", "docs/GRAPH_MEMORY.md", "archive/legacy/x.py", "retrieval/y.py", "memory/memory.txt"]:
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(f"this is {name}")
    (root / "memory" / "system.txt").write_text("system 2: AI_MODEL = qwen3.5:4b through Ollama\n")
    (root / "config.json").write_text('{"model_name": "qwen3.5:9b"}')
    snap = lambda: {str(p.relative_to(root)): hashlib.md5(p.read_bytes()).hexdigest() for p in root.rglob("*") if p.is_file()}
    before = snap()
    run = lambda *say, args=(): quiet(tidy.main, list(args), lambda q, a=iter(say): next(a), root)[1]
    out = run("no", "no")
    check("it shows every move first, and no means no", snap() == before and "twitch_token.json" in out and "Nothing is deleted" in out and "nothing moved" in out, out)
    out = run("yes", "no")
    after = snap()
    check("yes: everything is still there, only in another place", sorted(v for k, v in after.items() if k != tidy.LOG) == sorted(before.values()) and (root / "archive/not-winter/other/a.txt").exists() and "20 moved" in out, out)
    check("...your stack, main.py and what the tools need stay where they are", all((root / x).exists() for x in ("main.py", "questions.txt", "retrieval/y.py", "memory/memory.txt", "docs/GRAPH_MEMORY.md", "archive/legacy/x.py")))
    check("...and the numbers it says are true", f"from {len(list(root.iterdir())) + 13} things to {len(list(root.iterdir()))}" in out, (out.split("main folder")[1][:60], len(list(root.iterdir()))))
    check("...the Twitch login stays off GitHub in its new place too", "twitch_token.json" in (ROOT / ".gitignore").read_text().split())
    check("again: there's nothing left to move", "tidy already" in run("no"))
    (root / "results.txt").write_text("a tool made a new one")
    out = run("no", args=("--undo",))
    check("--undo: a file that exists again is never overwritten, and it says so", (root / "results.txt").read_text() == "a tool made a new one" and "results.txt exists again" in out and "19 back" in out, out)
    (root / "results.txt").unlink()
    run(args=("--undo",))
    check("...then the last one goes back too, and it's exactly like before", snap() == before and not (root / tidy.LOG).exists() and sorted(p.name for p in (root / "archive").iterdir()) == ["legacy"], sorted(set(snap()) ^ set(before)))
    (root / "archive" / "old-results").mkdir()
    (root / "archive" / "old-results" / "results.txt").write_text("you put this here yourself")
    had = snap()
    out = run("yes", "no")
    check("something with that name is there already: it's left alone, and nothing is lost", "19 moved" in out and (root / "results.txt").read_text() == "this is results.txt" and (root / "archive/old-results/results.txt").read_text() == "you put this here yourself", out)
    run(args=("--undo",))
    check("...and --undo leaves your own file there", snap() == had)
    (root / "archive" / "old-results" / "results.txt").unlink()
    (root / "archive" / "old-results").rmdir()
    real, moved = Path.rename, []

    def breaks(self, to):
        if "archive" in str(to) and not str(to).endswith(".json"):
            moved.append(1)
            if len(moved) == 3:
                raise OSError("power is out")
        return real(self, to)
    Path.rename = breaks
    try:
        raises(lambda: run("yes", "no"), OSError)
    finally:
        Path.rename = real
    run(args=("--undo",))
    check("it stops halfway: --undo still puts everything back", snap() == before and len(moved) == 3, len(moved))
    out = run("no", "yes")
    check("the wrong model name is only changed after its own yes, and only that word", (root / "memory" / "system.txt").read_text() == "system 2: AI_MODEL = qwen3.5:9b through Ollama\n" and "It says qwen3.5:9b now" in out and tidy.wrong_model(root) is None, out)


if __name__ == "__main__":
    W = world(CHAT + MORE)
    quiet(run_setup, W)
    the_stack(W)
    who_its_about(W)
    the_two(W)
    her_own_check(W)
    two_sides(W)
    someone_else(W)
    your_own_service(W)
    the_question(W)
    the_prompts(W)
    the_tidy(W)
    print(f"\n{len(PASSED)} passed, {len(FAILED)} failed")
    sys.exit(1 if FAILED else 0)
