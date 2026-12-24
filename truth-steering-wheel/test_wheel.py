#!/usr/bin/env python
"""Checks the wheel itself. No AI, no downloads, only made-up messages.   python truth-steering-wheel/test_wheel.py"""
import hashlib
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for p in (HERE, ROOT):
    sys.path.insert(0, str(p))

import chat
import T0_wheel
import T1_quote
import T2_date
import T5_answer_key as T5
import T6_private
from adapters.conversation_adapter import ConversationAdapter
from core.colors import strip
from marks import CANT, MATCH, NO_MATCH, Claim, Mark, Pick, Verdict
from retrieval.evidence_search import EvidenceSearch
from sources import Sources
from test_stack.answer_checker import CheckedTransport
from test_stack.joined.chat import join
from test_stack.joined.one_answer import OneAnswer
from test_stack.joined.test_offline import Reads, Voter
from test_stack.test_brain_offline import FAILED, IP, NOW, PASSED, brain_for, check, run_setup, world
from tests.test_fixed_tests import quiet
from transport import TransportModel

EXTRA = [
    ("i ate a huge burrito with my cousin", "2025-07-15 18:00:00"),
    ("back in july i ate sushi almost every day", "2025-08-20 18:00:00"),
    ("i ate cereal for dinner lol", "2025-09-25 21:00:00"),
    ("@viewer1 i like the red kayak", "2025-08-05 10:00:00"),
    ("I went to the beach with everyone and we stayed until it was dark and cold and nobody wanted to leave. "
     "I dont like the green kayak at all. Then we drove home really slowly because the fog was so thick that night.", "2025-08-06 10:00:00"),
]


def the_world():
    from test_stack.test_brain_offline import CHAT
    w = world(CHAT + EXTRA)
    quiet(run_setup, w)
    (w.tmp / "memory").mkdir()
    (w.tmp / "memory" / "memory.txt").write_text("vessel 1: GPU = RTX 3050\nvessel 2: LOCATION = Springfield\n")
    (w.tmp / "memory" / "system.txt").write_text("system 1: AI_NAME = agentWinter\nsystem 2: AI_MODEL = qwen3.5:4b through Ollama\n")
    w.brain = brain_for(w)
    w.src = Sources(w.brain.book, w.tmp / "memory")
    return w


def at(w, words):
    x = next(x for x in w.brain.h.items if words in x["text"])
    return Pick(x["addr"], x["text"])


def quotes(w):
    print("\nT1. Real words")
    real, c = at(w, "fell off the blue bike"), T1_quote.check
    line = w.src.line(real.addr)
    check("opens the real line: words, time, file", "fell off" in line.words and line.when == "2025-11-21 10:00:00" and line.file == "chat_messages.csv", line)
    check("the real words match", c(real, w.src).result == MATCH)
    bad = c(Pick(real.addr, "i fell off the red bike and hurt my knee"), w.src)
    check("one changed word is caught, and it knows the real words", bad.result == NO_MATCH and "blue" in bad.fix and "line" in bad.why, bad)
    check("the right words at the wrong address are caught", c(Pick(at(w, "zebras").addr, real.words), w.src).result == NO_MATCH)
    check("an address that doesn't exist can't be a match", c(Pick("0x01:FFFF", "x"), w.src).result == CANT and c(Pick("", "x"), w.src).result == CANT)
    check("tidied on screen (capital, dot) still matches", c(real, w.src, "So, I fell off the blue bike and hurt my knee. [1]").result == MATCH)
    check("other words on screen are caught", c(real, w.src, "I fell off the blue bike and hurt my elbow. [1]").result == NO_MATCH)
    kayak = at(w, "red kayak")
    check("the @name in front doesn't count", c(kayak, w.src, "I like the red kayak. [1]").result == MATCH)
    long = at(w, "green kayak")
    part = c(long, w.src, "I dont like the green kayak at all. [1]")
    check("one whole sentence of a long message is fine, and it says so", part.result == MATCH and "one sentence" in part.why, part)
    check("half a sentence isn't: it can flip the meaning", c(long, w.src, "Like the green kayak. [1]").result == NO_MATCH)
    check("a message with only emojis works", T1_quote.on_screen("😂😂", "😂😂 [1]") == "all")
    check("a message over 2 lines works", c(at(w, "zebras"), w.src).result == MATCH)
    kept = json.dumps([v for _, v in w.src._files.values()], ensure_ascii=False)
    check("IPs and cities are never kept", IP not in kept and "Springfield" not in kept)


def around(w):
    print("\nWhat was typed around a line")
    import csv
    from test_stack.brain.callosum import fingerprint
    start, addr = "the best snack is", "0x09:0001"
    rows = [(start, "2025-10-01 10:00:00", "a"), ("someone else talking", "2025-10-01 10:00:05", "b"), ("popcorn", "2025-10-01 10:00:10", "a"),
            ("with salt", "2025-10-01 10:00:20", "a"), ("and butter on top", "2025-10-01 10:00:30", "a"), ("way later", "2025-10-01 12:00:00", "a"),
            ("no time here", "", "a")][::-1]                 # newest first, like an export can be
    path, line = w.tmp / "around.csv", {words: n for n, (words, *_) in enumerate(rows, 2)}
    with open(path, "w", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows([("time", "city", "ip", "body_full", "channel")] + [(when, "Springfield", IP, words, chat) for words, when, chat in rows])

    class Book:                                              # only the first line is known, the others are just in the file
        columns = staticmethod(w.src.book.columns)
        def look_up(self, a): return {"file": str(path), "kind": "messages", "first": line[start], "print": fingerprint("a", "2025-10-01 10:00:00", start)} if a == addr else None
        def at(self, p, n): return addr if n == line[start] else ""
    src = Sources(Book(), w.tmp / "memory")
    got = src.beside(addr, 1, 90)
    check("the next lines, in the order you typed them, from the same chat only", [g[0] for g in got] == ["popcorn", "with salt", "and butter on top"], got)
    check("...with the seconds between, the file and the line, also if Winter doesn't keep that message", got[0][1:] == (10, "around.csv", line["popcorn"], ""), got[0])
    check("never further than the time or the number of lines asked for", [g[0] for g in src.beside(addr, 1, 15)] == ["popcorn"] and len(src.beside(addr, 1, 90, most=2)) == 2)
    check("nothing before the first line, and nothing at an unknown address", src.beside(addr, -1, 90) == [] and src.beside("0x01:FFFF", 1, 90) == [])
    kept = json.dumps([v for _, v in src._files.values()])
    check("no IP or city is kept", IP not in kept and "Springfield" not in kept)
    zebras = at(w, "zebras").addr
    e, find = w.src.book.look_up(zebras), w.src.book.at
    check("a file and a line lead back to the address", find(e["file"], e["first"]) == zebras and find(e["file"], 99999) == "" and find("nope.csv", 2) == "")


def dates(w):
    print("\nT2. The right time")
    c = lambda q, words: T2_date.check(q, at(w, words), w.src, NOW)
    check("no time in the question: this check stays out of it", c("what games do you play?", "valorant every") is None)
    check("july 2025, line from july 2025", c("what did you eat in july 2025?", "huge burrito").result == MATCH)
    no = c("what did you eat in july 2025?", "cereal")
    check("july 2025, line from september", no.result == NO_MATCH and "2025-09-25" in no.why and "july 2025" in no.why, no)
    check("written in august, but it talks about july: can't tell", c("what did you eat in july 2025?", "sushi").result == CANT)
    check("'lately' has no exact start: can't tell", c("what did you eat lately?", "cereal").result == CANT)
    check("'today' does", c("what did you eat today?", "cereal").result == NO_MATCH)
    check("'last month' is november 2025's... of this year, not last year", c("what did you do last month?", "fell off").result == NO_MATCH)
    check("'in july' without a year: any july is right, september isn't", c("what did you eat in july?", "huge burrito").result == MATCH and c("what did you eat in july?", "cereal").result == NO_MATCH)
    check("'i may go' isn't about the month may", not T2_date.talks_about("i may go", "in may 2025"))


def facts(w):
    print("\nT3. Saved facts")
    wheel = T0_wheel.Wheel(w.src, T5.AnswerKey(w.tmp / "k0.json"), w.config)
    w.config.model_name = "qwen3.5:9b"
    c = lambda *f: wheel.check(Claim("q", fact=f, screen="I'm in it."))
    check("the same as the file: proven", c("memory.txt", "LOCATION", "Springfield").proven)
    v = c("memory.txt", "LOCATION", "Paris")
    check("not the same: caught, with the real one", v.result == NO_MATCH and v.marks[0].fix == "Springfield", v)
    v = c("system.txt", "AI_MODEL", "qwen3.5:4b through Ollama")
    check("system.txt is out of date: what really runs wins", v.result == NO_MATCH and v.marks[0].fix.startswith("qwen3.5:9b"), v)
    check("a fact that isn't saved can't be proven", c("memory.txt", "PET", "dog").result == CANT)


def corrections(w):
    print("\nT5. Your corrections")
    path = w.tmp / "key" / "answers.json"
    key, a, b = T5.AnswerKey(path), at(w, "valorant every"), at(w, "stopped playing")
    q = "What games do you play?"
    c = lambda pick, k=key: T5.check(q, pick, k).result
    check("nothing saved: can't check", c(a) == CANT)
    key.mark(q, [b], right=False)
    check("a line you called wrong", c(b) == NO_MATCH and c(a) == CANT)
    key.mark(q, [a], right=True)
    check("the line you called right", c(a) == MATCH and c(b) == NO_MATCH)
    check("any other line isn't the one you picked", c(at(w, "zebras")) == NO_MATCH)
    check("still there after a restart", c(a, T5.AnswerKey(path)) == MATCH and len(T5.AnswerKey(path)) == 1)
    check("the same words at another address count", c(Pick("0x01:0999", a.words)) == MATCH)
    same = T5.same_question
    check("the same question, typed differently", len({same(x) for x in (q, "yo what games do u play??", "what games do you play lol", "WHAT GAMES DO YOU PLAY")}) == 1)
    check("a different question stays different", len({same(x) for x in (q, "what games did you play?", "what games do you hate?", "do you play games?")}) == 4)
    key.mark(q, [a], right=False)
    check("you can change your mind: the newest one wins", c(a) == NO_MATCH and not key.right(q))
    check("undo takes back the last one", key.undo() and c(a) == MATCH and T5.AnswerKey(path).right(q))
    key.undo(), key.undo()
    check("undo all the way, then there's nothing left to undo", len(key) == 0 and not key.undo())
    path.write_text("{broken")
    try:
        T5.AnswerKey(path)
        check("a broken file is never overwritten", False)
    except SystemExit as e:
        check("a broken file is never overwritten", path.read_text() == "{broken" and "didn't change" in str(e))


def the_wheel(w):
    print("\nT0. The wheel")
    key = T5.AnswerKey(w.tmp / "k1.json")
    wheel = T0_wheel.Wheel(w.src, key, w.config, NOW)
    a, q = at(w, "valorant every"), "what games do you play?"
    ask = lambda *picks, q=q, screen="": wheel.check(Claim(q, picks, screen))
    check("real words alone are never 'proven'", ask(a).result == CANT and not ask(a).proven)
    key.mark(q, [a], right=True)
    check("real words + your correction = proven", ask(a).proven, ask(a))
    check("your correction with words that aren't real is not", not ask(Pick("0x01:FFFF", a.words)).proven)
    check("one bad line of two = NO MATCH, and it knows which", (lambda v: v.result == NO_MATCH and v.passed(0) and not v.passed(1))(ask(a, at(w, "zebras"))))
    sept, q2 = at(w, "cereal"), "what did you eat in july 2025?"
    check("a wrong date is caught", ask(sept, q=q2).result == NO_MATCH)
    key.mark(q2, [sept], right=True)
    check("...but you know better than a date", ask(sept, q=q2).proven)
    check("an empty claim is never proven", wheel.check(Claim("q")).result == CANT and wheel.check(Claim("q", screen="hi")).result == CANT)
    check("code isn't checked yet, and it says so", wheel.check(Claim("q", code="x=1", screen="x")).result == CANT)
    secret = Pick(a.addr, a.words)
    w.config.private_topics.append("valorant")
    wheel2 = T0_wheel.Wheel(w.src, key, w.config, NOW)
    v = wheel2.check(Claim(q, (secret,)))
    check("private beats everything, even your correction", v.result == NO_MATCH and "valorant" not in " ".join(v.why()), v.why())
    w.config.private_topics.remove("valorant")
    check("passwords and card numbers are private too", all(T6_private.check(x, []).result == NO_MATCH for x in ("my password is hunter2", "4111 1111 1111 1111")))
    real, T0_wheel.T1_quote.check = T0_wheel.T1_quote.check, lambda *x: 1 / 0
    v = ask(a)
    T0_wheel.T1_quote.check = real
    check("a check that breaks is never a match", v.result == CANT and "broke" in v.picks[0][0].why, v)

    bad, good = Claim(q, (at(w, "zebras"),)), Claim(q, (a,))
    told = []
    d = T0_wheel.steer(wheel, lambda v: told.append(v) or (bad if v is None else good))
    check("steering: NO MATCH -> a second try, told why", d.claim == good and len(d.thrown) == 1 and told[1].why(), d)
    n = []
    d = T0_wheel.steer(wheel, lambda v: n.append(1) or Claim(q, (at(w, ["zebras", "pineapple", "coffee"][len(n) - 1]),)))
    check("two tries, then not sure", d.claim is None and len(n) == 2, (d, n))
    n = []
    d = T0_wheel.steer(wheel, lambda v: n.append(1) or bad)
    check("the same answer again isn't a new try", d.claim is None and len(d.thrown) == 1)
    d = T0_wheel.steer(wheel, lambda v: n.append(1) or good)
    check("a good first answer isn't tried again", d.claim == good and not d.thrown)


def tools(w):
    print("\nT7. Straight from the tool")
    wheel = T0_wheel.Wheel(w.src, T5.AnswerKey(w.tmp / "k7t.json"), w.config, NOW)
    q, lines, real = "how many times did i say coffee?", ("coffee: 2 messages", "First: 2025-06-01"), at(w, "black coffee")
    ask = lambda about="coffee", lines=lines, screen="\n".join(lines), picks=(): wheel.check(Claim(q, picks, screen, tool=("K3", about, lines)))
    check("what the tool said, word for word: proven", ask().proven, ask())
    check("one number different on screen: caught", ask(screen="coffee: 3 messages\nFirst: 2025-06-01").result == NO_MATCH)
    check("a line missing on screen: caught", ask(screen="coffee: 2 messages").result == NO_MATCH)
    check("asked about a word you never said: caught", ask(about="valorant").result == NO_MATCH)
    check("a tool that gave nothing back: caught", ask(lines=()).result == NO_MATCH)
    check("its quotes have to be real too", ask(screen="\n".join((*lines, real.words)), picks=(real,)).proven
          and not ask(screen="\n".join((*lines, "i love tea")), picks=(Pick(real.addr, "i love tea"),)).proven)


class Store:
    def __init__(self): self.saved = []
    def save_turn(self, u, a, m): self.saved.append((u, a))
    def get_recent(self, *a): return []
    def list_all_conversations(self): return [1, 2, 3]


class AI:
    def generate(self, *a): yield "chatting"


def winter(w, reranker, voter=None, key="k2.json", brain=True):
    """The real chat, with stand-in models."""
    b = brain_for(w, voter or Voter(1), reranker)
    b.keep = {"3 votes"}
    real = CheckedTransport(TransportModel(w.config, EvidenceSearch(b.h.store, w.emb, w.config.evidence_k), llm=voter or Voter(1)))
    store, rag = Store(), type("R", (), {"retrieve": lambda s, *a, **k: []})()
    Winter = chat.wheel_on(join(ConversationAdapter, lambda *a: b if brain else None), w.tmp / key)
    ad = quiet(Winter, store, rag, AI(), transport=real, config=w.config)[0]
    if ad.on:
        ad.transport.make_bar = None
        ad.transport.wheel.sources.memory = w.tmp / "memory"
        ad.transport.wheel.now = NOW
    return ad, (lambda x: strip("".join(ad.chat(x)))), store


def the_chat(w):
    print("\nThe chat")
    q = "what games do you play?"
    ad, say, store = winter(w, Reads("valorant every"))
    out = say(q)
    check("a normal answer: best pick, not proven", "valorant every night" in out and "best pick, not proven" in out and "T1 real words ✓" in out, out)
    check("...with the address, file, line and date", "0x01:" in out and "chat_messages.csv line" in out and "2025-08-15" in out, out)
    n = len(store.saved)
    out = say("that's wrong")
    check("that's wrong: she stops using it and offers other lines", "won't use that line" in out and "[1]" in out and "valorant every" not in out, out)
    options = [ad.transport.brain.h.store.rows[r]["text"] for r in ad.pending["rows"]]
    check("6 lines at most, none twice", 0 < len(options) <= 6 and len(set(options)) == len(options), options)
    pick = options[0]
    out = say("1")
    check("picking a number saves it", "Saved" in out and ad.pending is None, out)
    check("corrections aren't saved as chat", len(store.saved) == n)
    out = say("yo what games do u play??")
    check("next time she answers with your line, and it's proven", pick.lower()[:12] in out.lower() and "✅ proven" in out and "T5 your correction ✓" in out, out)
    check("...even without a question mark, or with 'yo' in front", all("✅ proven" in say(x) for x in ("what games do you play", "yo what games do u play lol")))
    ad2, say2, _ = winter(w, Reads("valorant every"))
    check("she still knows after a restart", "✅ proven" in say2(q))
    say("undo")
    out = say(q)
    check("undo: your pick is gone, the wrong line stays wrong", "✅ proven" not in out and "valorant every night" not in out.split("🔍")[0].lower(), out)

    ad, say, store = winter(w, Reads("fell off"), key="k3.json")
    q = "what happened with the bike?"
    first = say(q)
    say("that's right")
    check("that's right: saved, and proven next time", "✅ proven" in say(q), first)
    say("that's wrong")
    out = say("none")
    check("none: she remembers that too", "none of those" in out and len(ad.transport.wheel.key.wrong(q)) > 1, out)
    out = say(q)
    check("nothing left: not sure, instead of a wrong line", "not sure" in out or "used: nothing" in out or "chatting" in out, out)
    say(q)
    say("that's wrong")
    zebra = at(w, "zebras").addr
    out = say(zebra.lower())
    check("you can type an address she didn't offer", "Saved" in out and "zebras" in say(q), out)
    say(q), say("that's wrong")
    check("an address that isn't there is refused", "can't find" in say("0x01:FFFF"))
    check("a number that isn't on the list is refused", "Pick a number" in say("77") or "no list" in say("77"))
    out = say("meow")
    check("typing something else just moves on", "chatting" in out and ad.pending is None, out)
    check("small talk: 'that's wrong' is just talking", "chatting" in say("that's wrong"))
    say(q)
    check("'wrong 9' when there's no [9]", "no [9]" in say("wrong 9"))
    say("undo")
    check("undo keeps going back one step at a time", "took back" in say("undo"))

    print("\nSteering in the chat")
    ad, say, _ = winter(w, Reads("huge burrito"), key="k4.json")
    out = say("what did you eat in july 2025?")
    check("the right month gets through", "huge burrito" in out and "T2 right time ✓" in out, out)
    out = say("what did you eat today?")
    check("nothing from today: not sure, never an old line", "steering wheel" not in out or "not sure" in out or "2026-12-2" in out, out)
    ad, say, _ = winter(w, Reads("huge burrito"), key="k4.json")
    out = say("what did you say about pineapple pizza today?")
    check("said it, but not today: she never claims she 'never said' it", "not from the time you asked" in out and "never" not in out.split("🔍")[0], out)
    ad, say, _ = winter(w, Reads("i ate cereal", yes=0.9, no=0.5), key="k5.json")
    t = ad.transport
    t.brain.think = (lambda real: lambda q, *a, **k: real(q, {"time search"} | set(a[0] if a else ()), **k))(t.brain.think)
    t.inner.inner.searcher.search = (lambda real: lambda q, *a, **k: [x for x in real(q, *a, **k) if "cereal" in x["text"]] or real(q, *a, **k))(t.inner.inner.searcher.search)
    out = say("what did you eat in july 2025?")
    check("a line from september is steered away from, and it says why", "steered away" in out and "2025-09-25" in out and "cereal" not in out.split("🧭")[0].split("🔍")[0], out)

    print("\nWhen things break")
    ad, say, _ = winter(w, Reads("coffee"), key="k6.json")
    ad.transport.wheel.check = lambda *a: 1 / 0
    out = say("do you drink coffee?")
    check("the wheel breaks: she still answers, but never says proven", "coffee" in out.lower() and "proven:" not in out and "couldn't check" in out, out)
    ad, say, _ = winter(w, Reads("coffee"), key="k6.json")
    out = say("do you drink coffee?")
    check("yes / no answers stay the same", "coffee" in out.lower() and "steering wheel" in out, out)
    out = say("that's wrong")
    check("...and can be corrected too", "won't use" in out, out)
    ad, say, _ = winter(w, Reads("coffee"), key="k7.json", brain=False)
    check("no brain set up: the normal Winter", not ad.on and "coffee" in say("do you drink coffee?").lower())
    w.path.rename(w.path.with_suffix(".gone"))
    ad, say, _ = winter(w, Reads("valorant every"), key="k8.json")
    out = say("what games do you play?")
    check("the chat file is gone: it says it can't check", "isn't there anymore" in out and "best pick" in out, out)
    w.path.with_suffix(".gone").rename(w.path)

    print("\nSaved facts in the chat")
    from core.integrations.memory_injector import Router
    ad, say, store = winter(w, Reads("coffee"), key="k9.json")
    ad.router.vessels = {"LOCATION": {"value": "Springfield", "number": "2", "type": "vessel"}}
    ad.router.system_facts = {"AI_MODEL": {"value": "qwen3.5:4b through Ollama", "number": "2", "type": "system"}}
    out = say("where do you live?")
    check("a saved fact is proven", "Springfield" in out and "✅ proven" in out, out)
    out = say("what model are you?")
    check("an old fact is steered to what really runs", "running qwen3.5:9b" in out and "4b" not in out.split("🧭")[0] and "system.txt" in out, out)
    check("...and that's what gets saved", "9b" in store.saved[-1][1] and "4b" not in store.saved[-1][1])
    (w.tmp / "memory" / "memory.txt").write_text("vessel 2: LOCATION = Shelbyville\n")
    out = say("where do you live?")
    check("you edit memory.txt while she runs: she uses the new one", "I'm in Shelbyville" in out, out)


def the_words():
    print("\nWhat counts as a correction")
    yes = ["that's wrong", "thats wrong", "nah that's wrong", "wrong", "wrong 2", "no thats not right", "that’s wrong lol", "2 is wrong", "that's not it"]
    no = ["what's wrong with you?", "you were wrong about that", "wrong turn", "something is wrong", "is that wrong?", "wrong 2 pick up"]
    low = lambda x: T5.same_question(x)
    check("these are", all(chat.WRONG.match(low(x)) for x in yes), [x for x in yes if not chat.WRONG.match(low(x))])
    check("these aren't", not any(chat.WRONG.match(low(x)) for x in no), [x for x in no if chat.WRONG.match(low(x))])
    check("that's right / correct / 2 is right", all(chat.RIGHT.match(low(x)) for x in ("that's right", "yep thats correct", "correct", "right 2", "2 is right")))
    check("a plain 'right' or 'alright' isn't", not any(chat.RIGHT.match(low(x)) for x in ("right", "alright", "right on", "turn right")))


def only_reads(w, before):
    print("\nIt only reads")
    check("your messages, addresses and facts are the same as before", sums(w) == before, "a source changed")
    code = "".join((HERE / f).read_text() for f in ("sources.py", "T0_wheel.py", "T1_quote.py", "T2_date.py", "T3_fact.py", "T6_private.py", "T7_tool.py", "marks.py"))
    check("no check can write a file or call an AI", not any(x in code for x in ("write_text", "write_bytes", '"w"', "os.", "unlink", "chat_json", "ollama.", "INSERT", "UPDATE", "DELETE")))
    r = subprocess.run([sys.executable, str(HERE / "T5_answer_key.py")], capture_output=True, text=True, cwd=w.tmp)
    check("listing your corrections works from any folder", r.returncode == 0 and r.stdout.strip(), r)


def sums(w):
    files = [w.path, w.data / "addresses.db", *sorted((w.tmp / "storage").rglob("*.lance")), *sorted((w.tmp / "graph").rglob("*"))]
    return {str(f): hashlib.md5(f.read_bytes()).hexdigest() for f in files if f.is_file()}


if __name__ == "__main__":
    W = the_world()
    start = sums(W)
    quotes(W)
    around(W)
    dates(W)
    facts(W)
    corrections(W)
    the_wheel(W)
    the_words()
    tools(W)
    the_chat(W)
    only_reads(W, start)
    print(f"\n{len(PASSED)} passed, {len(FAILED)} failed")
    sys.exit(1 if FAILED else 0)
