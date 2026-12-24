#!/usr/bin/env python
"""Checks the engine and the tools. No AI, no downloads, only made-up messages.   python decision-model-branch/test_engine.py"""
import json
import os
import re
import sqlite3
import subprocess
import sys
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from paths import ENGINE, ROOT, addresses

import numpy as np

import deeds
import facts
from judge import J1_numbers, J2_judge, J4_decide
from picker import P1_choose
import ideas
from learning import L1_like, L2_wins, L3_homework
import R6_ask
import S1_route
import S2_find
import S3_rank
import S4_bar
import S5_pick
import S6_show
import only_picks
import pink
import settings
import start
import steplog
import toolbox.box as box
import trail
import T1_quote
import words
from adapters.conversation_adapter import ConversationAdapter
from chat import wheel_on
from core.colors import strip
from engine import Engine
from graph_memory.graph_block import GraphMemory
from healing import H1_finish, H3_why
from retrieval.evidence_search import EvidenceSearch
from marks import Pick
from settings import Settings
from T5_answer_key import same_question
from talk import C2_nothing_new
from storage.evidence_store import EvidenceStore
from test_stack.answer_checker import CheckedTransport
from test_stack.brain.brainstem import Brain
from test_stack.joined.chat import join
from test_stack.joined.test_offline import Reads
from test_stack.test_brain_offline import CHAT, FAILED, IP, NOW, PASSED, FakeReranker, brain_for, check, run_setup, world
from tests.test_fixed_tests import quiet
from toolbox import K1_chats, K2_folder, K3_count, K4_topics, K5_day, K6_pc, K7_math, K8_clock, K9_diary, K10_notes
from transport import TransportModel

MORE = [("i ate a huge burrito with my cousin", "2025-07-15 18:00:00"), ("black coffee is the only thing i drink at work", "2025-08-19 08:00:00"),
        ("do you like the blue bike?", "2025-07-12 10:00:00"), ("coffee coffee coffee", "2025-09-03 10:00:00")]

P1_choose.KEYS = P1_choose.CHOICE = Path("/nowhere/at/all")       # never the key or the choice of the person who runs this test


class Qwen:
    """A stand-in for the chat model. Says what it's told to, and remembers what it was asked."""
    def __init__(self, pick=(1,), tool=0, words=()):
        self.pick, self.tool, self.words, self.asked = list(pick), tool, list(words), []

    def chat_json(self, messages, schema, max_tokens=0, temperature=0):
        self.asked.append(messages)
        if self.pick == ["down"]:
            raise TimeoutError("down")
        if "tool" in schema["properties"]:
            return json.dumps({"tool": self.tool, "words": self.words})
        if "style" in schema["properties"]:
            return json.dumps({"pick": [1], "style": 1, "direct": True})
        return json.dumps({"pick": self.pick})


class Reader(FakeReranker):
    """A reranker with a score for every line: {"part of the line": score}."""
    def __init__(self, table, rest=0.02):
        super().__init__()
        self.table, self.rest = table, rest

    def scores(self, q, texts):
        self.calls += 1
        return [next((s for k, s in self.table.items() if k in x.split("\n")[0]), self.rest) for x in texts]


class Store:
    def __init__(self, turns=()):
        self.saved, self.turns = [], list(turns)

    def save_turn(self, u, a, m): self.saved.append((u, a))
    def get_recent(self, *a): return []
    def list_all_conversations(self): return [1, 2, 3]

    def _rows(self):
        import pandas as pd
        return pd.DataFrame([{"conversation_id": c, "user": u} for c, u in self.turns] or {"conversation_id": [], "user": []})


class AI:
    def generate(self, *a): yield "chatting"


def winter(w, reader, qwen=None, name="k", turns=(), space=None, switches=None, results=None):
    qwen = qwen or Qwen()
    if not hasattr(w, "walker"):                           # the graph is opened once, it takes a lot of address space
        w.walker = GraphMemory.from_config(w.config, w.emb).walker
    b = Brain(w.config, EvidenceStore(w.config), w.emb, w.walker, qwen, reader, w.data)
    b.keep = {"3 votes"}
    real = CheckedTransport(TransportModel(w.config, EvidenceSearch(b.h.store, w.emb, w.config.evidence_k), llm=qwen))
    store, rag = Store(turns), type("R", (), {"retrieve": lambda s, *a, **k: []})()
    Winter = start.engine_on(wheel_on(join(ConversationAdapter, lambda *a: b), w.tmp / f"{name}.json"), space or w.tmp / "her", w.tmp / f"trails_{name}", results or w.tmp / "no_results",
                             w.tmp / f"facts_{name}.db")
    ad = quiet(Winter, store, rag, AI(), transport=real, config=w.config)[0]
    ad.new_bar = pink.quiet
    ad.transport.set = switches or Settings()                # never the switches of the person who runs this test
    ad.transport.wheel.now = NOW
    ad.kit.now = lambda: NOW
    return ad, (lambda x: strip("".join(ad.chat(x)))), store


def logged(folder):
    """Every turn in the step log, as dicts."""
    db = sqlite3.connect(folder / steplog.FILE)
    return [{"address": steplog.name(s, t), "question": q, "kind": k, "passed": p, "why": why or None, "picks": json.loads(uses), "you": you,
             "trail": [a for a, in db.execute("SELECT address FROM steps WHERE session=? AND turn=? ORDER BY step", (s, t))]}
            for s, t, q, k, p, why, uses, you in db.execute("SELECT session, turn, question, kind, passed, why, uses, you FROM turns ORDER BY session, turn")]


def what_you_did(w):
    answer = lambda out: out.split("🧭")[0].split("\n")[0]
    print("\nWhat you did, and what you never talked about")
    b = brain_for(w)

    def said(q, on=Settings()):
        t = S2_find.start(b, q, NOW)
        S2_find.look(b, t, 1, on)
        return [b.h.items[h.item]["text"] for h in sorted((h for h in t.hits.values() if "you did it" in h.found), key=lambda h: h.found["you did it"])]
    check("'what did you buy?' finds 'i bought'", said("what did you buy?") == ["i bought the blue bike"], said("what did you buy?"))
    check("...only from that month", said("what did you buy in july 2025?") == ["i bought the blue bike"] and said("what did you buy in august 2025?") == [])
    went = S2_find.start(b, "what did you buy?", NOW)
    new = S2_find.look(b, went, 1)
    b.focus.reranker = Reader({}, 0.01)
    S3_rank.rank(b, went, new, 1, type("W", (), {"check": lambda s, c: type("V", (), {"result": "ok", "all": []})()})(), {})
    sure = {b.h.items[x.item]["text"]: x.judged for x in went.hits.values() if x.judged is not None}
    check("a line that really says it is always worth a look, but it can't win alone", sure["i bought the blue bike"] == S3_rank.SAYS_IT < S4_bar.REST and max(v for k, v in sure.items() if "bought" not in k) == 0.01, sure)
    check("...and only with the v8 fixes on", said("what did you buy?", Settings(fixes=False)) == [])
    verb = lambda q: (deeds.asked(q) or ("",))[0]
    check("it knows when you ask what they did", [verb(q) for q in ("where did you go ?", "what are you craving?", "what do you want?", "what did you try?")] == ["go", "craving", "want", "try"])
    others = ("what do you think about soda?", "what happened with the bike?", "who are you?", "what do you do?", "what did you say about pizza?", "what did you eat with cheese?")
    check("...and other questions stay the way they were", not any(map(verb, others)), [q for q in others if verb(q)])
    check("English is a mess, but it knows it", {"tried", "trying", "tries"} <= deeds.forms("try") and "stopped" in deeds.forms("quit") and "grabbed" in deeds.forms("grab") and "baked" in deeds.forms("bake")
          and "watching" in deeds.forms("watch"), (deeds.forms("grab"), deeds.forms("bake"), deeds.forms("try")))
    h = type("H", (), {"n_messages": 5, "same": list("abcde"), "allowed": lambda s, t: [True] * 5, "_unique": lambda s, x, k: x[:k],
                       "items": [{"text": x} for x in ("we buy snacks", "u bought it", "just bought a lamp", "i bought", "did i buy that?")]})()
    t = type("T", (), {"clean": "what did you buy ?", "sims": {"meaning": [0.9] * 5}})()
    check("what you did comes first, then 'i bought' without a thing, then 'we buy'. Never someone else, never a question", deeds.find(h, t) == [2, 3, 0], deeds.find(h, t))

    h.items[0]["text"], t.clean = "play chess online", "what do you play?"
    check("'play chess' isn't you saying that you play", deeds.find(h, t) == [])

    def heard(q, on=Settings()):
        t = S2_find.start(b, q, NOW)
        S2_find.look(b, t, 1, on)
        return not t.never_heard
    check("a word you never used is noticed, one you did use isn't", not heard("what do you think about marathons?") and heard("what do you think about pizzas?") and heard("what do you think about valorant?"))
    check("...a word from your notes counts too, if your notes are in the fight", heard("what do you think about packs?") and not heard("what do you think about packs?", Settings(notes=False)))
    check("...and it's only for 'what do you think about', and only with the v8 fixes", heard("what happened with the marathon?") and heard("what do you think about marathons?", Settings(fixes=False)))
    ad, say, _ = winter(w, Reader({"random chat number six": 0.7}), Qwen([1]), "nh1")
    check("a line about something else isn't an answer to that", "number six" not in answer(say("what do you think about marathons?")))
    ad, say, _ = winter(w, Reader({"random chat number six": 0.95}), Qwen([1]), "nh2")
    check("...unless it's really good: maybe you used another word for it", "number six" in answer(say("what do you think about marathons?")))
    qwen = Qwen([1])
    ad, say, _ = winter(w, Reader({"bought the blue": 0.7, "getting a blue": 0.65, "the shop on": 0.6}), qwen, "mo1")
    out = say("what did you buy in july 2025?")
    asked = " ".join(m["content"] for a in qwen.asked for m in a if "Question:" in m["content"])
    check("the pickers can't see dates, so they aren't asked about one", "Question: what did you buy?" in asked and "july" not in asked and "bought the blue bike" in answer(out), (asked[:300], out))


def the_pickers(w):
    answer = lambda out: out.split("🧭")[0]
    print("\nP. Who picks: Qwen, MiniMax or Span-02")
    import urllib.error
    import add_key
    from picker import P2_minimax as M, P3_span as Sp
    P, line = P1_choose, S5_pick.SHAPE
    ask = lambda text="Question: what did @viewer1 buy?\n\n[1] @viewer2 i bought a lamp\n[2] thanks @viewer1": [{"role": "system", "content": "Which ones?"}, {"role": "user", "content": text}]
    sent = []

    class Net:                                               # a stand-in service
        NAME, KEY, JOBS, PRICE = "MiniMax M3", M.KEY, ("line", "tool", "check"), M.PRICE
        def __init__(self, say=None): self.say = say if say is not None else {"pick": [2]}
        def ask(self, key, messages, schema, job, send=None):
            sent.append((key, messages, job))
            if isinstance(self.say, Exception):
                raise self.say
            if job == "check":
                return {"check": [1] * len(re.findall(r"(?m)^\[\d+\] ", messages[-1]["content"]))}, (100, 5)
            return self.say, (400, 10)
    log = steplog.StepLog(w.tmp / "picks")
    def one(say=None, local="qwen", topics=("knee",), **k):
        sent.clear()
        q = Qwen([1]) if local == "qwen" else local
        return P.Picker(q, "minimax", topics, k.pop("log", log), key=k.pop("key", "test-key-1234567890"), service=Net(say), **k), q

    p, q = one()
    check("the online picker picks, Qwen isn't asked", json.loads(p.chat_json(ask(), line)) == {"pick": [2]} and not q.asked and P.who(only_picks.OnlyPicks(p)) == "MiniMax M3")
    out = sent[0][1][1]["content"]
    check("@names never go online, and the same person stays the same person", "viewer" not in out and out == "Question: what did @a buy?\n\n[1] @b i bought a lamp\n[2] thanks @a", out)
    for name, text in {"a private topic": "Question: how is it?\n\n[1] my knee hurts", "a password": "Question: x\n\n[1] my password: hunter2 dont lose it", "a key": "Question: x\n\n[1] sk-abcdefgh12345678"}.items():
        p, q = one()
        p.chat_json(ask(text), line)
        check(f"{name} never goes online: Qwen picks", not sent and len(q.asked) == 1 and "private" in p.last["why"], p.last)
    p, q = one()
    with P.offering(only_picks.OnlyPicks(p), ["0x02:0001"], notes=True):
        p.chat_json(ask(), line, temperature=0.7)
        p.chat_json(ask(), line, temperature=0.7)
        check("a line from a note is on the list: all of it stays here, for every vote", not sent and len(q.asked) == 2 and "notes" in p.last["why"])
    p.chat_json(ask(), line)
    check("...and the next question may go online again", len(sent) == 1)

    p, q = one({"pick": [1, "i made this up", 2.5, True], "story": "once upon a time"})
    check("it writes something too: only the numbers come through", json.loads(p.chat_json(ask(), line)) == {"pick": [1]})
    for name, bad in {"a story": {}, "words": {"pick": "the second one"}, "a list": [2]}.items():
        p, q = one(bad)
        check(f"it answers with {name}: Qwen picks this one", json.loads(p.chat_json(ask(), line)) == {"pick": [1]} and len(q.asked) == 1 and not p.off and not p.wait, p.last)
    p, q = one(P.Trouble("there are no credits left", True))
    p.chat_json(ask(), line)
    p.chat_json(ask(), line)
    check("no credits: Qwen takes over, and it isn't tried again and again", len(sent) == 1 and len(q.asked) == 2 and "credits" in p.last["why"])
    p, q = one(P.Trouble("no internet, or it didn't answer"))
    p.chat_json(ask(), line)
    p.chat_json(ask(), line)
    first = len(sent)
    p.wait = 0
    p.chat_json(ask(), line)
    check("no internet: Qwen takes over, and she tries again after a minute", (first, len(sent), len(q.asked)) == (1, 2, 3))
    p, q = one(local=None)
    check("Qwen isn't there: the online one still works", json.loads(p.chat_json(ask(), line)) == {"pick": [2]})
    p, q = one(P.Trouble("x"), local=None)
    check("...and nobody there is no crash, the evidence decides", S5_pick.pick("q", ["a", "b"], p, "viewer1") == (S5_pick.SILENT, []))
    p, q = one(P.Trouble("x"), strict=True)
    check("in the truth test Qwen never quietly takes its place", raises(lambda: p.chat_json(ask(), line), P.Trouble) and raises(lambda: p.chat_json(ask(), line), P.Trouble) and not q.asked)
    p, q = one(P.Trouble("gone", True), strict=True)
    check("...also not at the second try", raises(lambda: p.chat_json(ask(), line), P.Trouble) and raises(lambda: p.chat_json(ask(), line), P.Trouble) and not q.asked)
    old, P.LIMIT = P.LIMIT, 0.0001
    p, q = one()
    p.chat_json(ask(), line)
    P.LIMIT = old
    check("today's money is used up: Qwen picks", not sent and "limit" in p.last["why"] and log.spent_today() > 0.0001, (p.last, log.spent_today()))

    # what MiniMax gets and says
    got = {}
    def send(url, key, body):
        got.update(url=url, key=key, body=body)
        return {"choices": [{"message": {"content": 'Sure! ```json\n{"pick": [2]}\n```'}}], "usage": {"prompt_tokens": 400, "completion_tokens": 9}, "base_resp": {"status_code": 0}}
    said = M.ask("k", ask(), line, "line", send)
    check("MiniMax: thinking is off, there's no room for a story, and the number is found", said == ({"pick": [2]}, (400, 9)) and got["body"]["thinking"] == {"type": "disabled"} and got["body"]["max_completion_tokens"] <= 60
          and got["url"].startswith("https://api.minimax.io/") and "k" not in json.dumps(got["body"]).split('"'), got)
    for code, why in ((1004, "key"), (1008, "credits"), (1002, "busy")):
        e = raises(lambda: M.ask("k", ask(), line, "line", lambda *a: {"base_resp": {"status_code": code}}), P.Trouble)
        check(f"MiniMax says {code}: you hear why", why in str(e) and e.off == (code != 1002), e)
    real = M.urllib.request.build_opener
    class Down:
        def __init__(self, e): self.e = e
        def open(self, *a, **k): raise self.e
    says = lambda e: (setattr(M.urllib.request, "build_opener", lambda *a: Down(e)), raises(lambda: M.post("https://x", "SECRETKEY", {}), P.Trouble))[1]
    try:
        errors = [says(urllib.error.HTTPError("https://x", c, "SECRETKEY", {}, None)) for c in (401, 402, 429, 500)] + [says(TimeoutError("SECRETKEY")), says(urllib.error.URLError("SECRETKEY"))]
    finally:
        M.urllib.request.build_opener = real
    check("every problem has a short reason, and your key is never in it", all(errors) and not any("SECRET" in str(e) for e in errors) and [e.off for e in errors] == [True, True, False, False, False, False], [str(e) for e in errors])
    check("your key never follows a detour to another address", M._NoDetour().redirect_request(None, None, 302, "", {}, "https://other") is None)

    # Span-02
    def span(p):
        def send(url, key, body):
            got.update(url=url, body=body)
            return {"answers": {"pick": {"choice": "x", "probabilities": p}}, "usage": {"input_tokens": 300, "output_tokens": 0}}
        return Sp.ask("k", ask(), line, "line", send)
    check("Span-02 gets every line as a choice, and 'none' too", span({"1": .1, "2": .85, "none": .05}) == ({"pick": [2]}, (300, 0)) and got["body"]["questions"]["pick"]["criteria"].keys() == {"1", "2", "none"}
          and got["body"]["state"]["asked"] == "Question: what did @viewer1 buy?", got["body"])
    check("...none is none, and two good ones are two", span({"1": .2, "2": .3, "none": .5})[0] == {"pick": []} and span({"1": .5, "2": .4, "none": .1})[0] == {"pick": [1, 2]})
    check("...nonsense is trouble, never a guess", bool(raises(lambda: span({}), P.Trouble)) and bool(raises(lambda: span({"9": 1.0}), P.Trouble)))
    p = P.Picker(Qwen([1]), "span", key="x" * 20)
    p.chat_json(ask("[1] how [2] many"), S1_route.MENU)
    check("choosing a tool needs words too, so Qwen does that for Span-02", p.last["who"] == "Qwen" and "kind of pick" in p.last["why"])

    # the key
    env, choice = w.tmp / "keys.env", w.tmp / "choice.json"
    env.write_text("OTHER=stays\n# note\n")
    run = lambda *yes, say=None, a=("minimax",): quiet(add_key.main, list(a), lambda _: yes[0], lambda _: yes[1], env, choice, Net(say))
    key = "sk-api-made-up-key-000111222333"
    code, shown = run("no", key)
    check("you say no: nothing is asked, sent or saved", code == 1 and "stays\n# note\n" in env.read_text() and key not in env.read_text() and P.chosen(choice) == "")
    code, shown = run("yes", key, say=P.Trouble("the key isn't right", True))
    check("a wrong key isn't saved", code == 1 and key not in env.read_text() and "isn't right" in shown)
    sent.clear()
    code, shown = run("yes", f"  {key} \n")
    check("a good key is tried with made-up lines, saved, and picks from now on", code == 0 and P.key_of("minimax", env) == key and P.chosen(choice) == "minimax" and "It works" in shown and "lamp" in str(sent), shown)
    check("...it's never on screen, only you can read the file, and the rest of it stays", key not in shown and env.stat().st_mode & 0o777 == 0o600 and env.read_text().startswith("OTHER=stays\n# note\n"), oct(env.stat().st_mode))
    run("yes", "", a=("minimax", "--delete"))
    check("you can delete it again", P.key_of("minimax", env) == "" and P.chosen(choice) == "" and "OTHER=stays" in env.read_text())
    check("both files stay off GitHub", {".env", "picker.json"} <= set((ENGINE / ".gitignore").read_text().split()))

    # in the chat
    qwen = Qwen([1])
    ad, say, _ = winter(w, Reader({"fell off": 0.7, "bought the blue": 0.72}), qwen, "pk1", switches=Settings(notes=False))
    ad.picker.name, ad.picker.service, ad.picker.key, ad.picker.both = "minimax", Net(), "x" * 20, False
    sent.clear()
    out = say("what happened with the bike?")
    check("in the chat: it picks from your real lines, and you see who picked and what it cost", [j for *_, j in sent] == ["line"] and not qwen.asked and "MiniMax M3 picked" in out and "410 tokens · $" in out and "blue bike" in answer(out), (sent, out))
    check("...and it sees the evidence behind every line", all("(evidence " in x and " found by " in x for x in sent[0][1][-1]["content"].split("\n\n")[1].split("\n")), sent[0][1][-1]["content"])
    out = say("k13")
    check("k13 shows what was picked, with its address", "MiniMax M3 → 0x01:" in out and "what happened with the bike?" in out and "410 tokens" in out and "1 pick," in out, out)
    check("...and it's no answer about you: only the question is kept, never your lines", b"blue bike" not in (w.tmp / "trails_pk1" / steplog.FILE).read_bytes())
    check("you can ask for it in words", all(box.by_rules(x, ad.kit)[0] is box.TOOLS[-1] for x in ("pick history", "what did minimax pick?", "how much did minimax cost?")))
    keep, P.CHOICE = P.CHOICE, w.tmp / "chat_choice.json"
    keep_keys, P.KEYS = P.KEYS, w.tmp / "chat.env"
    try:
        check("/picker tells who picks and what goes online", "MiniMax M3 picks the numbers, alone" in say("picker") and "Never your notes" in say("picker"))
        check("/picker qwen: everything stays here again", "stays on this PC" in say("picker qwen") and not ad.picker.service and P.chosen() == "" and (sent.clear(), say("what happened with the bike?"), sent)[2] == [])
        check("/picker span without a key: she tells you where to put it in", "has no key yet" in say("picker span") and not ad.picker.service)
        check("/picker nonsense changes nothing", "I know these" in say("picker banana"))
    finally:
        P.CHOICE, P.KEYS = keep, keep_keys
    before = len(ad.log.picks(99))
    out = say("sk-api-abcdefgh1234567890xyz")
    check("you paste a key in the chat: it isn't saved or sent", "looks like a key" in out and b"abcdefgh1234567890" not in b"".join(f.read_bytes() for f in (w.tmp / "trails_pk1").iterdir()) and len(ad.log.picks(99)) == before)
    qwen = Qwen([1])
    fresh = world()                                          # with its notes as they were
    quiet(run_setup, fresh)
    ad, say, _ = winter(fresh, Reader({"ike plans": 0.75, "fell off": 0.72}), qwen, "pk2")
    ad.picker.name, ad.picker.service, ad.picker.key, ad.picker.both = "minimax", Net(), "x" * 20, True
    sent.clear()
    out = say("what happened with the bike?")
    check("one of your notes is on the list: nothing is sent, Qwen picks alone, also when both pick", not sent and qwen.asked and "notes stay on this PC" in out, (len(sent), len(qwen.asked), [(x["text"][:40], x["kind"]) for x in ad.brain.h.items if x["kind"] == "note"], out))


def raises(f, kind):
    try:
        f()
    except kind as e:
        return e
    return None


def the_judge(w):
    answer = lambda out: out.split("🧭")[0].split("\n")[0]
    print("\nJ. The tiny judge")
    b = brain_for(w)
    t = S2_find.start(b, "what happened with the bike?")
    S2_find.look(b, t, 1)
    for n, h in enumerate(sorted(t.hits.values(), key=lambda h: h.item)):
        h.judged = 0.2 + 0.03 * n
    hits = list(t.hits.values())
    numbers = J1_numbers.table(b, t, hits)
    check("one number for each clue, for every line", numbers.shape == (len(hits), len(settings.JUDGE)) and J1_numbers.NAMES == settings.JUDGE and np.isfinite(numbers).all())
    hits = [h for h in hits if b.h.items[h.item]["kind"] == "message" and not b.h.items[h.item]["text"].endswith("?")]
    check("only lines that may be the answer get a %", set(J2_judge.order(b, t, J2_judge.START)) == {h.item for h in t.hits.values() if not b.h.items[h.item]["text"].strip().endswith("?")} and set(J2_judge.order(b, t, J2_judge.START, False)) == {h.item for h in hits}, [b.h.items[h.item]["text"][-30:] for h in t.hits.values() if h.item not in J2_judge.order(b, t, J2_judge.START)])
    p = J2_judge.order(b, t, J2_judge.START, False)
    check("before any practice: the order of the small reading model. Together 100%", sorted(p, key=lambda i: -p[i]) == [h.item for h in sorted(hits, key=lambda h: -h.judged)] and abs(sum(p.values()) - 1) < 1e-9)
    check("a broken judge has no opinion", J2_judge.order(b, t, (1.0, 2.0)) == {} and J2_judge.order(b, t, (float("nan"),) * 8) == {})
    two = [type("H", (), {"item": n, "judged": j})() for n, j in enumerate((0.9, 0.9, 0.2))]
    check("sure only if it's far ahead and the line really answers", J4_decide.decide({0: .05, 1: .9, 2: .05}, two) == ([two[1], two[0], two[2]], True) and not J4_decide.decide({0: .4, 1: .5}, two)[1]
          and not J4_decide.decide({2: .95}, two)[1])

    read, q = {"fell off": 0.7, "bought the blue": 0.72}, "what happened with the bike?"
    long_first = tuple(5.0 if x == "how long it is" else 1.0 if x == "how well it answers" else 0.0 for x in settings.JUDGE)
    ad, say, _ = winter(w, Reader(read), Qwen(["down"]), "j1", switches=Settings(judge=long_first))
    out = say(q)
    check("the judge decides who's first, and it's in the trail", "fell off" in answer(out) and {"J2", "J4"} <= set(ad.path), (ad.path, out))
    ad, say, _ = winter(w, Reader(read), Qwen(["down"]), "j2")
    say(q)
    check("no settings: no judge", "J2" not in ad.path, ad.path)
    check("it's sure: Qwen isn't asked", (lambda x: (x[1](q), "S5" not in x[0].path and "J4" in x[0].path)[1])(winter(w, Reader({"fell off": 0.95}), Qwen([1]), "j4", switches=Settings(judge=long_first, notes=False))))
    check("no line has enough evidence: the judge can't change that", "fell off" not in answer(winter(w, Reader({}), Qwen([1]), "j5", switches=Settings(judge=long_first))[1](q)))
    file = w.tmp / "judge.json"
    settings.save(Settings(judge=long_first, fixes=False), "t", file)
    check("its numbers are saved, and a broken one turns it off", settings.load(file) == Settings(judge=long_first, fixes=False)
          and (file.write_text(file.read_text().replace('"rare words": 0.0', '"rare words": NaN')), settings.load(file).judge)[1] == (), file.read_text())
    check("she says that it's on", "the tiny judge" in start.turned_on(Settings(judge=long_first)) and "judge" not in start.turned_on(Settings()))
    res = w.tmp / "judge_res"
    R6_ask.leave(Settings(judge=long_first), ["the tiny judge + Qwen"], (60, 50, 100), "Clearly better.", "m9", file=w.tmp / "j9.json", results=res)
    check("she only turns it on after your yes, with the numbers it learned", settings.load(w.tmp / "j9.json").judge == () and R6_ask.answer(True, w.tmp / "j9.json", res).judge == long_first and settings.load(w.tmp / "j9.json").judge == long_first)


def the_fight(w):
    print("\nS4. Truth against truth")
    b = brain_for(w)
    t = S2_find.start(b, "what happened with the bike?")
    new = S2_find.look(b, t, 1)
    hits = {b.h.items[h.item]["text"]: h for h in t.hits.values()}
    fell, bought = hits["i fell off the blue bike and hurt my knee"], hits["i bought the blue bike"]
    old, S4_bar.ALIKE = S4_bar.ALIKE, 0.95
    def at(a, c, n=1, new=new, last=None):
        fell.judged, bought.judged = a, c
        return S4_bar.fight(b, t, [fell, bought], new, n, last)
    f = at(0.95, 0.2)
    check("two stacks, each with its own evidence", len(f.stacks) == 2 and f.winner.top is fell and f.other.top is bought and f.winner.why and f.other.why, f)
    check("one far ahead: done in one round", f.says == S4_bar.WINS and f.far_ahead, f)
    f = at(0.75, 0.7)
    check("it's close: loop again", f.says == S4_bar.AGAIN and f.lead < S4_bar.LEAD, f)
    g = at(0.75, 0.7, 2, last=f)
    check("winning again after a new way of looking counts", g.winner.points == f.winner.points + 1 and "won again after looking a new way" in g.winner.why, (f, g))
    g = at(0.75, 0.7, 2, new=[], last=f)
    check("nothing new came in: that doesn't count, and she stops looping", g.winner.points == f.winner.points and g.says == S4_bar.TIE, g)
    check("still close after 3 rounds: a tie, never a coin flip", at(0.7, 0.7, 3).says == S4_bar.TIE)
    check("both are bad: not sure", at(0.1, 0.05, 3, last=f).says == S4_bar.NOT_SURE and at(0.1, 0.05).says == S4_bar.AGAIN)
    check("a bar stays between 0 and 10", all(0 <= s.points <= 10 for x in (0.3, 0.6, 1) for s in at(x, 0).stacks) and len(S4_bar.draw(0)) == len(S4_bar.draw(10)) == 10)
    check("nothing found at all: not sure", S4_bar.fight(b, t, [], [], 3, None).says == S4_bar.NOT_SURE)
    S4_bar.ALIKE = 0.3
    check("lines that say the same thing are one stack", len(at(0.75, 0.7).stacks) == 1 and "said on 2 days" in at(0.75, 0.7).winner.why, at(0.75, 0.7))
    S4_bar.ALIKE = old
    check("vector and moments are one source, not two", S2_find.SOURCE["meaning"] == S2_find.SOURCE["moment"] != S2_find.SOURCE["graph"])
    t = S2_find.start(b, "what do you think about pineapple pizza?")
    new = S2_find.look(b, t, 1)
    love, hate = (next(h for h in t.hits.values() if x in b.h.items[h.item]["text"]) for x in ("love pineapple", "hate pineapple"))
    love.judged, hate.judged = 0.95, 0.94
    f = S4_bar.fight(b, t, [love, hate], new, 1)
    check("a yes and a no are never on the same stack", len(f.stacks) == 2, f)
    check("a newer message that disagrees takes some away, so the newer one leads", f.winner.top is hate and f.other.newer == hate.addr, f)


def the_switches(w):
    print("\nThe switches")
    file = w.tmp / "settings.json"
    check("no file: the numbers I started with", settings.load(file) == Settings() and (Settings().rounds, Settings().votes, Settings().stasis) == (3, 1, False))
    mine = Settings(2, 3, True, tuple(float(x) for x in range(7)), ((7, 8, 9, 10),))
    settings.save(mine, "test", file)
    check("saved and loaded: the same", settings.load(file) == mine, settings.load(file))
    good = json.loads(file.read_text())
    for name, bad in {"half a file": "{oops", "a list": "[1]", "a missing number": json.dumps(good | {"learned": {"start": 1}}), "9 rounds": json.dumps(good | {"rounds": 9}),
                      "not a number": json.dumps(good | {"learned": {k: "x" for k in good["learned"]}}), "endless": json.dumps(good | {"learned": {k: float("nan") for k in good["learned"]}})}.items():
        file.write_text(bad)
        check(f"broken settings ({name}): she still starts, with the first numbers", settings.load(file) == Settings(), settings.load(file))
    def new_table(first, name):
        """What a program says on the screen when it makes a new table, like your notes"""
        code = f"import sys; sys.path[:0] = [{str(ENGINE)!r}, {str(ROOT)!r}]; import {first}; import lancedb, pyarrow; lancedb.connect({str(w.tmp / name)!r}).create_table('t', pyarrow.table({{'a': [1]}}), mode='overwrite')"
        r = subprocess.run([sys.executable, "-c", code], cwd=w.tmp, capture_output=True, text=True, env={k: v for k, v in os.environ.items() if k != "LANCEDB_LOG"})
        return "broke" if r.returncode else r.stdout + r.stderr
    loud, quiet_ones = new_table("json", "q1"), [new_table("paths", "q2"), new_table("test_stack.setup_brain", "q3")]
    check("the database's own warnings don't cut through the pink bar", "WARN" in loud and quiet_ones == ["", ""], (loud, quiet_ones))
    check("a bar means something only if it was seen often enough", settings.meant(Settings(bars=((7, 8, 5, 9), (9, 10, 3, 4))), 7) == (5, 9) and settings.meant(Settings(bars=((9, 10, 3, 4),)), 9) is None)

    b = brain_for(w)
    t = S2_find.start(b, "what happened with the bike?")
    new = S2_find.look(b, t, 1)
    hits = {b.h.items[h.item]["text"]: h for h in t.hits.values()}
    fell, bought = hits["i fell off the blue bike and hurt my knee"], hits["i bought the blue bike"]
    old, S4_bar.ALIKE = S4_bar.ALIKE, 0.95
    at = lambda a, c, s, n=1: (setattr(fell, "judged", a), setattr(bought, "judged", c), S4_bar.fight(b, t, [fell, bought], new, n, None, s))[2]
    learned = Settings(learned=(-1.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0))
    f = at(0.9, 0.5, learned)
    check("learned points: the bar is a chance", abs(f.winner.chance - 1 / (1 + 2.718281828 ** -(S4_bar.logit(0.9) - 1))) < 1e-6 and f.winner.points == round(10 * f.winner.chance), f.winner)
    check("...and the chance decides, not the match", at(0.5, 0.45, Settings(learned=(-9.0, 1.0, 0, 0, 0, 0, 0)), 3).says == S4_bar.NOT_SURE and at(0.5, 0.45, Settings(), 3).says != S4_bar.NOT_SURE)
    check("the evidence never holds the words, only 6 numbers", len(f.winner.evidence) == len(settings.EVIDENCE) == 6 and all(isinstance(x, (int, float)) for x in f.winner.evidence), f.winner.evidence)
    v9 = Settings(stack=False)
    check("without your stack, stasis on: it counts instead of 'found in 2 ways'", "found in 2 ways" in at(0.9, 0.5, v9).winner.why and any(x.startswith("stasis") for x in at(0.9, 0.5, replace(v9, stasis=True)).winner.why)
          and "found in 2 ways" not in at(0.9, 0.5, replace(v9, stasis=True)).winner.why)
    one = lambda on: S4_bar.count(replace(f.winner, evidence=(0.5, 1, 0, 0, 0, 0.1)), Settings(stasis=on)).points
    check("stasis off: how steady a line is gives no points", (one(False), one(True)) == (4, 2), (one(False), one(True)))
    one = lambda on: S4_bar.count(replace(f.winner, evidence=(0.5, 1, 0, 0, 0, 0.0), why=["match", "found in 2 ways"]), Settings(once=on))
    check("one source counts once: 2 searches finding it gives no points", (one(False).points, one(True).points) == (4, 2) and "found in 2 ways" not in one(True).why, (one(False), one(True)))
    check("1 round: she never asks to look again", at(0.75, 0.7, Settings(rounds=1)).says != S4_bar.AGAIN and at(0.1, 0.05, Settings(rounds=1)).says == S4_bar.NOT_SURE)
    S4_bar.ALIKE = old
    order = []
    for on in (False, True):
        t = S2_find.start(b, "what happened with the bike?")
        read = type("R", (), {"scores": lambda s, q, x: (order.append(list(x)), [0.5] * len(x))[1]})()
        b.focus.reranker = read
        S3_rank.rank(b, t, S2_find.look(b, t, 1), 1, type("W", (), {"check": lambda s, c: type("V", (), {"result": "ok", "all": []})()})(), {}, Settings(stasis=on, notes=False))
    check("stasis on: another order of what gets read", len(order) == 2 and order[0] != order[1], order)

    lines, seen = ["a", "b", "c", "d"], []
    def ballots(*said):
        said = iter(said)
        def chat_json(self, m, s, max_tokens=0, temperature=0):
            seen.append(temperature)
            x = next(said)
            if x == "down":
                raise TimeoutError("down")
            return x if isinstance(x, str) else json.dumps({"pick": x})
        return type("Q", (), {"chat_json": chat_json})()
    vote = lambda *said: (seen.clear(), S5_pick.pick("q", lines, ballots(*said), "Maddi", 3))[1]
    check("3 votes: the majority wins", vote([1, 2], [2, 3], [2]) == ("picked", [1]) and seen == [0.7] * 3, vote([1, 2], [2, 3], [2]))
    check("two the same: the third can't change it, so he isn't asked", vote([2], [2]) == ("picked", [1]) and len(seen) == 2)
    check("the votes split: none, so she looks again", vote([1], [2], [3]) == ("none", []))
    check("the one most of them put first comes first", vote([3, 1], [3, 1, 2], [1, 3]) == ("picked", [2, 0]), vote([3, 1], [3, 1, 2], [1, 3]))
    check("he's down: no waiting for every vote", vote("down", [1], [1]) == ("no answer", []) and len(seen) == 1)
    check("one broken vote is no problem, two are", vote("{oops", [1], [1]) == ("picked", [0]) and vote("{oops", "{oops", [1]) == ("no answer", []))
    ad, say, _ = winter(w, Reader({"fell off": 0.6, "bought the blue": 0.55}), Qwen([2]), "sw1", switches=Settings(rounds=1))
    out = say("what happened with the bike?")
    check("the chat uses the switches: 1 round is 1 round", "round 1" in out and "round 2" not in out, out)
    ad, say, _ = winter(w, Reader({"fell off": 0.95}), Qwen(), "sw2", switches=Settings(learned=(-1.0, 1.0, 0, 0, 0, 0, 0), bars=((0, 10, 17, 20),)))
    out = say("what happened with the bike?")
    check("learned points: the bar shows its %, and what it meant in the test", re.search(r"A █+░* +\d+%", out) and "right 17 of 20 times in the truth test" in out, out)
    check("without a test it never claims that", "truth test" not in winter(w, Reader({"fell off": 0.95}), Qwen(), "sw3")[1]("what happened with the bike?"))
    ad, say, _ = winter(w, Reader({}), Qwen(), "sw4", switches=None)
    check("she says what's on when she starts", start.turned_on(Settings()) == "your whole stack, 3 rounds" and start.turned_on(mine) == "your whole stack, 2 rounds, 3 votes, probability stasis, learned points")


def the_healing():
    print("\nHealing")
    whole = ["i love pizza", "yeah i know what it is", "thats just how they are", "i wanna be", "oh my", "come on", "it better be", "idk where he is", "kind of", "i do like it",
             "why do you ask and?", "the end.", "hi @viewer1", "good for you", "somewhere in the u s a", "yes it was", "that one is mine", "me and @viewer1 and @viewer2", ""]
    cut = ["the only yogurt i eat is", "my favorite game is", "thats my combo guilty pleasure a", "i love burritos and", "i cant because", "i went to", "its like", "i eat a lot of", "im from"]
    check("a whole sentence is left alone", not [x for x in whole if H1_finish.cut_off(x)], [x for x in whole if H1_finish.cut_off(x)])
    check("a cut-off one is noticed", not [x for x in cut if not H1_finish.cut_off(x)], [x for x in cut if not H1_finish.cut_off(x)])
    f = lambda text, n, q, words, where, row=5, paint=lambda x: x: H1_finish.into(text, n, q, H1_finish.Half(words, where, 3, row), paint)
    check("into an answer of Winter's: the half gets its own number, the rest counts up",
          f("Yeah. The only one is. [1] Before that: I hate it. [2]\n   [1] a   [2] b", 1, "the only one is", "Greek one", "after") == "Yeah. The only one is [1] greek one [2]. Before that: I hate it. [3]\n   [1] a   [3] b",
          f("Yeah. The only one is. [1] Before that: I hate it. [2]\n   [1] a   [2] b", 1, "the only one is", "Greek one", "after"))
    check("...before it too", f("So, greek one. [1]\n   [1] a", 1, "Greek one", "the only one is", "before") == "So, The only one is [1] greek one [2].\n   [2] a", f("So, greek one. [1]\n   [1] a", 1, "Greek one", "the only one is", "before"))
    check("...one word gets no number", f("Yeah. The only one is. [1] I hate it. [2]", 1, "the only one is", "kombucha", "after", None) == "Yeah. The only one is [1] kombucha. I hate it. [2]")
    red = lambda x: f"<{x}>"
    check("...and the colors stay right", f("Yeah. <The only one is.> [1]", 1, "the only one is", "Greek one", "after", 5, red) == "Yeah. <The only one is> [1] <greek one> [2].", f("Yeah. <The only one is.> [1]", 1, "the only one is", "Greek one", "after", 5, red))
    check("the quote isn't there: nothing is touched", f("Yeah. Something else. [1]", 1, "the only one is", "x", "after") is None and f("Yeah. The only one is. (really) [1]", 1, "the only one is", "x", "after") is None)

    real, chain = H1_finish.partner, {1: H1_finish.Half("b", "after", 3, 2), 2: H1_finish.Half("c", "after", 3, 3)}
    H1_finish.partner = lambda h, sources, row: chain.get(row)
    twice = H1_finish.mend(None, None, [2, 1])[0], H1_finish.mend(None, None, [1, 2])[0]
    H1_finish.partner = real
    check("cut off twice in a row: no line is shown two times", twice == ([2, 3, 1], [1, 2]), twice)

    chat = [("i dont like plain yogurt", "2025-07-21 10:00:00"), ("the only yogurt i eat is", "2025-08-15 14:02:00"), ("lol", "2025-08-15 14:02:05"), ("greek yogurt 0% fat", "2025-08-15 14:02:14"),
            ("my guilty pleasure is hot cheetos and", "2025-08-16 09:00:00"), ("kombucha", "2025-08-16 09:00:09"), ("nice stream today", "2025-08-16 09:00:20"),
            ("the worst snack is", "2025-08-17 09:00:00"), ("salad for sure", "2025-08-17 09:04:00"), ("my dream car is", "2025-08-18 09:00:00"), ("what was that song?", "2025-08-18 09:00:05"),
            ("my doctor is", "2025-08-19 09:00:00"), ("the best advice came from my", "2025-08-20 09:00:00"), ("therapist lol", "2025-08-20 09:00:05"),
            ("the funniest streamer is", "2025-08-21 09:00:00"), ("@viewer9 hello there friend", "2025-08-21 09:00:04"),
            ("we slept in a tent all weekend", "2025-08-22 09:00:00"), ("camping food is the best", "2025-08-22 09:00:06"), ("my back hurts now", "2025-08-22 09:00:12")]
    w = world(CHAT + chat)
    quiet(run_setup, w)
    ad, say, store = winter(w, Reader({"only yogurt": 0.95}), Qwen(), "h1")
    answer = lambda out: out.split("🧭")[0].split("\n")[0]
    out = say("what yogurt do you eat?")
    check("cut off: what you typed right after it is there too", answer(out) == "The only yogurt I eat is [1] greek yogurt 0% fat [2].", out)
    check("...both are checked against the real file, with their own address", out.count("T1 real words ✓") == 2 and "H1" in out and "🩹 healed: [1]" in out, out)
    check("...the same chat isn't shown twice", out.count("🧵") == 1, out)
    check("...and her own pick is still known", "only yogurt" in ad.transport.brain.h.store.rows[ad.transport.first]["text"])
    say("that's right")
    out = say("what yogurt do you eat?")
    check("'that's right' keeps both halves", answer(out) == "The only yogurt I eat is [1] greek yogurt 0% fat [2]." and "✅ proven" in out or "greek yogurt 0% fat" in answer(out).lower() and "✅ proven" in out, out)
    ad, say, _ = winter(w, Reader({"greek yogurt": 0.95}), Qwen(), "h2")
    check("she picked the second half: the first one is put in front", answer(say("what yogurt do you eat?")) == "The only yogurt I eat is [1] greek yogurt 0% fat [2].")
    check("...and the first line she picked is still the second half", "greek" in ad.transport.brain.h.store.rows[ad.transport.first]["text"])
    ad, say, _ = winter(w, Reader({"yogurt": 0.6}), Qwen([1, 2]), "h3")
    out = say("do you like yogurt?")
    check("yes / no answers are healed too", "The only yogurt I eat is [1] greek yogurt 0% fat [2]" in out and "I dont like plain yogurt [3]" in out and out.count("T1 real words ✓") == 3, out)
    ad, say, _ = winter(w, Reader({"guilty": 0.95}), Qwen(), "h4")
    out = say("whats your guilty pleasure?")
    check("one word, which Winter doesn't keep: it comes from the real file, with the line", answer(out) == "My guilty pleasure is hot cheetos and [1] kombucha." and "chat_messages.csv line" in out.split("healed")[1].split("\n")[0], out)
    ask = lambda part, name: answer(winter(w, Reader({part: 0.95}), Qwen(), name)[1]("what is it?" if 0 else f"what do you think about {part}?"))
    check("4 minutes later is a new thought. So it stays half a sentence, and she doesn't show it", "salad" not in ask("worst snack", "h5").lower() and "half a sentence" in ask("worst snack", "h5"), ask("worst snack", "h5"))
    check("a question after it doesn't finish it", "song" not in ask("dream car", "h6"), ask("dream car", "h6"))
    check("a message to someone else doesn't finish it", "hello" not in ask("funniest streamer", "h7"), ask("funniest streamer", "h7"))
    out = ask("camping food", "h11")
    check("two whole sentences right after each other are never joined", "camping food is the best" in out.lower() and "tent" not in out and "back hurts" not in out and "[2]" not in out, out)
    check("a private half stays private", "herapist" not in ask("best advice", "h8") and "best advice" in ask("best advice", "h8").lower(), ask("best advice", "h8"))
    ad, say, _ = winter(w, Reader({"only yogurt": 0.95}), Qwen(), "h9")
    real, H1_finish.mend = H1_finish.mend, lambda *a, **k: 1 / 0
    out = say("what yogurt do you eat?")
    H1_finish.mend = real
    check("the healing breaks: you still get the answer", answer(out) == "The only yogurt I eat is [1]." and "steering wheel" in out and "the loop broke" not in out, out)
    (w.path).write_text("time,body_full,channel\n")
    ad, say, _ = winter(w, Reader({"only yogurt": 0.95}), Qwen(), "h10")
    check("the chat file is gone: she says it can't be checked, and never invents a half", "0% fat" not in answer(say("what yogurt do you eat?")).lower() or "can't" in say("what yogurt do you eat?") or "changed" in say("what yogurt do you eat?"))

    print("\nLooking once more, and remembering why")
    easy = ["what do you mean by that", "are you serious right now", "i guess you never know", "well that happened", "thats what i said", "who even does that", "not like this",
            "you can say that again", "how is that possible", "i mean yeah", "so anyway", "i dont know about that", "it is what it is"]
    w = world(CHAT + MORE + [("meow meow kitty", "2025-08-15 14:02:00")] + [(x, f"2025-08-{n + 1:02d} 08:00:00") for n, x in enumerate(easy)])
    quiet(run_setup, w)
    class Picky(Qwen):
        def chat_json(self, messages, schema, max_tokens=0, temperature=0):
            self.asked.append(messages)
            return json.dumps({"pick": [] if len(self.asked) < 2 else [1]})
    q = Picky()
    ad, say, store = winter(w, Reader({}), q, "l1")
    out = say("meow")
    lists = [set(re.findall(r"^\[\d+\] (.*)$", m[1]["content"], re.M)) for m in q.asked]
    check("no line fits: she looks once more, with other lines", len(q.asked) == 2 and not lists[0] & lists[1] and "0x01:" in out and "H2" in ad.path, (lists, out))
    check("...and never one that brings up something new", not any(x in str(lists) for x in ("kitty", "coffee", "bike", "valorant", "pizza")), lists)
    ad, say, store = winter(w, Reader({}), Qwen([]), "l2")
    out = say("meow")
    check("still none: she says so, after 2 looks and never more", "don't have a real line" in out and len(ad.transport.llm.llm.asked) == 2, out)
    ad, say, store = winter(w, Reader({}), Qwen(["down"]), "l3")
    say("meow")
    check("Qwen is down: she doesn't ask again", len(ad.transport.llm.llm.asked) == 1)

    why = {}
    def reason(name, question, reader, qwen=None, first=()):
        ad, say, _ = winter(w, reader, qwen, f"y{name}")
        for x in first:
            say(x)
        out = say(question)
        rows = logged(w.tmp / f"trails_y{name}")
        why[name] = (rows[-1].get("why"), out)
    reason("a", "what happened with the bike?", Reader({"fell off": 0.95}))
    reason("b", "what happened with the bike?", Reader({}))
    reason("c", "what happened with the bike?", Reader({"fell off": 0.45, "bought the blue": 0.4}), Qwen([]))
    reason("d", "what coffee did you drink today?", Reader({"coffee": 0.95}))
    reason("e", "meow", Reader({}), Qwen([]))
    reason("f", "how is your therapist", Reader({}))
    reason("g", "what happened with the bike?", Reader({"fell off": 0.2}), Qwen([]))
    want = {"a": None, "b": "nothing", "c": "none fit", "d": "wrong time", "e": "no line fits", "f": "private", "g": "thin"}
    check("the trail remembers why she wasn't sure", {k: v[0] for k, v in why.items()} == want, {k: v[0] for k, v in why.items()})
    check("...and she says it, but never 'i never said that'", all(H3_why.WHY[want[k]] in why[k][1] for k in "bcdg") and not any("never said" in x for x in H3_why.WHY.values()), why["c"][1])


class Screen:
    """A tiny terminal: just enough to see what's left on the screen."""
    def __init__(self):
        self.rows, self.y, self.x = [""], 0, 0

    def isatty(self): return True
    def flush(self): pass

    def write(self, text):
        for part in re.findall(r"\033\[[?0-9;]*[A-Za-z]|\n|\r|[^\033\n\r]+", text):
            up = re.fullmatch(r"\033\[(\d+)A", part)
            if up:
                self.y -= int(up.group(1))
                assert self.y >= 0, "went above the screen"
            elif part == "\033[2K":
                self.rows[self.y] = ""
            elif part == "\n":
                self.y, self.x = self.y + 1, 0
                self.rows += [""] * (self.y + 1 - len(self.rows))
            elif part == "\r":
                self.x = 0
            elif not part.startswith("\033"):
                row = self.rows[self.y].ljust(self.x)
                self.rows[self.y] = row[:self.x] + part + row[self.x + len(part):]
                self.x += len(part)

    def show(self): return "\n".join(r.rstrip() for r in self.rows).rstrip()


def the_bar(w):
    print("\nThe pink bar")
    sc = Screen()
    sc.write("Winter: ")
    bar = pink.Pink(["route"], out=sc, live=True, before="\n", after="🤖 ")
    bar.start()
    bar.stage("route")
    bar.plan(pink.STEPS["maddi"])
    bar.stage("fight", "round 1")
    bar.versus([("A", 0.7, "i like tea"), ("B", 0.3, "i like coffee")])
    import time
    time.sleep(0.5)
    during = sc.show()
    check("while they fight you see A and B", "A " in during and "i like tea" in during and "B " in during and "FIGHT" in during, during)
    check("...and they fill up on their own", bar.level["A"] > 0.5 and bar.level["B"] < 0.31, bar.level)
    bar.stage("wheel")
    bar.finish("done")
    sc.write("hello")
    after = sc.show()
    check("at the end the steps stay, A and B go, and the answer comes under it", after.count("\n") == 2 and "✓ route" in after and "– heal" in after and "i like tea" not in after and after.endswith("🤖 hello"), after)
    bar.finish("again")
    bar.stage("find")
    check("finished is finished", sc.show() == after)
    check("an unknown step is no problem", pink.quiet().stage("nope") is None)
    check("words are cut to one line, an emoji counts as two", pink.fit("abc def", 20) == "abc def" and pink.fit("a" * 30, 10) == "a" * 7 + "..." and pink.fit("😀" * 9, 10) == "😀" * 3 + "...")
    long = pink.Pink(["make", "read"], live=False)
    long.stage("read", "question 30 of 100, about 12 min left")
    check("no room for the note next to the steps: it gets its own line, it never disappears", all("12 min left" in "".join(map(strip, long.lines(n))) for n in (46, 60, 120))
          and len(long.lines(120)) == 1 and len(long.lines(50)) == 2, [strip(x) for x in long.lines(50)])
    check("every width works", all(len(strip(x)) <= max(n, 12) for n in (40, 70, 100, 160) for x in pink.Pink(pink.STEPS["maddi"], live=False).lines(n)))
    for q, steps in {"what happened with the bike?": "maddi", "do you like coffee?": "maddi", "how many times did i say coffee?": "tool", "good morning": "chat"}.items():
        ad, say, _ = winter(w, Reader({"fell off": 0.95, "coffee": 0.8}), Qwen(), "b1")
        sc = Screen()
        ad.new_bar = lambda: pink.Pink(["route"], out=sc, live=True, before="\n", after="🤖 ")
        say(q)
        out = sc.show()
        check(f"one bar for '{q}', and it stays", [x for x in pink.STEPS[steps] if x not in out.lower()] == [] and out.count("route") == 1 and "✓ route" in out and "✗" not in out, out)
    went = []
    class Seen(pink.Pink):
        def stage(self, name, note=""):
            went.append(name)
            super().stage(name, note)
    ad, say, _ = winter(w, Reader({"coffee": 0.8}), Qwen(), "b3")
    ad.new_bar = lambda: Seen(["route"], live=False)
    real = ad.transport.inner.make_bar
    say("do you like coffee?")
    ad.transport.set = Settings(stack=False)
    say("do you like coffee?")
    check("the transport model and its checker show their steps in the same bar", {"find", "pick", "wheel"} <= set(went) <= set(pink.STEPS["maddi"]) and isinstance(real(), pink.Into)
          and isinstance(ad.transport.make_bar(), pink.Into), went)
    ad, say, _ = winter(w, Reader({}), Qwen(), "b2")
    sc = Screen()
    ad.new_bar = lambda: pink.Pink(["route"], out=sc, live=True)
    ad.transport.reply = lambda *a: 1 / 0
    try:
        say("good morning")
    except ZeroDivisionError:
        pass
    check("something broke: the bar says where, and the cursor comes back", "✗" in sc.show(), sc.show())


def the_joints():
    print("\nS6. Small words between real sentences")
    c = S6_show.connect
    a, b, d = ("i love pineapple pizza", "2025-08-01"), ("i hate pineapple pizza", "2025-11-03"), ("i ate it twice", "2025-11-04")
    check("one line is just that line", c([a]) == "I love pineapple pizza [1].")
    check("the same way: and", c([a, ("My cousin made it", "2025-08-02")]) == "I love pineapple pizza [1], and my cousin made it [2].", c([a, ("My cousin made it", "2025-08-02")]))
    check("the opposite, in the same month: but", c([a, (b[0], "2025-08-09")]) == "I love pineapple pizza [1], but I hate pineapple pizza [2].")
    check("the opposite, at another time: if you mean", c([a, b]) == "If you mean August 2025: I love pineapple pizza [1]. If you mean November 2025: I hate pineapple pizza [2].", c([a, b]))
    check("three lines", c([a, b, d]) == "If you mean August 2025: I love pineapple pizza [1]. If you mean November 2025: I hate pineapple pizza [2], and I ate it twice [3].", c([a, b, d]))
    check("a line without a feeling in the middle doesn't hide a 'but'", ", but I" in c([a, ("my cousin made it", "2025-08-02"), (b[0], "2025-08-09")]))
    code = (ENGINE / "S6_show.py").read_text().split('"""', 2)[2]
    check("never 'because' or 'so'", '"because"' not in code and '"so"' not in code)


def only_numbers(w):
    print("\nNEVER_FORGET rule 3: nothing is generated")
    q = Qwen()
    g = only_picks.OnlyPicks(q)
    text, num = {"type": "object", "properties": {"answer": {"type": "string"}}}, {"type": "object", "properties": {"pick": {"type": "array", "items": {"type": "integer"}}}}
    def no(f):
        try:
            f()
            return False
        except only_picks.Generated:
            return True
    check("asked for a sentence: refused, and the AI is never even called", no(lambda: g.chat_json([], text)) and not q.asked)
    check("asked for a sentence hidden deeper: refused", no(lambda: g.chat_json([], {"type": "object", "properties": {"a": {"type": "array", "items": text}}})) and no(lambda: g.chat_json([], {})))
    check("asked to chat freely: refused", all(no(lambda f=f: getattr(g, f)("hi")) for f in ("stream", "generate", "no_evidence_reply")))
    check("asked for numbers: fine", json.loads(g.chat_json([], num))["pick"] == [1])
    ad, say, store = winter(w, Reader({"fell off": 0.6, "bought the blue": 0.6}), Qwen([1, 2]), "n1")
    check("every AI in her chat is behind this", all(isinstance(x, only_picks.OnlyPicks) for x in (ad.transport.llm, ad.transport.inner.inner.llm, ad.ai)))
    real = {" ".join(re.findall(r"[a-z0-9]+", r["text"].lower())) for r in ad.transport.brain.h.store.rows}
    out = say("what happened with the bike?").split("🧭")[0].split("\n   ")[0]
    parts = [" ".join(re.findall(r"[a-z0-9]+", re.sub(r"^(?:, |\. )?(?:and|but|If you mean \w+ \d+:) ", "", x).lower())) for x in re.split(r" \[\d\]", out) if re.search(r"[a-z]", x)]
    check("every sentence in an answer is a real message", len(parts) == 2 and all(p in real for p in parts), (out, parts))
    code = {p.name: p.read_text() for d in (ENGINE, ENGINE / "toolbox", ROOT / "autonomous", ROOT / "autonomous" / "jobs") for p in d.glob("*.py") if not p.name.startswith("test_")}
    check("no code of the engine or her own time asks the AI for text", not [n for n, c in code.items() if n != "only_picks.py" and re.search(r'"type": "string"|\.stream\(|\.generate\(', c)])
    check("NEVER_FORGET.md is there, with every file it names", all((ROOT / f).exists() for f in re.findall(r"`([\w./-]+\.py|[\w./-]+/)`", (ROOT / "NEVER_FORGET.md").read_text()) if "/" in f))


def the_rounds(w):
    print("\nS2. A new way every round")
    b = brain_for(w)
    t = S2_find.start(b, "what happened with the bike?")
    ways = []
    for n in (1, 2, 3):
        S2_find.look(b, t, n)
        ways.append({s for h in t.hits.values() for s in h.found})
    check("round 1: your whole stack at once", {"meaning", "rare words", "60/40", "PageRank"} <= ways[0], ways[0])
    old = S2_find.start(b, "what happened with the bike?")
    S2_find.look(b, old, 1, Settings(stack=False))
    check("...and with your stack switched off it's only meaning and rare words, like in v9", {s for h in old.hits.values() for s in h.found} == {"meaning", "rare words"})
    check("round 2 adds the graph", ways[1] - ways[0] and ways[1] - ways[0] <= {"graph", "links", "cabinet"}, ways[1])
    check("round 3 adds what was said around it", "moment" in ways[2] - ways[1], ways[2])
    b.c.private_topics.append("knee")
    check("a private question never searches", S2_find.start(b, "how is your knee?").private)
    b.c.private_topics.remove("knee")


def the_pick():
    print("\nS5. Qwen picks numbers")
    lines = ["i like tea", "i drink coffee", "nice stream"]
    p = lambda q: S5_pick.pick("what do you drink?", lines, q, "Maddi")
    check("he picks numbers", p(Qwen([2])) == ("picked", [1]))
    check("none is allowed", p(Qwen([])) == ("none", []))
    check("numbers that aren't there don't count", p(Qwen([9])) == ("no answer", []) and p(Qwen([2, 9]))[1] == [1])
    check("3 at most, none twice", p(Qwen([1, 1, 2, 3, 2]))[1] == [0, 1, 2])
    check("a broken reply is harmless", p(type("X", (), {"chat_json": lambda *a, **k: "{oops"})())[0] == "no answer" and p(Qwen(["down"]))[0] == "no answer")
    q = Qwen([2])
    p(q)
    check("he only sees the question and the lines, never an address", "0x" not in str(q.asked) and "[2] i drink coffee" in str(q.asked))


def the_engine(w):
    print("\nThe engine")
    q = "what happened with the bike?"
    answer = lambda out: out.split("🧭")[0]
    qwen = Qwen()
    ad, say, store = winter(w, Reader({"fell off": 0.95}), qwen, "e1")
    out = say(q)
    check("easy question: 1 round, and Qwen isn't asked", "fell off the blue bike" in out and "round 1" in out and "round 2" not in out and not qwen.asked, out)
    check("it shows the fight, the address and the trail", "A █" in out and "0x01:" in out and "trail: S1 → S2 → S3 → S4 → T1" in out, out)
    check("never 'proven' without a source that settles it", "best pick, not proven" in out)
    ad, say, _ = winter(w, Reader({"fell off": 0.6, "bought the blue": 0.55}), Qwen([2]), "e2")
    out = say(q)
    check("it's close: she loops, two stacks head to head, then Qwen picks a number", "round 2" in out and "     B █" in out and "S5" in out and "[1]" in answer(out), out)
    ad, say, _ = winter(w, Reader({"fell off": 0.6, "bought the blue": 0.55}), Qwen([1, 2]), "e2b")
    out = say(q)
    check("he picks two: they're joined with a small word", re.search(r"\[1\], (?:and|but) ", answer(out)), out)
    qwen = Qwen([])
    ad, say, _ = winter(w, Reader({"fell off": 0.8, "bought the blue": 0.2}), qwen, "e4")
    out = say(q)
    check("he says none of them makes sense: she loops again", "round 3" in out or out.count("round ") > 1, out)
    ad, say, _ = winter(w, Reader({"fell off": 0.4, "bought the blue": 0.35}), Qwen([]), "e4b")
    check("...and if it still doesn't, she's not sure", "Not sure" in say(q))
    ad, say, _ = winter(w, Reader({}), Qwen(), "e3")
    out = say(q)
    check("nothing answers it: she loops, then not sure", out.count("round ") >= 2 and "Not sure" in out and "0x01" not in answer(out), out)
    check("she never says she 'never talked about it'", "never" not in out)
    ad, say, _ = winter(w, Reader({"fell off": 0.8, "bought the blue": 0.6}), Qwen(["down"]), "e5")
    out = say(q)
    check("Qwen is down: the evidence decides", "fell off" in answer(out), out)
    ad, say, _ = winter(w, Reader({"fell off": 0.4}), Qwen(["down"]), "e6")
    check("Qwen is down and the evidence is thin: not sure", "Not sure" in say(q))

    ad, say, _ = winter(w, Reader({"huge burrito": 0.95, "coffee": 0.9}), Qwen(), "e7")
    out = say("what did you eat in july 2025?")
    check("a time in the question: a line from then", "huge burrito" in out and "T2 right time ✓" in out, out)
    ad, say, _ = winter(w, Reader({"coffee": 0.95}), Qwen(), "e8")
    out = say("what coffee did you drink today?")
    check("nothing from today: she says why, and no old line", "not from the time you asked" in out and "steered away" in out and "coffee every" not in answer(out), out)
    say("what coffee do you drink?")
    say("that's wrong")
    picked = [ad.transport.brain.h.store.rows[r]["text"] for r in ad.pending["rows"]]
    check("'that's wrong' still works, with other lines", 0 < len(picked) <= 6, picked)
    say("1")
    out = say("yo what coffee do u drink")
    check("...and next time it's proven, straight from the answer key", "✅ proven" in out and "S2" not in out.split("trail:")[1].split("\n")[0], out)

    ad, say, store = winter(w, Reads("coffee", 0.85), Qwen(), "e9")
    out = say("do you drink coffee?")
    check("yes / no is yes against no, with your own rules", "coffee" in out.lower() and "yes against no" in out and "round 1" not in out and "steering wheel" in out, out)
    out = say("do you like quantum physics?")
    check("yes / no with nothing found: not sure, not 'never'", "Not sure" in out and "never" not in out, out)
    ad.transport._loop = lambda *a: 1 / 0
    out = say("what coffee do you drink?")
    check("the loop breaks: the transport model still answers by itself, and it says so", "coffee" in answer(out).lower() and "loop broke" in out, out)
    ad.brain.lazy = type("L", (), {"get": lambda s: None, "problem": "missing"})()
    check("no reranker: the transport model answers by itself", say("what coffee do you drink?"))

    ad, say, _ = winter(w, Reader({"love pineapple": 0.95, "hate pineapple": 0.93}), Qwen([1, 2]), "e10")
    b = ad.transport.brain
    hide = next(i for i, x in enumerate(b.h.items) if "hate pineapple" in x["text"])
    real = S2_find.look
    def look(brain, t, n, *more):                                # the searches miss the newer message, only the graph knows it
        called = hide in t.hits                                  # it can only be there already if the fight called it
        out = [h for h in real(brain, t, n, *more) if h.item != hide]
        if not called:
            t.hits.pop(hide, None)
        return out
    S2_find.look = look
    out = say("what do you think about pineapple pizza?")
    S2_find.look = real
    check("a newer message says the opposite: it's called into the fight", "round 2" in out and "hate pineapple" in out.split("round 2")[1].split("wins")[0], out)
    check("...and both are shown, joined by when you said them", "If you mean" in answer(out) and "love pineapple" in answer(out) and "hate pineapple" in answer(out), out)


def small_talk():
    print("\nC1 C2. Small talk")
    # one-word messages are in the file, but Winter's importer leaves them out
    mine = {"hello": "hi|hello|yo|hey there|whats up", "how are you": "im good|im so tired", "wyd": "nothing much|just got home", "thanks": "np|youre welcome", "bye": "bye|see you later",
            "gn": "good night|gn", "good morning": "good morning", "lol": "lmao|hahaha", "meow": "meow meow|meow", "bow wow": "woof", "i love you": "love you too", "you suck": "rude|damn",
            "sorry": "its ok|np", "youre cute": "ty", "what?": "nvm", "nice": "cool|i see", "no": "i see|its ok", "wow": "damn", "are you there?": "im here", "im back": "wb", "my dog died": "aww",
            "whats the capital of france?": "no idea"}
    lines = [x for v in mine.values() for x in v.split("|")]
    noise = ["thanks for the big lamp bob", "oh viewer7", "wow u like losing at chess", "hi bob", "hello zebra", "i want to die lol", "huh", "what do you mean", "you can say that again", "@viewer1 meow",
             "my therapist is good", "good morning therapist", "i dont know you", "lol sorry", "its ok to cry", "im good at chess", "yes chef"]
    w = world(CHAT + MORE + [(x, f"2025-10-{n % 28 + 1:02d} {10 + n % 9}:{n % 60:02d}:00") for n, x in enumerate(lines + noise)])
    quiet(run_setup, w)
    with open(w.path, "a", encoding="utf-8") as f:           # somebody else's message in the same file
        f.write("2025-10-30 10:00:00,Springfield,203.0.113.9,viewer2,howdy,howdy,somechannel,7\n")
    plain = lambda out: " ".join(re.findall(r"[a-z0-9]+", out.split("⏱")[0].lower().replace("'", "")))
    q = Qwen()
    ad, say, store = winter(w, Reader({}), q, "c1")
    got = {m: plain(say(m)) for m in mine if "capital" not in m}
    check("...without asking the AI, so it's instant", not q.asked, len(q.asked))
    got |= {m: plain(say(m)) for m in mine if m not in got}
    wrong = {m: (got[m], mine[m]) for m in mine if got[m] not in mine[m].split("|")}
    check("every kind of small talk gets a real line of the same kind", not wrong, wrong)
    out = say("hello")
    check("one-word lines come from the real file, and are checked there", "0x01@" in say("sorry") + say("wow") + say("meow") + "".join(say("hello") for _ in range(8)) and "your real words from 2025-10" in out, out)
    check("typos and long letters", [ad.kit.talk.kind(x) for x in ("hellop", "heyyyyy", "maow baow", "meow bawow", "thansk", "lolllll", "byeee", "HELLO!!", "mow", "😂", "?")]
          == ["hello", "hello", "animal", "animal", "thanks", "laugh", "bye", "hello", "animal", "laugh", "what"], [ad.kit.talk.kind(x) for x in ("hellop", "heyyyyy", "maow baow")])
    real = [x.strip() for f in ("brain_questions.txt", "joined/new_questions.txt") for x in open(ROOT / "test_stack" / f) if x.strip() and x[0] != "#"] + [
        "hey what games do you play", "how do you feel about sleep?", "how many times did i say hello?", "are you good at chess?", "what are you scared of?", "did you sleep well?", "do you love pizza?"]
    check("a real question is never taken for small talk", not [x for x in real if ad.kit.talk.kind(x)], [x for x in real if ad.kit.talk.kind(x)])
    many = [plain(say("hello")) for _ in range(10)]
    check("no lol for bad news", {plain(say("my dog died")) for _ in range(5)} == {"aww"})
    check("not the same hello every time", len(set(many)) >= 4 and all(a != b for a, b in zip(many, many[1:])), many)
    check("no 'good night' for a hello, and no names", not {"good night", "good morning", "gn", "hi bob", "hello zebra"} & set(many), many)
    check("somebody else's words are never used", "howdy" not in ad.transport.talk.short and "howdy" not in many)
    check("a line that brings up something new doesn't fit", [C2_nothing_new.fits(a, b) for a, b in (("Oh viewer7...", "hello"), ("Thanks for the big lamp bob.", "k4"), ("Wow u like losing at chess.", "bow wow"),
          ("pizza is so good", "i ate pizza"), ("what do you mean", "mow"), ("i want to die lol", "want to die"), ("see 2024", "see you"))]
          == [False, False, False, True, True, False, False])
    seen = {plain(say(m)) for m in ("i just sat down", "ok so i was thinking", "guess what happened", "blah blah", "zzz") for _ in range(3)}
    check("...so she never says one of those", not seen & {"oh viewer7", "thanks for the big lamp bob", "wow u like losing at chess", "hi bob", "hello zebra"}, seen)
    out = say("whats the capital of france?")
    check("a question she can't know: your own 'no idea', and what she can do", plain(out) == "no idea" and "what I can look up" in out, out)
    q = Qwen()
    ad, say, store = winter(w, Reader({}), q, "c2")
    out = "".join(say(x) for x in ("i want to kill myself", "i dont want to live anymore", "im suicidal", "sometimes i just wanna die"))
    check("someone may want to hurt themselves: help, never a line from a chat", out.count("988") == 4 and "0x01" not in out and not q.asked, out)
    fine = ["my phone is going to die", "im gonna die laughing", "what do you think about suicide squad?", "i dont want to live in texas", "i killed it today", "i dont wanna wake up at 6"]
    check("...but not for a phone, a movie or a joke", not [x for x in fine if S1_route.hurting(x)], [x for x in fine if S1_route.hurting(x)])

    import csv
    with open(w.path, encoding="utf-8", newline="") as f:
        file = [r["body_full"].lower() for r in csv.DictReader(f) if r["login"] == "agentmaddi" and "therapist" not in r["body_full"]]
    times = lambda word: sum(word in re.findall(r"[a-z]+", x) for x in file)
    out = {x: say(f"how many times did i say {x}?") for x in ("hello", "lmao", "coffee", "howdy")}
    check("counting means every message in the file, also the one-word ones, and only yours", all(f"{times(x)} message" in out[x] for x in ("hello", "lmao", "coffee")) and times("lmao") == 1
          and "0 times" in out["howdy"] and f"in all {len(file)} messages" in out["howdy"] and "✅ proven" in out["lmao"], out)

    print("\nTeaching her small talk")
    out = say("hello")
    said = plain(out)
    out = say("that's wrong")
    options = [plain(x.split("] ")[1].split("  2025")[0]) for x in strip(out).split("\n") if re.match(r"\s+\[\d\]", x)]
    check("that's wrong: she offers your other hellos", "won't use that line" in out and options and set(options) <= set(mine["hello"].split("|")) - {said}, (said, out))
    out = say("1")
    check("you pick one: saved", "Saved" in out, out)
    check("...and it counts for every hello, not only that word", {plain(say(x)) for x in ("hey", "yo", "hello", "hi there")} == {options[0]}, options)
    check("it's kept apart from real questions", all(e["question"].startswith("chat: ") for e in ad.transport.wheel.key.data.values()))
    check("undo", "took back" in say("undo") and "took back" in say("undo") and len({plain(say("hello")) for _ in range(8)}) > 2)
    said = plain(say("meow"))
    say("that's right")
    check("that's right on small talk", "chat: meow" in [e["question"] for e in ad.transport.wheel.key.data.values()] and {plain(say("meow")) for _ in range(4)} == {said}, said)
    say("k6")
    check("after a tool there's no small talk to correct", "looked up or counted" in say("that's wrong"))

    print("\nOther ways small talk can go")
    ad, say, store = winter(w, Reader({}), Qwen([]), "c3")
    out = say("i just sat down on it")
    check("nothing fits: your own 'huh' is the honest answer", plain(out) in ("huh", "what do you mean") and len(ad.transport.llm.llm.asked) == 2, out)
    rows = logged(w.tmp / "trails_c3")
    check("...and she remembers why", rows[-1].get("why") == "no line fits" and rows[-1]["picks"], rows[-1])
    n = len(store.saved)
    out = [say(x) for x in ("can you write me a poem about a bike?", "tell me a joke", "why is the sky blue")]
    check("asked to write or explain: she says why not, instead of making it up", all("don't make things up" in x for x in out) and len(store.saved) == n + 3, out)
    out = say("how is your therapist").lower() + say("good morning therapist").lower()
    check("private small talk stays private", out.count("private") + out.count("to myself") >= 2 and "therapist" not in out, out)
    say("meow")
    check("the trail shows the kind", ad.path == ["S1", "C1", "T1", "T6", "S6"] and "a hello gets a hello" in say("trail"), ad.path)
    addr = ad.transport.turn.rows[0].addr if ad.transport.turn else ""
    n = next(n for n, x in enumerate(w.path.read_text().splitlines(), 1) if ",hi,hi," in x)
    opened = say(f"0x01@{n}")
    check("typing 0x01@line opens that line, with what was typed around it", f"chat_messages.csv line {n}" in opened and "→ hi" in opened and "read 0x01@" not in opened, opened)
    k = next(n for n, x in enumerate(w.path.read_text().splitlines(), 1) if "good morning therapist" in x)
    check("...a private one stays closed, and so does somebody else's", "is private" in say(f"read 0x01@{k}") and "therapist" not in say(f"read 0x01@{k}")
          and "can't open" in say(f"0x01@{len(w.path.read_text().splitlines())}") and "can't open" in say("0x01@99999"))
    sc = Screen()
    ad.new_bar = lambda: pink.Pink(["route"], out=sc, live=True, before="\n", after="🤖 ")
    say("hello")
    check("the bar shows that the wheel checked it", "✓ wheel" in sc.show() and "– heal" in sc.show(), sc.show())
    whole = w.path.read_text()
    w.path.write_text(whole.replace(",hi,hi,", ",zz,zz,").replace(",yo,yo,", ",qq,qq,"))
    many = {plain(say("hello")) for _ in range(12)}
    check("the file changed while she was open: a line that isn't there anymore is never said", len(many) > 1 and not {"hi", "yo", "zz", "qq"} & many, many)
    w.path.write_text(whole)
    w.path.rename(w.path.with_suffix(".gone"))
    ad, say, store = winter(w, Reader({}), Qwen(), "c4")
    check("the chat file is gone: she still has the lines Winter keeps", plain(say("hello")) in ("hey there", "whats up"))
    small = world(CHAT + [("i drink black tea at work", "2025-08-19 08:00:00")])
    quiet(run_setup, small)
    ad, say, store = winter(small, Reader({}), Qwen([]), "c5")
    check("no line of that kind at all: she says so, instead of making one up", "don't have a real line" in say("meow") and "I only know what you said" in say("whats the capital of france?"))
    ad, say, store = winter(small, Reader({}), Qwen([1]), "c6")
    out = say("whats the capital of france?")
    check("a question she can't know is never answered with a guess", "I only know what you said" in out and "0x01" not in out, out)


def the_trail(w):
    print("\nThe trail")
    book = addresses()
    check("every address opens a real file", all((ROOT / f).exists() for a, (f, _) in book.items()), [f for f, _ in book.values() if not (ROOT / f).exists()])
    files = [p for folder in ("decision-model-branch", "decision-model-branch/toolbox", "decision-model-branch/healing", "decision-model-branch/talk", "decision-model-branch/learning", "decision-model-branch/judge", "decision-model-branch/picker", "decision-model-branch/stack", "truth-steering-wheel",
                              "autonomous", "truth-test") for p in (ROOT / folder).glob("[A-Z][0-9]*_*.py")]
    check("every step has an address", {str(p.relative_to(ROOT)) for p in files} == {f for f, _ in book.values()},
          {str(p.relative_to(ROOT)) for p in files} ^ {f for f, _ in book.values()})
    check("tools and addresses match", all(book[t.ADDRESS][0].endswith(t.__name__.split(".")[-1] + ".py") for t in box.TOOLS))
    check("a loop is short to read", trail.short(["S1", *["S2", "S3", "S4"] * 3, "S5", "T1", "S6"]) == "S1 → (S2 S3 S4) ×3 → S5 → T1 → S6")
    ad, say, _ = winter(w, Reader({"fell off": 0.95}), Qwen(), "t1")
    check("no answer yet: it says so", "no answer yet" in say("trail"))
    say("what happened with the bike?")
    out = say("trail")
    check("the word trail explains every step, with its file", "S2_find.py" in out and "find messages" in out and "T1_quote.py" in out, out)
    rows = logged(w.tmp / "trails_t1")
    check("every answer is written down once", len(rows) == 1 and rows[0]["trail"][0] == "S1" and rows[0]["picks"][0].startswith("0x01"), rows)
    ad.trails = Path("/proc/nope")
    check("it can't be written: you still get your answer", "fell off" in say("what happened with the bike?"))


def the_route(w):
    print("\nS1. The right door")
    ad, say, _ = winter(w, Reader({}), Qwen(), "r1")
    go = lambda q, llm=None, before="": S1_route.route(q, w.config, ad.router, ad.kit, llm, before)
    for q, want in {"do you remember past conversations?": "winter", "what can you do?": "winter", "what do we usually talk about the most?": "K1",
                    "what does our directory look like": "K2", "how many times did i say coffee?": "K3", "what do i talk about the most?": "K4",
                    "what did you say on 2025-07-15?": "K5", "how much space do i have left": "K6", "what's 15% of 230?": "K7", "what time is it?": "K8",
                    "what did you do while i was gone?": "K9", "what happened with the bike?": "maddi", "do you like coffee?": "maddi",
                    "what did you eat in july 2025?": "maddi", "how are you today?": "chat", "meow": "chat", "how is your therapist?": "private"}.items():
        r = go(q)
        check(f"{q} -> {want}", (r.tool.ADDRESS if r.tool else r.kind) == want, r)
    check("'what are they mostly about' means our chats, if that's what she just said", go("what are they mostly about", before="winter").tool is K1_chats and go("what are they mostly about").tool is None)
    qs = [x.strip() for f in ("brain_questions.txt", "joined/new_questions.txt") for x in open(ROOT / "test_stack" / f) if x.strip() and x[0] != "#"]
    check("70 normal questions: no tool grabs one", not [q for q in qs if box.by_rules(q)[0]], [q for q in qs if box.by_rules(q)[0]])
    r = go("find the total of messages with the word coffee", Qwen(tool=3, words=[9]))
    check("no rule fits: Qwen can pick a tool by number", r.tool is K3_count and r.about == "coffee" and r.by == "Qwen", r)
    check("Qwen can't make up what to look for: a word number that isn't there is nothing", go("find the thing i lost", Qwen(tool=3, words=[77])).kind == "chat")
    check("Qwen says 0, a wrong number, or nothing: just chat", all(go("find me something fun", q).kind == "chat" for q in (Qwen(tool=0), Qwen(tool=99), Qwen(["down"]))))
    q = Qwen(tool=2)
    check("small talk and writing never even ask him", [go(x, q).kind for x in ("meow", "lol nice", "how do i cook rice for two", "tell me a joke about cats")] == ["chat"] * 4 and not q.asked, q.asked)


def typed(w):
    print("\nTyping an address")
    ad, say, _ = winter(w, Reader({}), Qwen(), "ta")
    head = lambda out: out.split("⏱")[0]
    check("k4 is the same as asking for it", head(say("k4")) == head(say("what do i talk about the most?")) and "coffee" in say("K4") and "✅ proven" in say("k4?"), say("k4"))
    check("k3 coffee, k7 12*7", "messages" in say("k3 coffee") and "= 84" in say("k7 12*7") and "✅ proven" in say("use k3 coffee"), say("k3 coffee"))
    check("k3 alone: she says what's missing, with an example", "k3 coffee" in say("k3") and "k5 july 2025" in say("k5") and "k7 15% of 230" in say("K7"), say("k3"))
    check("k5 with a day, a month, or a month of last year", "huge burrito" in say("k5 july 15 2025") and "from july 2025" in say("k5 july 2025") and "from july 2025" in say("k5 july") and
          "✅ proven" in say("k5 july") and "huge burrito" in say("k5 july 15") and "✅ proven" in say("k5 july 15"), say("k5 july 15"))
    text = "i went to the beach with everyone and we stayed until it was dark and nobody wanted to leave because the water was so warm. " * 2 + "My burrito was cold. Then we drove home."
    rambling = "i was thinking about how nobody ever tells you that the burrito place closes early on sundays and then you stand there like an idiot with no dinner and no plan at all " * 2
    long = world(CHAT + MORE + [(text, "2025-07-20 10:00:00"), (rambling, "2025-06-02 10:00:00"), ("a burrito is always a good idea when it rains outside", "2025-07-21 10:00:00")])
    quiet(run_setup, long)
    ad, say, _ = winter(long, Reader({}), Qwen(), "tl")
    a, b, c = say("k3 burrito"), say("k5 july 20 2025"), say("what did you say in july?")
    check("a long message: one whole sentence of it, never half a one, so the wheel accepts it", all("✅ proven" in x for x in (a, b, c)) and "..." not in (head(a) + head(b) + head(c)).replace("[...]", "") and
          rambling.strip() in " ".join(a.split()) and "[...]" in b, (a, b, c))
    check("'what did you say in july' shows a few from different days, in good English", "from july 2025" in c and len(set(re.findall(r"^  (2025-07-\d\d)", c, re.M))) >= 4, c)
    ad, say, _ = winter(w, Reader({}), Qwen(), "ta")
    check("counting in a month without a year", "in july 2025" in say("how many times did i say burrito in july?") and "✅ proven" in say("k3 burrito in july"), say("k3 burrito in july"))
    check("k5 with something that isn't a date", "don't know when" in say("k5 coffee"), say("k5 coffee"))
    check("k2 with a folder", "S1_route.py" in say("k2 decision-model-branch") and "no folder called" in say("k2 nope"), say("k2 nope"))
    check("her other parts say what they do", "truth against truth" in say("s4").lower() or "enough evidence" in say("s4"), say("s4"))
    check("...every one of them", all(a in say(a.lower()) and book[1] in say(a) for a, book in addresses().items() if a[0] != "K"))
    check("a part that isn't there", "no K19" in say("k19") and "tools" in say("k19") and "goes from S0 to S6" in say("s9"), say("s9"))
    check("0x01:0001 still opens a memory", "matches the real file" in say("0x01:0001"))


def the_tools(w):
    print("\nThe tools")
    ad, say, store = winter(w, Reader({}), Qwen(), "to", turns=[(1, "meow"), (1, "do you like coffee?"), (2, "meow"), (2, "coffee is good"), (3, "meow"), (3, "my therapist said hi")])
    kit = ad.kit
    lines = lambda tool, about="": "\n".join(box.use(tool, kit, about).lines)
    out = lines(K1_chats)
    check("K1: our chats, counted", "3 chats, 5 messages" in out and '"meow" (3 times)' in out and "coffee (2 chats)" in out, out)
    check("K1: private messages are left out", "therapist" not in out)
    out = lines(K2_folder)
    check("K2: the real folder", f"{ROOT.name}/" in out and "truth-steering-wheel/" in out and "main.py" in out, out)
    check("K2: hidden and private folders aren't listed", not any(x in out for x in (".git", "venv", "__pycache__")))
    check("K2: one folder inside it", "S1_route.py" in lines(K2_folder, "decision model branch") and K2_folder.match("whats in test stack", "what's in test_stack?", "") == "test_stack")
    check("K2: nothing outside the project, ever", all(K2_folder.find(x) is None for x in ("..", "/etc", "../..", "~", ".git", "venv", "")))
    out = lines(K3_count, "coffee")
    real = [m for m in kit.messages if "coffee" in m.text]
    check("K3: counts messages, first and last", f"{len(real)} messages" in out and real[0].day in out and real[-1].day in out, out)
    check("K3: whole words only, plurals too", len(words.says("bike", kit.messages)) == sum("bike" in m.text for m in kit.messages) and not words.says("bik", kit.messages))
    check("K3: a word you never said is 0, not a guess", lines(K3_count, "zebra crossing").startswith("0 times"))
    check("K3: only in july", "1 message on 1 day in july 2025" in lines(K3_count, "burrito in july 2025"), lines(K3_count, "burrito in july 2025"))
    check("K3: private stays private", lines(K3_count, "therapist") == "That's private.")
    out = lines(K4_topics)
    check("K4: topics by day, no chatty words", "coffee" in out and "bike" in out and not any(f"  {x} " in out for x in ("every", "yeah", "said")), out)
    check("...also not in another form, like always or things", words.topics("i always think about things and people really going places") == []
          and words.topics("i always drink kombucha") == ["drink", "kombucha"])
    out = lines(K5_day, "on 2025-07-15")
    check("K5: the real lines of a day", "huge burrito" in out and "1 message from 2025-07-15" in out, out)
    check("K5: an empty day says so", "Nothing from" in lines(K5_day, "on 2024-01-01"))
    check("K6: never breaks, even without a graphics card", "Disk" in lines(K6_pc) and "GB free" in lines(K6_pc))
    sums = {"what's 15% of 230?": "= 34.5", "12*7": "= 84", "20% off 80": "= 64", "1,200 plus 34": "= 1,234", "9 divided by 0": "divide by zero", "2^10": "= 1,024",
            "whats 3 x 4": "= 12", "(2+3)*4": "= 20", "9**9**9": "can't work that out"}
    got = {q: lines(K7_math, q) for q in sums}
    check("K7: sums are right", all(v in got[q] for q, v in sums.items()), got)
    check("K7: only numbers, never code", all(K7_math.expression(x) is None for x in ("__import__('os')", "2025-07-11", "i have 2 cats", "5", "7/4/2025", "print(1+1)")))
    check("K8: the date", "Wednesday, December 23, 2026" in lines(K8_clock))
    check("K8: days until", "2 days" in lines(K8_clock, "christmas") and "9 days" in lines(K8_clock, "new year") and "That was" in lines(K8_clock, "2025 12 25"), lines(K8_clock, "new year"))
    check("K9: an empty diary says so", "empty" in lines(K9_diary))
    check("a tool that breaks says so", "broke" in "\n".join(box.use(K1_chats, box.Kit(w.config, ROOT), "").lines))

    print("\nTools in the chat")
    out = say("how many times did i say coffee?")
    check("proven: it was counted, and the quotes are real", "✅ proven" in out and "K3" in out and "T7" in out, out)
    check("saved like any other answer", store.saved[-1][0].startswith("how many") and "coffee" in store.saved[-1][1])
    check("'that's wrong' about a count is explained", "counted" in say("that's wrong"))
    out = say("what do we usually talk about the most?")
    check("the question she got wrong before", "meow" in out and "✅ proven" in out and "chatting" not in out, out)
    out = say("what does our directory look like")
    check("...and the other one", "decision-model-branch/" in out and "✅ proven" in out, out)
    check("tools: the list", all(t.ADDRESS in say("tools") for t in box.TOOLS))
    check("what can you do: the real list", "how many times" in say("what can you do?"))
    say("do you remember past conversations?")
    check("...then 'what are they mostly about'", "3 chats" in say("what are they mostly about"))
    before = K3_count.run
    K3_count.run = lambda kit, about: box.Out(("12 times", '"i never said this"'), ((kit.messages[0].addr, "i never said this"),), "x")
    out = say("how many times did i say coffee?")
    K3_count.run = before
    check("a tool with a wrong quote is not proven", "✅ proven" not in out and "not proven" in out, out)


def your_notes(w):
    print("\nYour notes")
    n = world(CHAT + MORE)
    f = n.tmp / "notes"
    (f / "food.txt").write_text("things i hate:\n- yogurt with fruit\n- cold soup\n\nfavorites\n\nthe best burrito is at the taco truck on 5th. i go there every friday.\n")
    (f / "food copy.txt").write_text((f / "food.txt").read_text())
    (f / "facts.txt").write_text("favorite yogurt = greek yogurt\nfavorite drink: black coffee\nmy password = hunter2\n")
    july = datetime(2025, 7, 15, 12, tzinfo=timezone.utc).timestamp()
    os.utime(f / "food.txt", (july, july))                   # the file is from july. That doesn't mean you said it then
    run_setup(n)
    q = "what did you say about the burrito?"
    go = lambda table, qwen=None, name="n1", **k: winter(n, Reader(table), qwen, name, **k)
    ad, say, store = go({"favorites": 0.7, "best burrito": 0.7, "huge burrito": 0.75}, Qwen([1, 2]))
    out = say(q)
    check("a message and a note answer together, each with its own number", "I ate a huge burrito with my cousin [1]. My note food" in out and 'under "favorites": the best burrito is at the taco truck on 5th [2].' in out, out)
    check("a note is never 'I said', and its file and line are in the evidence", "food" in out.split("[2]  0x")[1].split("\n")[0] and "line 7" in out, out)
    ad, say, store = go({"favorites": 0.8, "best burrito": 0.8, "huge burrito": 0.75}, Qwen([1, 2]), "n2a")
    out = say(q)
    check("nearly the same: your message comes first, because your 60/40 ranker knows it", out.strip().startswith("I ate a huge burrito") and "[2]" in out, out)
    ad, say, store = go({"favorites": 0.97, "best burrito": 0.97, "huge burrito": 0.5}, Qwen([1, 2]), "n2")
    out = say(q)
    check("the note is better: it comes first, and the message is number 2", out.strip().startswith("My note food") and "[1]. And I said: I ate a huge burrito with my cousin [2]." in out and "[2] twitch" in out, out)
    ad, say, store = go({"favorites": 0.9, "best burrito": 0.9}, Qwen([1]), "n3")
    say(q)
    check("that's right on a note", "Saved" in say("that's right") and "proven: you told me" in say(q), "")
    out = go({"things i hate": 0.9, "yogurt with": 0.95}, name="n4")[1]("what food do you hate?")
    check("a line that hangs under 'things i hate' is shown with it", 'under "things i hate": yogurt with fruit [1]' in out, out)
    s = ad.transport.wheel.sources
    piece = next(p for p in ad.kit.notes if "cold soup" in p.text)
    screen = lambda x: T1_quote.check(Pick(piece.addr, piece.text), s, x).result
    check("...without it, the wheel says no: it would say the opposite", screen("My note says: cold soup [1].") == "NO MATCH" and screen('under "things i hate": cold soup [1].') == "MATCH" and screen("cold noodles") == "NO MATCH")
    out = go({"favorites": 0.95, "best burrito": 0.95, "huge burrito": 0.7}, name="n5")[1]("what did you say about the burrito in july?")
    check("a note has no date you said it on, so it can't answer 'in july'", "My note" not in out and "huge burrito" in out, out)
    out = go({"favorites": 0.95, "best burrito": 0.95, "huge burrito": 0.7}, name="n6", switches=Settings(notes=False))[1](q)
    check("notes switched off: only messages", "My note" not in out and "huge burrito" in out, out)
    (f / "food.txt").write_text("nothing here anymore")
    (f / "food copy.txt").write_text("nothing here anymore either")
    out = go({"favorites": 0.95, "best burrito": 0.95}, name="n7")[1](q)
    check("you changed the note: she doesn't use the old words", "taco truck" not in out.split("steering wheel")[0] and "changed since" in out, out)

    b = brain_for(n)
    t = S2_find.start(b, q)
    S2_find.look(b, t, 1)
    note, msg = (next(h for h in t.hits.values() if b.h.is_note[h.item] == x) for x in (True, False))
    note.judged = msg.judged = 0.9
    days = S4_bar.measure(b, t, S4_bar.Stack([msg, note]), False, [], 0.0).evidence[2]
    check("a note next to a message isn't 'said on another day'", days == 0, days)

    check("a real line with an @name in the middle is still a real line", T1_quote.on_screen("yeah thanks @viewer1 for being so nice", 'he said: "yeah thanks @viewer1 for being so nice"') == "all"
          and T1_quote.on_screen("yeah thanks @viewer1 for being so nice", "yeah thanks for being mean") == "")

    print("\nK10. Your notes")
    ad, say, store = go({}, name="n8")
    out = say("notes")
    check("k10: how many notes and pieces, and the doubles", "4 notes" in out and "1 pair with the same text" in out and "counted" in out, out)
    out = say("do i have duplicate notes?")
    check("k10 doubles: which ones, and she never moves them", "food" in out and "=" in out and "the same" in out and "never move" in out, out)
    out = say("k10 bike")
    check("k10 bike: every line about it, straight from the file", "sell the blue bike before summer" in out and "plans.txt" in out and "proven" in out, out)
    check("...a note that changed isn't proven anymore", "not proven" in say("notes about burrito"))
    check("nothing about it: she says so", 'Nothing about "helicopters"' in say("search my notes for helicopters"))
    check("no notes at all: how to set them up", "--only-notes" in "\n".join(K10_notes.run(box.Kit(w.config, ROOT), "").lines))

    print("\nFacts: what's true right now")
    out = say("what's your favorite yogurt?")
    check("a line in facts.txt is a fact, with its address", "greek yogurt" in out and "facts.txt" in out and "proven: your saved facts" in out, out)
    check("a password in there never becomes one", "hunter2" not in say("facts") and "favorite drink" in say("facts"))
    out = say("remember my favorite yogurt is plain yogurt")
    check("you tell her a new one: the old one is closed", "it was greek yogurt" in out and "plain yogurt" in say("what is ur favorite yogurt") and "before that: greek yogurt" in say("k11 favorite yogurt"), out)
    ad, say, _ = go({}, name="n8")
    check("...and an old line in facts.txt doesn't undo it after a restart", "plain yogurt" in say("what's your favorite yogurt?"))
    check("every fact you typed points to where you said it", re.search(r"you told me, LOG:0001:\d\d", say("k11 favorite yogurt")), say("k11 favorite yogurt"))
    check("another question with the same word isn't that fact", "plain yogurt" not in say("do you like yogurt with fruit?").split("steering wheel")[0])
    check("forget: closed, but not lost", "isn't plain yogurt anymore" in say("forget my favorite yogurt") and "plain yogurt" in say("facts old") and "saved facts" not in say("what's your favorite yogurt?"))
    check("only saved when it's a fact", [facts.wants(x) for x in ("do you remember past conversations?", "remember me", "remember is it true?", "forget it", "remember the milk")] == [None] * 5, [facts.wants(x) for x in ("do you remember past conversations?", "remember me", "remember is it true?", "forget it", "remember the milk")])
    check("private things aren't saved", "looks private" in say("remember my password is hunter2") and "hunter2" not in say("facts"))
    f2 = facts.Facts(n.tmp / "f2.db")
    f2.from_notes([("0x02:0001", "favorite snack = chips", "x/facts.txt"), ("0x03:0001", "favorite snack = lies", "x/other.txt")])
    f2.from_notes([("0x02:0001", "favorite snack = nuts", "x/facts.txt")])
    one = f2.asked("whats your favorite snack")
    check("change the line in facts.txt: the new value is true now", one[1] == "nuts" and [r[1] for r in f2.history("favorite snack")] == ["chips", "nuts"], one)
    f2.from_notes([])
    check("take the line away: not true anymore", f2.now() == [] and len(f2.history("favorite snack")) == 2)


def learning(w):
    print("\nL1. One correction helps questions like it")
    enc = w.emb.encode_query
    key = lambda **e: {same_question(q): {"question": q, "right": [["0x01:0001", "i drink black coffee"]] if ok else [], "wrong": [] if ok else [["0x01:0002", "coffee is hot"]]} for q, ok in e["k"].items()}
    old, L1_like.MEANING = L1_like.MEANING, 0.3              # the stand-in model has another scale
    find = lambda q, **k: L1_like.find(q, key(k=k["k"]), enc)
    known = {"what coffee do you drink?": True}
    check("nearly the same question: your line comes along", list(find("which coffee do you usually drink?", k=known)[0]) == ["0x01:0001"])
    check("the same question isn't 'like it', that's a real correction", not find("what coffee do you drink", k=known)[0])
    for q in ("what tea do you drink?", "what coffee did you drink in july?", "what coffee don't you drink?", "do you drink coffee?", "where did you buy the bike?"):
        check(f"not alike: {q}", not find(q, k=known)[0], find(q, k=known))
    check("another way to ask for your opinion is the same question", find("how do you feel about iphones?", k={"what do you think about iphones?": True})[0] and not find("how do you feel about trucks?", k={"what do you think about iphones?": True})[0])
    check("like isn't hate", not find("what pizza do you hate?", k={"what pizza do you love?": True})[0])
    check("a line you called wrong is known too", find("which coffee do you usually drink?", k={"what coffee do you drink?": False})[1] == {"coffee is hot"})
    check("small talk stays out of it", not L1_like.find("chat hello there", {"x": {"question": "chat: hello there", "right": [["a", "b"]], "wrong": []}}, enc)[0])
    q, like = "what happened with the blue bike?", "what happened with ur blue bike back then?"
    table = {"bought the blue": 0.7, "fell off": 0.75}
    ad, say, _ = winter(w, Reader(table), Qwen([1]), "l1")
    before = say(like)
    say(q)
    ad.transport.wheel.key.mark(q, [Pick(*next((x["addr"], x["text"]) for x in ad.brain.h.items if x["text"] == "i bought the blue bike"))], right=True)
    out = say(like)
    check("in a real answer: 2 points more, and it says why", "i bought the blue bike" in out.lower() and "right for a question like this" in out and "L1" in out and "right for a question" not in before, out)
    check("...but it's never called proven", "not proven" in out and "proven: you told me" not in out)
    L1_like.MEANING = old

    print("\nL2. Past wins")
    wins = [("what tea do you drink?", "green tea"), ("what coffee do you drink?", "black coffee"), ("where is your secret?", "my therapist knows"), ("what do you eat?", "word " * 40)]
    got = L2_wins.pick("what coffee do you drink", wins, enc, lambda x: "therapist" not in x)
    check("never the same question, nothing private, nothing long", got == [("what tea do you drink?", "green tea")], got)
    ad, say, _ = winter(w, Reader({"bought the blue": 0.7, "fell off": 0.7}), Qwen([1]), "l2", switches=Settings(wins=True))
    ad.transport.wheel.key.mark("what do you drink in the morning?", [Pick("0x01:0001", "i drink black coffee every morning")], right=True)
    say(q)
    asked = ad.transport.llm.llm.asked[-1][1]["content"]
    check("on: Qwen sees one before he picks", "Right line: i drink black coffee every morning" in asked and asked.index("Examples") < asked.index("Now this one") and "L2" in ad.path, asked)
    ad.transport.set = Settings()
    say(q)
    check("off: he doesn't", "Examples" not in ad.transport.llm.llm.asked[-1][1]["content"] and "L2" not in ad.path)

    print("\nL3. Homework")
    space = w.tmp / "hw"
    ad, say, _ = winter(w, Reader({}), Qwen(), "l3", space=space)
    for x in ("what happened with the bike?", "what did you say about zebras?", "how is your therapist?", "meow"):
        say(x)
    t, version = ad.transport, ad.knows()
    private = lambda x: "therapist" in x
    due = lambda v=version: L3_homework.due(ad.log, t.wheel.key, v, space, private)
    check("only what went wrong, newest first, nothing private", due() == ["what did you say about zebras?", "what happened with the bike?"], due())
    sys.path.append(str(ROOT / "autonomous"))
    import homework as runner
    own = steplog.StepLog(space, "own time")
    bike = Reader({"fell off": 0.95})
    about_bikes = type("R", (), {"scores": lambda s, q, x: bike.scores(q, x) if "bike" in q else [0.02] * len(x)})()
    t.brain.lazy = t.brain.focus.reranker = about_bikes
    n = L3_homework.do(t, due(), version, space, own, runner.writer(space))
    done = L3_homework.read(space)
    check("she tries them, and finds what she can find now", n == 1 and done["last"]["tried"] == 2 and logged_own(space)[-1][1] == 1, done)
    check("nothing changed: she doesn't try them again", due() == [] and len(due("another version")) == 2)
    ad2, say2, _ = winter(w, Reader({}), Qwen(), "l3", space=space)
    page = strip(ad2.news())
    check("the morning page: how it went, and one question", "2 questions tried again, 1 found" in page and "bike" in page and "yes or no" in page and "fell off" in page, page)
    check("the weakest step is only shown when there's enough to say it", "fails the most" not in page)
    out = say2("yes")
    check("yes: that's the answer from now on", "Thanks" in out and "proven: you told me" in say2("what happened with the bike?"), out)
    check("...and it's no homework anymore", "what happened with the bike?" not in L3_homework.due(ad2.log, ad2.transport.wheel.key, "x", space, private))
    check("the page doesn't come back by itself", "tried again" not in ad2.news())
    check("homework: the list, any time", "✗ what did you say about zebras?" in say2("homework") and "✓ what happened with the bike?" in say2("homework"))
    ad3, say3, _ = winter(w, Reader({"fell off": 0.95}), Qwen(), "l3b", space=space)
    say3("homework")
    out = say3("no")
    check("no: she looks for another one", "not it" in out and "fell off" not in say3("what happened with the bike?").split("steering wheel")[0], out)
    check("yes when nobody asked is just talking", "Thanks" not in say3("yes"))
    thin = type("E", (), {"fights": [S4_bar.Fight(says=S4_bar.WEAK)]})()
    res = type("R", (), {"used_ids": [1], "route": "engine"})()
    check("a thin best guess doesn't bother you", not L3_homework.sure_enough(thin, res) and L3_homework.sure_enough(type("E", (), {"fights": []})(), res))
    (space / "homework.json").write_text("{broken")
    check("a broken homework file is no problem", L3_homework.read(space) == {"tried": {}, "last": {}} and ad2.news() is not None)

    print("\nK12. Ideas from your chat messages")
    yes = ("i should make an app that finds taco trucks", "business idea: selling shirts from a van", "what if we had a map of every bus stop", "i wanna start a youtube channel", "someone should build a robot that cleans")
    no = ("no idea what u mean by that bro", "good idea lol", "i need to make a decision about this", "i should go to bed now ok", "what a great idea my friend", "you should make sure of it")
    check("ideas are found, and other talk isn't", all(ideas.looks_like_one(x) for x in yes) and not any(ideas.looks_like_one(x) for x in no), [x for x in yes if not ideas.looks_like_one(x)] + [x for x in no if ideas.looks_like_one(x)])
    n = world(CHAT + [(x, f"2025-10-{k + 1:02d} 10:00:00") for k, x in enumerate(yes)] + [("my therapist said i should make an app", "2025-10-20 10:00:00")])
    (n.tmp / "notes" / "secret plan.txt").write_text("business idea: something only my notes know about")
    run_setup(n)
    say = winter(n, Reader({}), name="id")[1]
    out = say("ideas")
    check("k12: each with its date and address, newest first", "5 messages" in out and out.index("robot") < out.index("taco") and "2025-10-01" in out and "0x01:" in out and "proven: your" in out, out)
    check("your notes and private topics aren't used", "only my notes" not in out and "therapist" not in out and "not your notes" in out)
    check("ideas about one thing", "taco" in say("ideas about an app") and "robot" not in say("k12 app"))


def logged_own(space):
    return sqlite3.connect(space / steplog.FILE).execute("SELECT question, passed FROM turns ORDER BY passed").fetchall()


def the_step_log(w):
    print("\nThe step log")
    ad, say, _ = winter(w, Reader({"fell off": 0.95}), name="L1")
    say("what happened with the bike?")
    say("meow")
    ad.transport.brain.lazy = ad.transport.brain.focus.reranker = Reader({})
    say("what happened with the pizza?")
    rows = logged(w.tmp / "trails_L1")
    check("every turn has an address, and pass or fail", [(r["address"], r["passed"]) for r in rows] == [("LOG:0001:01", 1), ("LOG:0001:02", None), ("LOG:0001:03", 0)], rows)
    out = say("log")
    check("log: this chat, one line for every question", "LOG:0001:03" in out and "✗ what happened with the pizza?" in out and "✓ what happened with the bike?" in out, out)
    out = say("LOG:0001:01")
    check("open a turn: every step, what happened, and the addresses", "S4" in out and "wins" in out and "answered with: 0x01:" in out, out)
    out = say("log:0001:01:s4")
    check("open one step of it", "S4" in out and "S2 " not in out and "0x01:" in out, out)
    check("a wrong address says so", "There's no LOG:0099" in say("LOG:0099") and "wasn't used" in say("LOG:0001:02:S4") and "no LOG:0001:44" in say("log:0001:44"))
    check("'log 5' in a sentence is just talking", steplog.parse("log in please") is None and steplog.parse("own it") is None)
    ad.transport.brain.lazy = ad.transport.brain.focus.reranker = Reader({"fell off": 0.95})
    say("what happened with the bike?")
    say("that's right")
    check("that's right is written next to that answer", logged(w.tmp / "trails_L1")[-1]["you"] == "right", logged(w.tmp / "trails_L1")[-1])
    say("undo")
    check("...and undo takes it back", logged(w.tmp / "trails_L1")[-1]["you"] is None)
    say("what happened with the bike?")
    say("that's wrong")
    check("that's wrong too", logged(w.tmp / "trails_L1")[-1]["you"] == "wrong")
    log = ad.log
    was = log.tried("What happened with the bike?", same_question)
    check("she can look up what she tried before, and with which version of herself", was["you"] == "wrong" and len(was["version"]) == 10 and log.tried("never asked") is None, was)
    v = ad.knows()
    ad.transport.set = Settings(votes=3)
    check("the version changes when a switch changes", ad.knows() != v)
    ad2, say2, _ = winter(w, Reader({}), name="L1")
    say2("meow")
    check("opened again: a new session", logged(w.tmp / "trails_L1")[-1]["address"] == "LOG:0002:01")
    say2("how is your therapist")
    check("private questions stay hidden in the log", "therapist" not in say2("log") and "(private)" in say2("log"), say2("log"))
    old = w.tmp / "trails_old"
    old.mkdir()
    (old / "2025-01-02.jsonl").write_text(json.dumps({"time": "10:00:00", "question": "old one", "kind": "maddi", "trail": ["S1", "S6"], "why": "thin", "secs": 1.2, "picks": []}) + "\n{broken\n")
    for _ in range(2):
        steplog.StepLog(old).save("new one", "chat", ["S1"])
    rows = logged(old)
    check("the old daily files come along once, and stay where they are", [r["question"] for r in rows] == ["old one", "new one", "new one"] and rows[0]["passed"] == 0 and (old / "2025-01-02.jsonl").exists(), rows)
    check("which steps fail the most", steplog.StepLog(old).weak(1) == [] and log.weak(1)[0][0] == "S4", log.weak(1))
    old = w.tmp / "from_v7"
    first = steplog.StepLog(old)
    first.save("what pizza do you love?", "maddi", ["S1"], "")
    first.db.close()
    (old / steplog.FILE).rename(old / "log.db")
    waiting = steplog.there(old)
    again = steplog.StepLog(old)
    again.save("and now?", "maddi", ["S1"], "")
    check("the log got a better name, and nothing in it is lost", waiting and steplog.FILE == "question_pick_history.db" and [r["question"] for r in logged(old)] == ["what pizza do you love?", "and now?"]
          and not (old / "log.db").exists() and not steplog.there(w.tmp / "nothing_here"))
    check("the words of your messages are never in the log", b"fell off the blue" not in (w.tmp / "trails_L1" / steplog.FILE).read_bytes())
    ad.log = steplog.StepLog(Path("/proc/nope"))
    check("the log can't be written: you still get your answer", "fell off" in say("what happened with the bike") or "Not sure" in say("what happened with the bike"))


def the_diary(w):
    print("\nHer diary in the chat")
    space = w.tmp / "her2"
    space.mkdir()
    b = brain_for(w)
    pair = [(m.addr, m.text) for m in words.messages(b.h.store.rows, b.book.by_message()) if "pineapple" in m.text]
    notes = [{"id": "a1", "time": "2026-12-23 15:00", "title": "Something from a while ago", "lines": ['"i bought the blue bike"'], "quotes": []},
             {"id": "a2", "time": "2026-12-23 15:20", "title": "You said two different things", "lines": [f'[{n}] "{t}"' for n, (_, t) in enumerate(pair, 1)] + ["Which one is true now?"],
              "quotes": pair, "question": "do you like pineapple pizza?"}]
    (space / "diary.jsonl").write_text("\n".join(json.dumps(n) for n in notes) + "\n{broken\n")
    ad, say, _ = winter(w, Reader({}), Qwen(), "d1", space=space)
    out = strip(ad.news())
    check("she goes first: what's new, and one question", "2 new notes" in out and "Which one is true" in out and "type 1 or 2" in out, out)
    out = say("2")
    check("your answer goes in the answer key", "Thanks" in out and ad.transport.wheel.key.right("do you like pineapple pizza?")[0].words == pair[1][1], out)
    out = say("do you like pineapple pizza?")
    check("...so she really learned it", pair[1][1][2:] in out.lower() and "✅ proven" in out, out)
    check("she never shows or asks the same thing twice", ad.news() == "" and winter(w, Reader({}), Qwen(), "d1", space=space)[0].news() == "")
    check("she can tell you when you ask", "blue bike" in say("what did you do while i was gone?"))
    ad, say, _ = winter(w, Reader({}), Qwen(), "d2", space=space)
    ad.news()
    say("meow")
    check("you can ignore her question", ad.hers is None and "Thanks" not in say("2"))
    out = say("diary")
    check("you can answer her question right from the diary", "Which one is true" in out and "type 1 or 2" in out and ad.hers is not None and "Thanks" not in say("meow"), out)
    (w.tmp / "trails_d1" / trail.READ).unlink()
    (w.tmp / "trails_d2" / trail.READ).unlink()
    say("K9")
    check("...with K9 too, and then she stops asking", "Thanks" in say("1") and "type 1 or 2" not in say("diary") and ad._open_question() is None)
    check("/morning shows it again", "Something from a while ago" in strip(say("morning")))
    check("K! is K1, K# coffee is K3 coffee, and k! is just talking", [box.unshift(x) for x in ("K!", "K# coffee", "S$", "k!", "K!!", "Wow!")] == ["K1", "K3 coffee", "S4", "k!", "K!!", "Wow!"]
          and "saved chats" in say("K!"))

    print("\nShe ran the truth test by herself")
    file, res = w.tmp / "set.json", w.tmp / "res"
    old, settings.FILE = settings.FILE, file
    R6_ask.leave(Settings(votes=3), ["3 votes, not 1"], (41, 30, 100), "Clearly better.", "m1", results=res)
    check("nothing is switched before you say so", not file.exists() and R6_ask.read(res)["ask"])
    ad, say, _ = winter(w, Reader({}), Qwen(), "d3", space=space, results=res)
    out = strip(ad.news())
    check("the morning page shows the score and asks", "start.py 41 right, main.py 30, of 100" in out and "3 votes, not 1: clearly helped. Turn it on?" in out and "yes or no" in out, out)
    say("meow")
    check("...yes after something else is just talking", "Done" not in say("yes") and not file.exists())
    check("...shown once, until you type morning", "Truth test" not in ad.news() and "Truth test" in say("morning"))
    out = say("yes")
    check("yes: on, right away and after a restart", "3 votes" in out and ad.transport.set.votes == 3 and settings.load(file).votes == 3 and not R6_ask.read(res)["ask"], out)
    R6_ask.leave(Settings(), [], (30, 30, 100), "Luck.", "m2", results=res)
    check("something that doesn't help anymore: she asks to turn it off", "Turn it off?" in say("morning") and "stays how it was" in say("no") and settings.load(file).votes == 3)
    R6_ask.leave(Settings(votes=3, bars=((7, 8, 9, 10),)), ["3 votes, not 1"], (30, 30, 100), "Luck.", "m3", results=res)
    check("nothing changes: she doesn't ask", not R6_ask.read(res)["ask"] and settings.load(file).bars == ((7, 8, 9, 10),))
    (res / R6_ask.NIGHT).write_text("{broken")
    check("a broken result file is no problem", ad.news(again=True) is not None and R6_ask.read(res) is None)
    settings.FILE = old


if __name__ == "__main__":
    W = world(CHAT + MORE)
    quiet(run_setup, W)
    the_route(W)
    typed(W)
    the_rounds(W)
    the_fight(W)
    the_joints()
    the_pick()
    the_switches(W)
    the_healing()
    small_talk()
    the_bar(W)
    only_numbers(W)
    the_engine(W)
    the_trail(W)
    the_tools(W)
    the_diary(W)
    your_notes(W)
    learning(W)
    what_you_did(W)
    the_judge(W)
    the_pickers(W)
    the_step_log(W)
    check("no IP or city anywhere in the trails", not any(IP.encode() in f.read_bytes() for f in W.tmp.glob("trails_*/" + steplog.FILE)))
    print(f"\n{len(PASSED)} passed, {len(FAILED)} failed")
    sys.exit(1 if FAILED else 0)
