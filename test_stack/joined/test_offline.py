#!/usr/bin/env python
"""Offline tests for the joined Winter. No Ollama, no downloads, no real data.   python test_stack/joined/test_offline.py"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from adapters.conversation_adapter import ConversationAdapter
from core.colors import strip
from retrieval.evidence_search import EvidenceSearch
from test_stack.answer_checker import CheckedTransport
from test_stack.brain.cerebellum import Judgements
from test_stack.joined import chat, test_joined as TJ, who
from test_stack.joined.checks import Result, check as run_checks
from test_stack.joined.compare import BRAIN, NOTHING, WINTER, compare
from test_stack.joined.judge import Judge, your_lines
from test_stack.joined.one_answer import OneAnswer
from test_stack.test_brain_offline import FAILED, PASSED, FakeReranker, brain_for, check, run_setup, world
from tests.test_fixed_tests import quiet
from transport import TransportModel


class Voter:
    """Always picks these numbers."""
    def __init__(self, *pick):
        self.pick, self.calls = list(pick), 0

    def chat_json(self, messages, schema, max_tokens=0, temperature=0):
        self.calls += 1
        if self.pick == [None]:
            raise TimeoutError("down")
        return json.dumps({"pick": self.pick, "style": 1, "direct": True})


class Reads(FakeReranker):
    """A reranker that likes lines with this word."""
    def __init__(self, word, yes=0.9, no=0.1):
        super().__init__()
        self.word, self.y, self.n = word, yes, no

    def scores(self, q, texts):
        return [self.y if self.word in x.split("\n")[0] else self.n for x in texts]


def the_who():
    print("\nA. Maddi or Winter?")
    for q, want in {"do you remember past conversations?": "memory", "can u recall our last chat?": "memory", "do you remember me?": "memory", "do you remember past conversations or what": "memory", "are you a bot or what bro?": "who",
                    "are you an ai?": "who", "who are you?": "who", "what model are you?": "model", "what can you do?": "can"}.items():
        check(f"about Winter: {q}", who.about_winter(q) == want, who.about_winter(q))
    for q in ["do you remember your bike?", "do you like coffee?", "what do you do at work?", "are you scared of ai?", "do you remember twitch chats?",
              "what did you eat?", "can you do a backflip?", "do you still play video games?", "who are you watching?", "do you save money?", "meow"]:
        check(f"about Maddi: {q}", who.about_winter(q) is None, who.about_winter(q))
    said = who.reply("memory", "Maddi", "m", 7850, 14)
    check("she gives the real numbers", "7,850" in said and "14 past chats" in said, said)
    check("no made-up number if she can't count", "None" not in who.reply("memory", "Maddi", "m", 5, None))


def the_checks(w):
    print("\nB. The same checks on every result")
    b = brain_for(w)
    rows = b.h.store.rows
    at = lambda text: next(i for i, x in enumerate(b.h.items) if text in x["text"])
    res = lambda text, match=0.9: Result(at(text), b.h.items[at(text)]["text"], b.h.items[at(text)]["addr"], [], match)
    r = run_checks(res("fell off"), "what happened with the bike?", rows, b.book)
    check("a good one passes everything", r.ok and r.checks["real words"], r.checks)
    r = res("fell off")
    r.text = "i fell off the red bike"
    check("changed words are caught", "real words" in run_checks(r, "what happened with the bike?", rows, b.book).failed)
    check("something else is caught", "about it" in run_checks(res("zebras", 0.01), "what happened with the bike?", rows, b.book).failed)
    check("the reranker can vouch for a line without the word", run_checks(res("play valorant every"), "what games do you play?", rows, b.book).ok)
    check("...but not for yes / no: 'yeah same' can't prove anything", "about it" in run_checks(res("yeah same"), "do you remember old conversations?", rows, b.book).failed)
    check("private is caught", "not private" in run_checks(res("fell off"), "what happened?", rows, b.book, ["knee"]).failed)
    r = run_checks(res("i love pineapple"), "do you like pineapple pizza?", rows, b.book, newer=[(at("i hate pineapple"), -1)])
    check("an old yes with a newer no is caught", "still true" in r.failed, r.checks)
    r = run_checks(res("i hate pineapple"), "do you like pineapple pizza?", rows, b.book, newer=[(at("i love pineapple"), 1)])
    check("the newest one passes", r.ok, r.checks)


def the_compare():
    print("\nC. Compare")
    R = lambda row, match, ok=True: Result(row, "x", match=match, checks={"about it": ok})
    check("they agree -> Winter", compare([R(1, .8)], [R(1, .8)]) == (WINTER, "they agree"))
    check("a little better isn't enough", compare([R(1, .8)], [R(2, .9)])[0] == WINTER)
    check("clearly better -> the brain", compare([R(1, .2)], [R(2, .9)])[0] == BRAIN)
    check("yes / no stays with Winter's rules", compare([R(1, .2)], [R(2, .9)], yes_no=True)[0] == WINTER)
    check("Winter's failed the checks -> the brain, and it says why", compare([R(1, .9, False)], [R(2, .6)]) == (BRAIN, "Winter's didn't pass: about it"))
    check("Winter said idk -> the brain", compare([], [R(2, .6)], winter_said=False) == (BRAIN, "Winter didn't know"))
    check("a weak find isn't used", compare([], [R(2, .1)], winter_said=False)[0] == NOTHING)
    check("open question, nobody has better -> Winter's pick stays", compare([R(1, .9, False)], [R(2, .9, False)])[0] == WINTER)
    check("yes / no with nothing proven -> nothing", compare([R(1, .9, False)], [R(2, .9, False)], yes_no=True)[0] == NOTHING)
    fake = Result(1, "x", match=.9, checks={"real words": False, "about it": True})
    check("a wrong quote never stays", compare([fake], [])[0] == NOTHING)
    check("no reranker -> Winter", compare([R(1, None)], [R(2, None)])[0] == WINTER)


def joined_for(w, llm, reranker, keep=("3 votes",)):
    b = brain_for(w, llm, reranker)
    b.keep = set(keep)
    real = TransportModel(w.config, EvidenceSearch(b.h.store, w.emb, w.config.evidence_k), llm=llm)
    return OneAnswer(CheckedTransport(real), b), b


def the_flow(w):
    print("\nD. One answer")
    text = lambda j, res: [j.brain.h.store.rows[i]["text"] for i in res.used_ids]
    j, b = joined_for(w, Voter(1), Reads("fell off", yes=0.8, no=0.6))
    res = j.answer("what happened with the bike?")
    check("the answer has the best line", "fell off" in text(j, res)[0] and "fell off" in res.text, (text(j, res), j.last))
    out = strip(j.block())
    check("it shows whose answer, the address, the file and the checks",
          "used:" in out and "0x0" in out and "chat_messages.csv line" in out and "✓ real words" in out and "3 votes" in out, out)

    j, b = joined_for(w, Voter(1), Reads("valorant every"))
    res = j.answer("what games do you play?")
    check("the brain's find reaches the real answer", j.last.who == BRAIN and res.route == "brain" and "valorant" in res.text, (res.text, j.last))

    j, b = joined_for(w, Voter(1), Reads("nothing at all", no=0.01))
    res = j.answer("what happened with the bike?")
    check("open question: her voted pick stays if nobody has better", res.used_ids and j.last.who == WINTER and "nobody found better" in j.last.why, j.last)

    j, b = joined_for(w, Voter(1), Reads("coffee"))
    plain = j.inner.answer("do you drink coffee?")
    res = j.answer("do you drink coffee?")
    check("yes / no answers stay Winter's", res.used_ids == plain.used_ids and j.last.who == WINTER, (res.text, j.last))
    real, b.think = b.think, lambda *a, **k: 1 / 0
    j.answer("do you drink coffee?")
    check("a good yes / no doesn't wake the brain", not j.last.problem and j.last.used, j.last)
    b.think = real
    check("follow-ups stay Winter's", j.answer("do you drink coffee?", {res.used_ids[0]}) is not None and j.last is None)

    b.think = lambda *a, **k: 1 / 0
    plain = j.inner.answer("what coffee do you drink?")
    res = j.answer("what coffee do you drink?")
    check("the brain breaks -> Winter's own answer", res.used_ids == plain.used_ids and "division" in j.last.problem and "error" in strip(j.block()))
    j, b = joined_for(w, Voter(1), Reads("fell off"))
    j.answer("what happened with the bike?")
    check("one clear winner: it doesn't claim a vote", not j.last.voted and "no vote" in strip(j.block()))
    j, b = joined_for(w, Voter(None), Reads("fell off", yes=0.8, no=0.6))
    res = j.answer("what happened with the bike?")
    check("the chat model is down -> still an answer", res.text and not j.last.problem and not j.last.voted, j.last)
    j, b = joined_for(w, Voter(1), Reads("fell off"), keep=())
    j.answer("what happened with the bike?")
    check("votes only run if they won the test", not j.last.voted)


def the_chat(w):
    print("\nE. In the chat")
    class Store:
        saved = []
        def save_turn(self, u, a, m): self.saved.append((u, a))
        def get_recent(self, *a): return []
        def list_all_conversations(self): return [1, 2, 3]

    class AI:
        def generate(self, *a): yield "chatting"
    rag = type("R", (), {"retrieve": lambda s, *a, **k: []})()
    j, b = joined_for(w, Voter(1), Reads("fell off"))
    make = lambda brain: quiet(chat.join(ConversationAdapter, lambda *a: brain), Store(), rag, AI(), transport=j.inner, config=w.config)[0]
    ad = make(b)
    say = lambda x: strip("".join(ad.chat(x)))
    out = say("do you remember past conversations?")
    check("a question about her gets her own answer", "I'm Winter" in out and "3 past chats" in out and "🧠" not in out, out)
    check("...and it's saved like any other", Store.saved[-1][0] == "do you remember past conversations?")
    out = say("what happened with the bike?")
    check("one answer, with one brain line under it", "fell off" in out and out.count("🧠") == 1 and "used:" in out, out)
    out = say("do you drink coffee?")
    check("questions with 'you' go through Winter's normal way", "coffee" in out and out.count("used:") == 1, out)
    out = say("meow")
    check("small talk is still small talk", "chatting" in out and "🧠" not in out, out)
    check("read still opens an address", "📍" in say(f"read {b.h.items[0]['addr']}"))
    ad = make(None)
    out = say("do you drink coffee?")
    check("no brain set up -> v2's Winter", "coffee" in out and "used:" not in out, out)


def the_test(w):
    print("\nF. The test")
    import http.server
    import threading
    from test_stack.dory import server
    check("Dory isn't running -> Winter can start", not chat.dory_is_running())
    fake = http.server.HTTPServer(("127.0.0.1", 0), http.server.BaseHTTPRequestHandler)      # answers every GET with an error page
    fake.RequestHandlerClass.log_message = lambda *a: None
    threading.Thread(target=fake.serve_forever, daemon=True).start()
    real_port, server.PORT = server.PORT, fake.server_port
    check("Dory is running -> it says so", chat.dory_is_running())
    server.PORT = real_port
    fake.shutdown()
    class Judging:
        def __init__(self): self.calls = 0
        def chat_json(self, messages, schema, max_tokens=0, temperature=0):
            self.calls += 1
            ask = messages[-1]["content"]
            if "same_thing" in schema["properties"]:
                return json.dumps({"about": "unknown" if "looks great" in ask else "a bike", "same_thing": "yes"})
            return json.dumps({"answer": "fell off" if "fell" in ask else "none", "verdict": "yes"})
    path = w.data / "strict.json"
    path.unlink(missing_ok=True)
    llm, mine = Judging(), Judgements(w.data / "mine_test.json")
    judge = Judge(path, llm, "Maddi", mine)
    q = "what happened with the bike?"
    check("the judge needs the same thing AND an answer", judge.right(q, "i fell off it") and not judge.right(q, "i have a bike"))
    check("'it looks great' about nothing is a no", not judge.right(q, "i think it looks great, i fell"))
    n = llm.calls
    check("nothing is judged twice", Judge(path, llm, "Maddi").right(q, "i fell off it") and llm.calls == n)
    mine.put_one(q, "i fell off it", False)
    check("your pick beats the judge", not judge.right(q, "i fell off it") and judge.alone(q, "i fell off it"))
    check("your lines are found again", your_lines([{"text": "a"}, {"text": "i fell off it"}], [q], mine) == [(q, 1, False)])

    qs = [q, "what games do you play?"]
    b = brain_for(w, Voter(1), Reads("valorant every"))
    b.keep = {"3 votes"}
    real = TransportModel(w.config, EvidenceSearch(b.h.store, w.emb, w.config.evidence_k), llm=Voter(1))
    ready = TJ.Ready(CheckedTransport(real), b, {x: b.think(x, speak=False) for x in qs})
    shown, used, skipped = TJ.run(ready, qs, live=False, wait=0)
    check("all three are compared on every question", all(set(s) == set(qs) for s in shown.values()) and not skipped, (shown, skipped))
    check("joined can use the brain's find", shown[TJ.BOTH][qs[1]] and used[qs[1]][0] == BRAIN, used)
    _, _, skipped = TJ.run(ready, ["tell me a joke"], live=False, wait=0)
    check("a question it can't use is left out, not scored", len(skipped) == 1)
    s = TJ.score({TJ.ALONE: {"a": [1], "b": []}, TJ.BOTH: {"a": [2, 1], "b": [2]}}, ["a", "b"], lambda q, i: i == 2)
    check("scores: first right, any right, wrong, idk, lines", s[TJ.ALONE] == (0, 0, 1, 1, 0, 1) and s[TJ.BOTH] == (2, 2, 0, 0, 2, 3), s)
    v = lambda a, both: TJ.verdict({TJ.ALONE: a, TJ.BOTH: both}, 30)
    check("a clear win", "HELPS" in v((15, 0, 5), (20, 0, 4)))
    check("more right but more wrong isn't called a win", "Mixed" in v((15, 0, 5), (20, 0, 8)))
    check("a small lead isn't called a win", "Can't tell" in v((15, 0, 5), (17, 0, 5)))
    check("a loss is called a loss", "HURTS" in v((15, 0, 5), (10, 0, 5)))
    TJ.save(b, qs, shown, used, w.data)
    sheet = (w.data / "blind_sheet.txt").read_text()
    key = json.loads((w.data / "joined_run.json").read_text())["key"]
    check("the sheet is blind, and has every line once", "1a" in sheet and not any(x in sheet for x in ("Winter", "brain", "0x0", "203.0.113")), sheet)
    good = [t for t, (x, i) in key.items() if "valorant every" in b.h.items[i]["text"]]
    s, out = quiet(TJ.marked, " ".join(good), w.data)
    check("the marks give the score", s[TJ.BOTH][0] == 1 and "FIRST ONE RIGHT" in out, (s, out))
    try:
        TJ.marked("99z", w.data)
        check("a mark that isn't on the sheet is refused", False)
    except SystemExit as e:
        check("a mark that isn't on the sheet is refused", "99z" in str(e))
    old, new = (set(TJ.questions(ROOT / "test_stack" / p)) for p in ("brain_questions.txt", "joined/new_questions.txt"))
    check("no question is reused from the old test", len(new) == 30 and not old & new, old & new)


if __name__ == "__main__":
    the_who()
    the_compare()
    w = world()
    quiet(run_setup, w)
    the_checks(w)
    the_flow(w)
    the_chat(w)
    the_test(w)
    print(f"\n{len(PASSED)} passed, {len(FAILED)} failed")
    sys.exit(1 if FAILED else 0)
