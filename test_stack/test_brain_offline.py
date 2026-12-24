#!/usr/bin/env python
"""Offline tests for the brain. No Ollama, no downloads, no real data.   python test_stack/test_brain_offline.py"""
import csv
import json
import os
import sys
import tempfile
from argparse import Namespace
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import lancedb
import numpy as np

from core.colors import strip
from core.config import Config
from graph_memory.graph_block import GraphMemory
from graph_memory.graph_links import build
from graph_memory.graph_store import build_fresh
from storage.evidence_store import TABLE, EvidenceStore, evidence_schema
from test_stack import setup_brain as S
from test_stack import test_brain as TB
from test_stack.brain import basal_ganglia, callosum, notes, thalamus
from test_stack.brain.brainstem import Brain
from test_stack.brain.cerebellum import Judgements
from test_stack.brain.hypothalamus import Budget
from test_stack.brain.thought import SWITCHES, Thought
from tests.test_fixed_tests import quiet
from tests.test_transport_offline import FakeEmbedder
from tools.import_chats import load_rows

PASSED, FAILED = [], []
NOW = datetime(2026, 12, 23)
IP = "203.0.113.77"                         # a made-up address from the range kept for examples


def check(name, cond, info=""):
    (PASSED if cond else FAILED).append(name)
    print(("  ✅ " if cond else "  ❌ ") + name + ("" if cond else f"   -> {info}"))


CHAT = [
    ("i drink black coffee every morning", "2025-06-01 09:00:00"),
    ("thinking about getting a blue bike", "2025-07-01 12:00:00"),
    ("the shop on 5th has one", "2025-07-01 12:00:40"),
    ("yeah same", "2025-07-01 12:01:10"),
    ("i bought the blue bike", "2025-07-10 12:00:00"),
    ("line one of a long message\nand line two about zebras", "2025-07-11 12:00:00"),
    ("i love pineapple pizza", "2025-08-01 12:00:00"),
    ("i hate pineapple pizza", "2025-11-03 12:00:00"),
    ("my therapist said to rest", "2025-08-02 12:00:00"),
    ("i play valorant every night", "2025-08-15 22:00:00"),
    ("i stopped playing valorant", "2025-11-20 22:00:00"),
    ("he said, \"quote\" and, commas", "2025-08-16 10:00:00"),
    ("i fell off the blue bike and hurt my knee", "2025-11-21 10:00:00"),
    ("i drink black coffee every morning", "2025-11-25 09:00:00"),
] + [(f"random chat number {w} about the stream", f"2025-09-{n + 1:02d} 20:00:00") for n, w in enumerate(
    "one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen".split())]

NOTE = """# Bike plans

sell the blue bike before summer
ask the shop on 5th about the price

Pricing ideas:

charge five dollars for each photo pack
maybe a monthly plan later

my password: hunter2 dont lose it

therapist appointment friday
"""


class FakeReranker:
    """Scores by shared words. Counts how often it's used."""
    def __init__(self, fixed=None):
        self.calls, self.fixed = 0, fixed

    def scores(self, q, texts):
        self.calls += 1
        a = set(thalamus.META.sub(" ", q.lower().rstrip("?")).split())
        return [self.fixed if self.fixed is not None else len(a & set(x.lower().split())) / max(1, len(a)) for x in texts]


class LLM:
    def __init__(self, reply):
        self.reply, self.calls, self.seen = reply, 0, None

    def chat_json(self, messages, schema, max_tokens=0, temperature=0):
        self.calls, self.seen = self.calls + 1, messages
        return self.reply


def write_chat(path, rows, newline="\r\n"):
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator=newline)
        w.writerow(["time", "city", "ip", "login", "body_full", "body", "channel", "user_id"])
        for text, ts in rows:
            w.writerow([ts, "Springfield", IP, "agentmaddi", text, text[:10], "somechannel", "42"])


def world(chat=CHAT):
    tmp = Path(tempfile.mkdtemp())
    config = Config()
    config.storage_path, config.graph_path = str(tmp / "storage"), str(tmp / "graph" / "g.lbdb")
    config.stability_min, config.confidence_min = 0.3, 0.1            # the fake embedder has another scale
    path = tmp / "chat_messages.csv"
    write_chat(path, chat)
    emb = FakeEmbedder()
    import_again(tmp, config, emb, path)
    rebuild_graph(config, emb)
    (tmp / "notes" / "node_modules").mkdir(parents=True)
    (tmp / "notes" / "plans.txt").write_bytes(NOTE.replace("\n", "\r\n").encode())
    (tmp / "notes" / "node_modules" / "junk.txt").write_text("this is junk text")
    (tmp / "notes" / "pic.png").write_bytes(b"\x89PNG")
    return Namespace(tmp=tmp, config=config, path=path, emb=emb, data=tmp / "brain_data")


def notes_change():
    """Notes come and go. Only what's new is read by the model, and an address never points to something else."""
    print("\nNotes that change")
    w = world()
    f, seen, real = w.tmp / "notes", [], w.emb.encode_docs
    w.emb.encode_docs = lambda texts, *a, **k: (seen.extend(texts), real(texts, *a, **k))[1]
    store = EvidenceStore(w.config)
    again = lambda paths=None: (seen.clear(), S.only_notes(w.config, store, w.emb, paths, w.data, live=False))[1]
    (f / "ideas.txt").write_text("a map of every taco truck\n\nsell photo packs at games\n")
    (f / "Private stuff").mkdir()
    (f / "Private stuff" / "diary.txt").write_text("the secret garden is open")
    (f / "my private list.txt").write_text("the secret garden is closed")
    run_setup(w)
    check("nothing changed: she knows, without reading anything", not S.notes_changed(w.data))
    r = again()
    check("nothing new: the model reads nothing", r["new"] == 0 and not seen and r["notes"] == 4, (r, seen))
    find = lambda text: next((x["addr"] for x in brain_for(w, graph=False).h.items if text in x["text"]), None)
    check("anything called private is never opened", find("secret garden") is None and not any("rivate" in p for _, p in callosum.AddressBook(w.data / "addresses.db").files("notes")))
    looked, scan = [], os.scandir
    os.scandir = lambda p: looked.append(str(p)) or scan(p)
    notes.listed([f])
    os.scandir = scan
    check("...it isn't even looked into, so she doesn't see the names of the files in there", looked and not any("rivate" in x for x in looked), looked)
    for bad in (f / "Private stuff", f / "Private stuff" / "diary.txt"):
        try:
            again([bad])
            check("a private folder is refused, even if you ask", False, bad)
        except SystemExit as e:
            check("a private folder is refused, even if you ask", "private" in str(e))
    (f / "link").symlink_to(f / "Private stuff")
    (f / "link.txt").symlink_to(f / "Private stuff" / "diary.txt")
    again()
    check("...and not through a shortcut either", find("secret garden") is None)
    old = find("taco truck")
    (f / "ideas.txt").write_text("one more on top, hello there\n\na map of every taco truck\n\nsell photo packs at games\n")
    check("a note changed: she notices", S.notes_changed(w.data))
    r = again()
    check("only the new piece is read by the model, and the others keep their address", r["new"] == 1 and len(seen) == 1 and "one more" in seen[0] and find("taco truck") == old, (r, seen))
    (f / "ideas.txt").rename(f / "big plans.txt")
    again()
    b = brain_for(w, graph=False)
    check("renamed: the same address, with the new name", find("taco truck") == old and "big plans.txt" in strip(b.read(old)), (old, find("taco truck")))
    (f / "sub").mkdir()
    (f / "big plans.txt").rename(f / "sub" / "big plans.txt")
    again()
    check("moved to another folder: the same", find("taco truck") == old)
    (f / "sub" / "big plans.txt").rename(f / "new.txt")
    (f / "new.txt").write_text("something completely different, all of it\n\nand this too, all new words")
    again()
    check("another note with other words gets its own address", find("completely different").split(":")[0] != old.split(":")[0])
    check("a note that's gone: its address opens nothing, and the address test is still fine", find("taco truck") is None and brain_for(w, graph=False).book.words_at(old)[0] is None and not brain_for(w, graph=False).book.verify()[2])
    for x in list(f.glob("*.txt")):
        x.unlink()
    r = again()
    check("no notes left: she still starts", r["notes"] == 0 and not brain_for(w, graph=False).h.is_note.any())
    r = run_setup(w)
    check("the messages aren't read again either when they didn't change", r["moments"] == -1 and not [x for x in seen if "coffee" in x], (r["moments"], len(seen)))
    for n in range(150):
        (f / f"n{n}.txt").write_text("\n\n".join(f"note {n} says thing {k} about the fair" for k in range(4)))
    asked, look = [], Path.exists
    Path.exists = lambda self, *a, **k: (asked.append(self), look(self, *a, **k))[1]
    calls, said = [], []

    def stops(texts):                                        # Ctrl+C in the middle of the third step
        calls.append(len(texts))
        if len(calls) == 3:
            raise KeyboardInterrupt
        return real(texts)
    w.emb.encode_docs = stops
    try:
        S.do_notes(callosum.AddressBook(w.data / "addresses.db"), w.emb, w.config, [f], w.data, said.append)
    except KeyboardInterrupt:
        pass
    finally:
        Path.exists = look
    check("150 new notes: she doesn't ask the disk about every note again and again", len(asked) < 20, len(asked))
    check("you see how far she is", any(x.startswith("note 1 of 15") for x in said) and any(x.startswith("128 of 6") for x in said), said)
    w.emb.encode_docs = lambda texts, *a, **k: (seen.extend(texts), real(texts, *a, **k))[1]
    r = again()
    check("stopped in the middle: what was read is saved, and she goes on from there", r["notes"] == r["new"] + 256 >= 600 and len(seen) == r["new"], (r, len(seen)))
    vectors = {x["text"]: brain_for(w, graph=False).h.vectors[i] for i, x in list(enumerate(brain_for(w, graph=False).h.items))[-3:]}
    check("every piece has its own numbers", all(np.allclose(v, real([next(y for y in seen if t in y)])[0], atol=1e-5) for t, v in vectors.items() if any(t in y for y in seen)))
    from test_stack.brain.vectors import Vectors
    check("another model: nothing from the old one is used", not Vectors(w.data / "notes_vectors.db", "another one").have())
    book = callosum.AddressBook(w.tmp / "big.db")
    with book.db:
        book.db.executemany("INSERT INTO files VALUES(?,?,?)", [(n, f"/x/{n}.txt", "notes") for n in range(1, 300)])
    no = book.file_no("/x/one more.txt", "notes")
    addr = book.write(no, [("p", None, 1, 1)])[0]
    check("more than 255 notes fit, and their addresses open", addr == "0x012C:0001" or callosum.parse(addr) == (no, 1) and callosum.ADDRESS.fullmatch(addr) and book.look_up(addr), addr)

    (f / "data.txt").write_text("real words up here, about the fair\n\ndata " + "x7" * 20000 + " end\n\n" + " ".join(["averylongbutrealwordhere"] * 79))
    r = again()
    check("a blob of data or code is left out, and nothing too long goes to the model", find("real words up here") and find("x7x7") is None and max(map(len, seen)) <= notes.READS, max(map(len, seen or [""])))
    check("...and the addresses are still right", not brain_for(w, graph=False).book.verify()[2])

    print("\nWhat can be quoted from a note")
    s = notes.sentences
    check("a list keeps the line it hangs under", s("things i hate:\n- yogurt\n2) cold soup") == [("yogurt", "things i hate"), ("cold soup", "things i hate")], s("things i hate:\n- yogurt\n2) cold soup"))
    long = "this is one long sentence that goes on and on until\nthe next line. and then a new one"
    check("a sentence over two lines is one sentence", [x for x, _ in s(long)] == [long.split(". ")[0].replace("\n", " ") + ".", "and then a new one"], s(long))
    check("short lines are separate", [x for x, _ in s("buy milk\nnot today\n[x] call mom")] == ["buy milk", "not today", "call mom"], s("buy milk\nnot today\n[x] call mom"))
    p = notes.pieces(["things i hate:"] + [f"- thing number {n} is on this list for a reason" for n in range(20)])
    check("a long list that's cut in pieces still knows what it hangs under", len(p) > 1 and p[-1]["heading"] == "things i hate", [x["heading"] for x in p])


def burrito_world():
    """One exact match, and many weaker ones about the same thing."""
    w = world([("i like burritos", "2025-06-01 10:00:00")]
              + [(f"@viewer1 im eating a {x} burrito with {y} today", f"2025-06-{n + 2:02d} 10:00:00") for n, (x, y) in enumerate(
                  zip("nice big cold warm small huge".split(), "rice beans salsa cheese lime corn".split()))] + CHAT[14:])
    run_setup(w, False)
    return w


def rebuild_graph(config, emb):
    store = EvidenceStore(config)
    vec = {int(r["id"]): store.vectors[i] for i, r in enumerate(store.rows)}
    graph, vecs, _ = build(store.rows, vec, "", config.private_topics, emb, config.persona_name, all_rows=store.rows)
    build_fresh(config.graph_path, graph, vecs, {"embedding_model": config.embedding_model})


def import_again(tmp, config, emb, path):
    rows, _ = quiet(load_rows, path, Namespace(text_col=None, author_col=None, date_col=None, source="twitch"), config.owner_handles)
    rows.insert(0, "id", range(100, 100 + len(rows)))
    rows["vector"] = [v.tolist() for v in emb.encode_docs(rows["text"].tolist())]
    db = lancedb.connect(config.storage_path)
    db.create_table(TABLE, data=rows[["id", "text", "author", "is_owner", "source", "date", "ts", "channel", "vector"]],
                    schema=evidence_schema(emb.dim), mode="overwrite")


def run_setup(w, notes_too=True):
    return S.setup(w.config, EvidenceStore(w.config), w.emb, [w.path], [w.tmp / "notes"] if notes_too else None, w.data, live=False)


def brain_for(w, llm=None, reranker=None, graph=True):
    g = GraphMemory.from_config(w.config, w.emb).walker if graph else None
    return Brain(w.config, EvidenceStore(w.config), w.emb, g, llm, reranker or FakeReranker(), w.data)


def addresses(w):
    print("\nA. Addresses")
    r = run_setup(w)
    n = len(EvidenceStore(w.config).rows)
    check("every message has a file and line", r["known"] == r["all"] == n, r)
    check("address test: every one opens the right words", r["right"] == r["total"] and not r["bad"], r)
    b = brain_for(w)
    find = lambda text: next(x["addr"] for x in b.h.items if text in x["text"])
    zebra = find("zebras")
    e = b.book.look_up(zebra)
    lines = w.path.read_bytes().decode().split("\r\n")
    check("a message with a line break covers 2 lines", e["last"] == e["first"] + 1, e)
    lines = w.path.read_text(encoding="utf-8").split("\n")
    check("the line number is the real one in the file", "blue bike" in lines[b.book.look_up(find("i bought the blue"))["first"] - 1])
    out = strip(b.read(f"read {zebra}"))
    check("read opens the real words", "and line two about zebras" in out and "matches the real file" in out and "chat_messages.csv" in out, out)
    out = strip(b.read(find("the shop on 5th has one")))
    check("read shows what was said around it", "thinking about getting" in out and "yeah same" in out, out)
    everything = out + "".join(strip(b.read(x["addr"])) for x in b.h.items)
    raw = (w.data / "addresses.db").read_bytes()
    check("IPs, city and user ID never show and are never stored", IP not in everything and "Springfield" not in everything
          and IP.encode() not in raw and b"Springfield" not in raw and b"coffee" not in raw)
    check("a wrong address is handled", "Nothing lives" in b.read("0x07:9999") and "not an address" in b.read("read me"))
    check("small letters work too", "matches the real file" in strip(b.read(zebra.lower())))

    old = {x["text"]: x["addr"] for x in b.h.items}
    write_chat(w.path, [("a brand new first message", "2025-05-01 10:00:00")] + CHAT)       # everything moves down a line
    out = strip(b.read(zebra))
    check("if the file changed, it says so and doesn't show wrong words", "changed since the last setup" in out and "zebras" in out, out)
    import_again(w.tmp, w.config, w.emb, w.path)
    r = run_setup(w)
    b2 = brain_for(w)
    wrong = [m["text"] for m, i in zip(b2.graph.w.msgs, b2.graph.items) if i is not None and b2.h.items[i]["text"] != m["text"]]
    check("an old graph is noticed and never points at the wrong message", b2.graph.old and not wrong and "rebuild" in b2.status(), wrong)
    rebuild_graph(w.config, w.emb)
    check("...and it's fine again after a rebuild", not brain_for(w).graph.old)
    new = {x["text"]: x["addr"] for x in b2.h.items}
    check("importing again keeps every old address", all(new[k] == v for k, v in old.items()) and not r["bad"],
          [(k, v, new.get(k)) for k, v in old.items() if new.get(k) != v])
    check("the new message gets a new address", new["a brand new first message"] not in old.values())
    moved = w.tmp / "moved" / "chat_messages.csv"
    moved.parent.mkdir()
    w.path.rename(moved)
    w.path = moved
    run_setup(w)
    check("moving the file keeps the addresses too", {x["text"]: x["addr"] for x in brain_for(w).h.items} == new)
    r = S.setup(w.config, EvidenceStore(w.config), w.emb, None, None, w.data, live=False)
    check("running setup with nothing remembers the files", r["known"] == r["all"] and r["notes"] > 0, r)

    w2 = world()
    other = w2.tmp / "other.csv"
    write_chat(other, CHAT[:3])
    r = S.setup(w2.config, EvidenceStore(w2.config), w2.emb, [other], None, w2.data, live=False)
    b = brain_for(w2)
    lost = next(x["addr"] for x in b.h.items if "zebras" in x["text"])
    check("a message found in no file still gets an address", r["known"] == 3 and lost.startswith("0x00:")
          and "zebras" in b.read(lost) and "isn't known" in b.read(lost), (r, b.read(lost)))


def note_tests(w):
    print("\nB. Notes")
    b = brain_for(w)
    mine = [x for x in b.h.items if x["kind"] == "note"]
    texts = " | ".join(x["text"] for x in mine)
    check("notes are cut into pieces", len(mine) == 2 and "sell the blue bike" in texts and "photo pack" in texts, texts)
    check("a password never gets in", "hunter2" not in texts and b"hunter2" not in b"".join(
        p.read_bytes() for p in w.data.rglob("*") if p.is_file()))
    check("private topics never get in", "therapist" not in texts)
    check("junk folders and pictures are skipped", "junk" not in texts)
    bike = next(x["addr"] for x in mine if "blue bike" in x["text"])
    e = b.book.look_up(bike)
    check("line numbers match your editor", NOTE.split("\n")[e["first"] - 1].startswith("sell the blue"), e)
    check("read opens a note", "ask the shop on 5th" in b.read(bike) and "plans.txt lines 3-4" in strip(b.read(bike)), strip(b.read(bike)))
    check("notes are linked to messages by rare words", any("5th" in why or "shop" in why or "bike" in why
                                                             for _, why in b.book.links().get(bike, [])), b.book.links())
    long = "word " * 70 + ". " + "other " * 70 + "."
    p = notes.pieces([long, "", "x", "", "Title", "", "some text goes here, with a comma."])
    check("a very long line is cut into pieces on the same line", [x["first"] for x in p[:2]] == [1, 1] and p[-1]["heading"] == "Title", p)
    f = w.tmp / "u.txt"
    f.write_bytes("héllo wörld notes".encode("utf-16"))
    p = notes.pieces(["buy film", "", "call the shop", "", "sell the bike"])
    check("short lines on their own stay separate", [x["text"] for x in p] == ["buy film", "call the shop", "sell the bike"]
          and not any(x["heading"] for x in p), p)
    check("Notepad's Unicode files open", notes.read_lines(f) == ["héllo wörld notes"])
    for bad in ("sk-abcdefghijklmnopqrstuv", "4111 1111 1111 1111", "password is cat", "API key 123", "123-45-6789"):
        check(f"secret spotted: {bad[:12]}...", bool(notes.SECRET.search("my " + bad)))
    check("a normal date isn't a secret", not notes.SECRET.search("meet on 2025-06-12 at 10:30, call 555 1234"))


def last_july():
    """Your messages are from 2025, and it's december 2026."""
    w = world()
    quiet(run_setup, w)
    b = brain_for(w)
    def look(q):
        t = Thought(q)
        thalamus.route(t, NOW)
        b.senses.sense(t)
        b.h.recall(t)
        return t, {b.h.store.rows[b.h.items[i]["row"]]["date"][:7] for i in t.hits if b.h.items[i]["kind"] == "message"}
    t, dates = look("what did you do in july?")
    check("'in july' without a year: the last july there are messages from", dates == {"2025-07"} and not t.flags, (dates, t.flags))
    t, dates = look("what did you do in july 2024?")
    check("...but a year you name is never changed", len(dates) > 1 and "searched everything" in " ".join(t.flags), (dates, t.flags))
    span = (thalamus._day(2026, 7), thalamus._day(2026, 8), "in july")
    has = lambda year: lambda a, b: a == thalamus._day(year, 7)
    check("...this july if there's something, else the newest one, and 5 years back at most", [thalamus.last_time(span, has(y))[0] for y in (2026, 2024, 2019)] ==
          [thalamus._day(2026, 7), thalamus._day(2024, 7), thalamus._day(2026, 7)])
    check("february 29 is no problem", thalamus.last_time((thalamus._day(2028, 2, 29), thalamus._day(2028, 3), "february 29"), lambda a, b: a == thalamus._day(2025, 2, 28))[0] == thalamus._day(2025, 2, 28))


def times():
    print("\nC. Time search")
    day = lambda s: datetime.utcfromtimestamp(s).strftime("%Y-%m-%d")
    for q, want in [("what did i say last month", ("2026-11-01", "2026-12-01")), ("in march", ("2026-03-01", "2026-04-01")),
                    ("last december", ("2025-12-01", "2026-01-01")), ("last summer", ("2026-06-01", "2026-09-01")),
                    ("in june 2025", ("2025-06-01", "2025-07-01")), ("yesterday", ("2026-12-22", "2026-12-23")),
                    ("two weeks ago", ("2026-12-06", "2026-12-13")), ("last winter", ("2025-12-01", "2026-03-01")),
                    ("on july 15", ("2026-07-15", "2026-07-16")), ("july 15th 2025", ("2025-07-15", "2025-07-16")), ("the 15th of july, 2025", ("2025-07-15", "2025-07-16")),
                    ("december 30", ("2025-12-30", "2025-12-31")), ("july 2025", ("2025-07-01", "2025-08-01")), ("july 45", None), ("i may 2 times a day", None),
                    ("i march every day", None), ("may i ask", None), ("what do you drink at night", None),
                    ("the last time you ate", None), ("your first year", None)]:
        r = thalamus.time_range(q, NOW)
        got = (day(r[0]), day(r[1])) if r else None
        check(f"'{q}' -> {want[0] if want else 'no time'}", got == want, got)
    for q, want in [("do you like soda?", True), ("what did i say about vans?", True), ("whats in my notes about pricing?", True), ("what happened with the bike?", True),
                    ("how do you feel about soda?", True), ("how would you relax?", True), ("how do you make soda?", False), ("guess what happened", False), ("you wont believe what happened", False), ("what happened with the bike?", True), ("meow", False), ("how do i boil eggs?", False), ("tell me a joke", False), ("whats up", False), ("whats 2+2?", False)]:
        check(f"'{q}' {'is' if want else 'is not'} for the brain", thalamus.wants_memory(q) == want)
    topic = lambda q: thalamus.route(Thought(q), NOW).words
    asks = ["how do you feel about soda?", "what do you think about soda?", "what do u think of soda", "what did you say about soda?", "are you thinking about soda?"]
    check("the topic is only what it's about, not how you ask it", {topic(q) for q in asks} == {"soda"}, [topic(q) for q in asks])
    check("...in other words too", all(topic(q).split()[-1] == "soda" and not {"opinion", "thoughts", "take", "whats"} & set(topic(q).split())
                                       for q in ("what's your opinion on soda?", "your thoughts on soda?", "whats ur take on soda")), topic("whats ur take on soda"))
    check("...but if there's nothing else, those words stay", topic("what are you thinking about?") == "thinking" and topic("how do you feel?") == "feel"
          and "take" in topic("what do you take on trips?"))
    check("...'show me' is asking, 'the show' is a topic", topic("what did you think about the show?") == "the show" and topic("what did you find?") == "find"
          and topic("find my notes about soda") == topic("what did i tell you about soda?") == "soda" and "show" not in topic("show me what i said about soda").split())


def thinking(w):
    print("\nD. Thinking")
    rr = FakeReranker()
    b = brain_for(w, reranker=rr)
    top = lambda t: b.h.items[t.order[0].item]["text"] if t.order else None
    t = b.think("do you drink coffee?", now=NOW)
    check("both databases agree -> easy path, but the reranker still checks", t.path == "easy" and rr.calls > 0 and "coffee" in top(t), (t.path, rr.calls, top(t)))
    check("saying the same thing twice counts once", sum("black coffee" in b.h.items[h.item]["text"] for h in t.order) == 1)
    check("the parts ran in order", t.trace[:5] == ["thalamus", "amygdala", "sensory", "hippocampus", "temporal lobe"], t.trace)
    t = b.think("what was i thinking about zzz?", now=NOW)
    check("they don't agree -> hard path", t.path == "hard" and rr.calls > 0, (t.path, t.flags))
    t = brain_for(w, reranker=FakeReranker(0.1)).think("what was i thinking about zzz?", now=NOW)
    check("not sure -> looks back once, only once", t.trace.count("hippocampus") == 2 and "looked twice" in t.flags, t.trace)

    t = brain_for(w, reranker=FakeReranker(0.9)).think("what did i say about the bike in november 2025?", now=NOW)
    dates = {b.h.items[h.item]["secs"] for h in t.shown if b.h.items[h.item]["kind"] == "message"}
    check("time search only looks in that month", "knee" in top(t) and all(datetime.utcfromtimestamp(s).month == 11 for s in dates), top(t))
    t = b.think("what did i say about the bike in november 2025?", {"time search"}, now=NOW)
    check("...and can be switched off", t.since is None)
    t = b.think("what did i say about coffee last month?", now=NOW)
    check("nothing from then -> searches everything and says so", "coffee" in top(t) and any("searched everything" in f for f in t.flags), t.flags)
    check("private questions stop at the amygdala", b.think("what did your therapist say?").trace == ["thalamus", "amygdala"])
    check("private messages have no address", not any("therapist" in x["text"] for x in b.h.items))

    t = b.think("what is in my notes about the bike?", now=NOW)
    check("'my notes' only looks in notes", t.order and all(b.h.items[h.item]["kind"] == "note" for h in t.order), [b.h.items[h.item]["text"] for h in t.order])
    i = next(n for n, x in enumerate(b.h.items) if x["text"] == "yeah same")
    a, z = (b.think("getting a blue bike", {"graph vote", "note links", *x}) for x in ((), ("context keys",)))
    rank = lambda t: next((n for n, h in enumerate(b.h.ranked(t)) if h.item == i), 999)
    check("'yeah same' is found by the moment around it", "moment" in a.hits[i].found and rank(a) < rank(z), (rank(a), rank(z)))
    t = b.think("tell me about the pineapple pizza")
    check("opposite feelings are pointed out", len(t.opposite) == 1, t.opposite)
    t = b.think("what happened with the bike?")
    linked = [h for h in t.hits.values() if h.why]
    check("the graph adds linked memories and says why", linked and all("from 0x" in h.why or "shares" in h.why for h in linked), linked)

    b9 = brain_for(burrito_world())
    t = b9.think("do you like burritos?", now=NOW)
    first = [b9.h.items[h.item]["text"] for h in t.shown]
    check("the best match isn't pushed down by its own links", first and first[0] == "i like burritos", (first, t.path))
    out = strip(b9.block(b9.think("are you eating a warm burrito with cheese today?")))
    check("other people's names aren't shown", "viewer1" not in out and "im eating a warm burrito" in out, out)

    base = b.think("what happened with the bike?")
    for s in SWITCHES:
        t = b.think("what happened with the bike?", {s})
        used = {k for h in t.hits.values() for k in h.found}
        gone = {"context keys": {"moment"}, "rare words": {"rare words"}, "graph vote": {"graph", "links"}, "note links": {"note link"}}.get(s, set())
        check(f"switch '{s}' works", not used & gone and t.order and (s != "reranker" or all(h.judged is None for h in t.order)), used)
    t1, t2 = b.think("what happened with the bike?"), base
    check("the same question gives the same answer", [h.item for h in t1.order] == [h.item for h in t2.order])

    alone = brain_for(w, graph=False)
    t = alone.think("do you drink coffee?")
    check("no graph -> still works", t.path == "hard" and t.shown, t.flags)

    class NoReranker:
        def get(self): return None
    t = brain_for(w, reranker=NoReranker()).think("what was i thinking about zzz?")
    check("no reranker -> still works and says so", t.order and any("isn't downloaded" in f for f in t.flags), t.flags)
    t = brain_for(w, reranker=FakeReranker(0.05)).think("what was i thinking about zzz?")
    check("nothing matches well -> not sure", not t.sure and "not sure these answer it" in t.flags and len(t.shown) <= 2)


def talking(w):
    print("\nE. The LLM and what you see")
    q = "what was the zzz plan with the bike"
    good = json.dumps({"lines": [2], "answer": "I bought the blue bike [2]"})

    class Order(FakeReranker):
        def scores(self, q, texts):
            return [0.9 if "fell off" in x else 0.8 if "bought" in x else 0.1 for x in texts]
    llm = LLM(good)
    b = brain_for(w, llm, Order())
    t = b.think(q, {"conflict alarm"})
    check("picks a line first, then answers from it", t.summary == "I bought the blue bike [1]", (t.summary, t.path, t.flags, llm.seen and llm.seen[1]))
    check("the line it used is shown first, as [1]", "bought" in b.h.items[t.shown[0].item]["text"])
    check("the notepad is small", llm.seen[1]["content"].count("\n[") <= 6)
    t = brain_for(w, LLM(json.dumps({"lines": [1], "answer": "I crashed a motorcycle in Paris [1]"})), Order()).think(q, {"conflict alarm"})
    check("a made-up answer is thrown away, the quotes stay", t.summary == "" and t.shown, t.summary)
    for bad in ("not json", "[]", '{"lines": [99], "answer": "x"}', '{"lines": [], "answer": "I bought it"}'):
        t = brain_for(w, LLM(bad), Order()).think(q, {"conflict alarm"})
        check(f"broken reply {bad[:14]!r} is harmless", t.summary == "" and t.shown)
    llm = LLM(good)
    brain_for(w, llm, Order()).think("do you drink coffee?")
    check("the easy path never calls the LLM", llm.calls == 0)
    check("the token budget stops big prompts", not Budget(50).can_spend([{"content": "x" * 400}]))

    out = strip(b.block(b.think(q)))
    check("it shows the address, file, line and how it was found", "0x0" in out and "chat_messages.csv line" in out and "found by" in out, out)
    check("it tells you how to open it", "type: read 0x0" in out)

    from tests.test_transport_offline import ConversationAdapter
    from test_stack import winter
    from test_stack.progress import Bar

    class Store:
        def save_turn(self, *a): pass
        def get_recent(self, *a): return []

    class NoAI:
        def generate(self, *a): yield "chatting"
    real, winter.make_brain = winter.make_brain, lambda *a: b
    try:
        rag = type("R", (), {"retrieve": lambda s, *a, **k: []})()
        ad = winter.add_brain(ConversationAdapter, lambda: Bar(["spark", "spread", "agree", "filter", "read"], live=False))(
            Store(), rag, NoAI(), transport=None, config=w.config)
        say = lambda x: strip("".join(ad.chat(x)))
        check("in Winter: her answer comes first, then the brain", say("do you drink coffee?").index("chatting") < say("do you drink coffee?").index("🧠"))
        check("in Winter: small talk doesn't wake the brain", "🧠" not in say("meow"))
        addr = t.shown[0].addr
        check("in Winter: read opens an address", "📍" in say(f"read {addr}") and "📍" in say(addr) and "chatting" not in say(f"read {addr}"))
        winter.make_brain = lambda *a: None
        ad = winter.add_brain(ConversationAdapter)(Store(), rag, NoAI(), transport=None, config=w.config)
        check("in Winter: no brain set up -> normal Winter", "chatting" in "".join(ad.chat("do you drink coffee?")))
    finally:
        winter.make_brain = real


def your_design(w):
    print("\nF. Cabinet, stasis formula and 3 votes")
    from test_stack.brain import stasis, votes
    drawers = w.tmp / "facts"
    drawers.mkdir()
    (drawers / "games.json").write_text(json.dumps({"question": "what games do you play?", "about": "games",
        "facts": [{"fact": "i play valorant", "stasis": 0.6, "mentions": 3, "days": 2}]}))
    w.config.cabinet_path = str(drawers)
    b = brain_for(w)
    text = lambda t: [b.h.items[h.item]["text"] for h in t.order]
    q = "what games do you play?"
    found = lambda t: [h for h in t.hits.values() if "cabinet" in h.found]
    without, with_it = b.think(q, add=()), b.think(q, add={"cabinet"})
    check("cabinet: finds Valorant messages that never say 'game'", not found(without)
          and any("valorant" in b.h.items[h.item]["text"] for h in found(with_it)), [b.h.items[h.item]["text"] for h in found(with_it)])
    check("cabinet: says which drawer and fact led there", any("games drawer: 'i play valorant'" == h.why for h in found(with_it)), [h.why for h in found(with_it)])
    check("cabinet: a question no drawer fits is left alone", not found(b.think("what happened with the bike?", add={"cabinet"})))

    check("stasis: the formula is mean / (1 + variance)", abs(stasis.score([0.2, 0.8]) - 0.5 / 1.09) < 1e-9 and stasis.score([]) == 0)
    check("stasis: steady beats shaky with the same average", stasis.score([.6, .6, .6]) > stasis.score([1, .8, 0]))
    t = b.think("what happened with the bike?", add=())
    ps = stasis.opinions(t, b.h, reranker=True)
    check("stasis: every score is 0 to 1", ps and all(0 <= p <= 1 for v in ps.values() for p in v))
    only_dense = [i for i in ps if not any(b.h.same[i] in {b.h.same[j] for j in f} for f in t.scores.values()) and t.hits[i].judged is None]
    check("stasis: a search that didn't find it isn't counted as 0", all(len(ps[i]) == len(t.sims) for i in only_dense))
    for e in ("stasis merge", "stasis final"):
        t = b.think("what happened with the bike?", add={e})
        check(f"{e}: works and still finds the bike", t.order and "bike" in " ".join(text(t)[:3]), text(t)[:3])

    class Voter:
        def __init__(self, *ballots):
            self.ballots, self.calls, self.sizes = list(ballots), 0, []

        def chat_json(self, messages, schema, max_tokens=0, temperature=0):
            self.sizes.append(messages[1]["content"].count("\n["))
            r = self.ballots[self.calls % len(self.ballots)]
            self.calls += 1
            if r is None:
                raise TimeoutError("down")
            return json.dumps({"pick": r, "style": 1, "direct": True})
    fresh = lambda: b.think("what happened with the bike?", {"reranker"}, add=(), speak=False)
    t = fresh()
    second = t.order[1]
    v = Voter([2], [2], [1])
    votes.decide(t, b.h, v, w.config)
    check("3 votes: the majority goes first", t.order[0] is second and t.picked == [second] and v.calls == 3 and v.sizes[0] == 6, (v.calls, v.sizes))
    v, t = Voter([1], [2], [3], [2], [2], [2]), fresh()
    votes.decide(t, b.h, v, w.config)
    check("3 votes: split -> looks at more, votes once more", v.calls == 6 and v.sizes[-1] == 10 and t.sure and any("split" in f for f in t.flags), (v.calls, v.sizes, t.flags))
    v, t = Voter([1], [2], [3]), fresh()
    votes.decide(t, b.h, v, w.config)
    check("3 votes: split twice -> not sure", v.calls == 6 and not t.sure and not t.picked)
    t = fresh()
    t.order[0].judged, t.order[1].judged = 0.97, 0.2
    v = Voter([2])
    votes.decide(t, b.h, v, w.config)
    check("3 votes: one clear winner needs no vote", v.calls == 0 and t.picked == [t.order[0]])

    qs = ["what happened with the bike?", "do you drink coffee?"]
    kept = {}
    setups, *_ = TB.results(b, qs, live=False, kept=kept)
    check("the test covers all of your design", {"with cabinet", "with stasis merge", "with stasis final"} <= set(setups)
          and set(kept) == {"with 3 votes", TB.MINE}, setups.keys())
    quiet(TB.with_votes, b, setups, qs, kept, Voter([1]), TB.Remembered(w.emb, qs), live=False, wait=0)
    check("...and Winter's own answer from start to finish", len(setups[TB.FULL]) == 2 and "coffee" in b.h.items[setups[TB.FULL][qs[1]][0]]["text"], setups.get(TB.FULL))
    kept = {}
    setups, *_ = TB.results(b, ["what happened with the bike?"], live=False, kept=kept)
    for th in kept.values():
        for x in th.values():
            for h in x.order:
                h.judged = None
    _, said = quiet(TB.with_votes, b, setups, ["what happened with the bike?"], kept, Voter(None), TB.Remembered(w.emb, qs), live=False, wait=0)
    check("if the voter dies, that setup is left out, not scored as bad", "with 3 votes" not in setups and "left out" in said, said)
    s = {TB.ALL: (60, 30, 20), "with cabinet": (66, 31, 22), "with 3 votes": (62, 30, 20), "with stasis merge": (50, 28, 20), "without reranker": (41, 25, 15)}
    check("only parts that clearly helped are kept", TB.winners(s, 40) == ["cabinet"])
    _, said = quiet(TB.report, s, 40, 1, 1.0)
    check("the report says what each one did", "turned on" in said.split("with cabinet")[1].split("\n")[0] and "left off" in said.split("with stasis merge")[1].split("\n")[0], said)
    (w.data / "keep.json").write_text('["cabinet"]')
    b2 = brain_for(w)
    check("what won is used from then on", b2.keep == {"cabinet"} and found(b2.think(q)) and not found(b2.think(q, add=())))
    (w.data / "keep.json").unlink()


def ai_judging(w, b, setups, qs):
    from test_stack.ai_judge import Corrections, Opinions, settle

    class Judge:
        """Says yes to a message with 'blue bike'. As a list, it also picks 'knee' lines, so those are split."""
        def __init__(self, broken=0):
            self.calls, self.broken, self.seen = 0, broken, []

        def chat_json(self, messages, schema, max_tokens=0, temperature=0):
            self.calls += 1
            if self.calls <= self.broken:
                raise TimeoutError("timed out")
            ask = messages[1]["content"]
            self.seen.append(ask)
            if "verdict" in schema["properties"]:
                self.rules = messages[0]["content"]
                said = "bought it" if "bought" in ask else "none" if "knee" in ask else "maybe"
                return json.dumps({"answer": said, "verdict": "no" if said == "maybe" else "yes"})
            if "answers" in schema["properties"]:
                mine = ask.split("wrote: ")[1].split("(the message before")[0]
                return json.dumps({"answers": "yes" if "blue bike" in mine and "knee" not in mine else "no"})
            lines = ask.split("\n\n")[1].split("\n")
            return json.dumps({"lines": [n for n, x in enumerate(lines, 1) if "blue bike" in x.split("(the message before")[0]] + [99]})

    text = lambda i: b.h.items[i]["text"]
    ai, judge = Opinions(w.tmp / "ai.json"), Judge()
    ok, _ = quiet(TB.ai_judge, b, setups, qs, judge, ai, live=False)
    got = {text(i): ai.get(qs[0], text(i)) for i in TB.pool(setups, qs[0])}
    check("AI judge: yes, no, and split when its two answers differ", ok and got["i bought the blue bike"] == "yes"
          and got["i fell off the blue bike and hurt my knee"] == "split"
          and ai.get(qs[1], "i drink black coffee every morning") == "no", got)
    check("AI judge: isn't told what found a memory", not any(x in " ".join(judge.seen) for x in ("0x0", "graph", "vector", "found by")))
    before = judge.calls
    quiet(TB.ai_judge, b, setups, qs, judge, Opinions(w.tmp / "ai.json"), live=False)
    check("AI judge: never judges the same line twice", judge.calls == before)
    ok, _ = quiet(TB.ai_judge, b, setups, qs, Judge(broken=2), Opinions(w.tmp / "x.json"), live=False, wait=0)
    check("AI judge: it heals from 2 failures in a row", ok)
    ok, said = quiet(TB.ai_judge, b, setups, qs, Judge(broken=3), Opinions(w.tmp / "y.json"), live=False, wait=0)
    check("AI judge: a question that keeps failing is skipped, the rest go on", ok and "Skipped after 3 tries: " + qs[0] in said, said)
    ok, said = quiet(TB.ai_judge, b, setups, qs * 2, Judge(broken=99), Opinions(w.tmp / "z.json"), live=False, wait=0)
    check("AI judge: if the model is really gone, it says so", ok is False and "carry on" in said)

    mine = Judgements(w.tmp / "mine.json")
    mine.put(qs[0], ["i bought the blue bike", "thinking about getting a blue bike"], {1})        # you skipped the second one
    at = lambda x: next(n for n, i in enumerate(b.h.items) if i["text"].startswith(x))
    two = {TB.ALL: {qs[0]: [at("i bought"), at("i fell"), at("random chat")]},              # what only the brain has: fell, random
           TB.WINTER: {qs[0]: [at("i bought"), at("thinking about")]}}                      # what only Winter has: thinking
    q1 = qs[:1]
    TB.ai_judge(b, two, q1, judge, ai, live=False)
    left, said = quiet(TB.ask_unsure, b, two, q1, mine, ai, lambda _: "y")
    check("the blind check only asks about lines one search found and the other didn't", left == 0 and "knee" in said
          and "thinking about getting" in said and "random chat" not in said and "i bought the blue" not in said, said)
    check("...without saying which search found them", "brain" not in said and "Winter" not in said, said)
    check("...and counts your answers for each side", TB.blind_check(b, two, q1, mine) == {"brain": [1, 1], "winter": [1, 1]},
          TB.blind_check(b, two, q1, mine))
    left, said = quiet(TB.ask_unsure, b, two, q1, Judgements(w.tmp / "mine.json"), ai, lambda _: 1 / 0)
    check("...and never twice", left == 0)
    check("your pick beats the AI's", settle(mine, ai, qs[0], "i fell off the blue bike and hurt my knee") is True)

    ai, fixed, mine = Opinions(w.tmp / "c1.json"), Corrections(w.tmp / "c2.json"), Judgements(w.tmp / "c3.json")
    mine.put(qs[0], ["i bought the blue bike", "thinking about getting a blue bike"], {1})
    mine.put_one(qs[0], "i fell off the blue bike and hurt my knee", False)
    judge = Judge()
    ok, _ = quiet(TB.ai_judge, b, setups, qs, judge, ai, fixed, mine, live=False)
    bought, fell, think = (next(x["text"] for x in b.h.items if x["text"].startswith(s)) for s in ("i bought", "i fell", "thinking"))
    check("self-correct: a proven yes stays, with the answer in words", ok and fixed.get(qs[0], bought) and fixed.words(qs[0], bought) == "bought it")
    check("self-correct: 'yes' with no answer to write down becomes no", fixed.get(qs[0], fell) is False)
    check("self-correct: a first yes can be taken back", ai.get(qs[0], think) == "yes" and fixed.get(qs[0], think) is False)
    check("self-correct: it learns from your other picks, never this question's", all(x[0] != qs[1] for x in TB.examples(b, setups, qs, mine, qs[1]))
          and TB.examples(b, setups, qs, mine, qs[0]) == [] and len(TB.examples(b, setups, qs, mine, qs[1])) == 2)
    first, then, n = TB.self_check(b, setups, qs, mine, ai, fixed)
    check("self-correct: kept when it's closer to you", (then, n) == (2, 2) and fixed.keep, (first, then, n))
    for v in fixed.data.values():
        v["yes"] = not v["yes"]
    first, then, n = TB.self_check(b, setups, qs, mine, ai, fixed)
    check("self-correct: thrown away when it's worse", then < first and not fixed.keep and settle(mine, ai, qs[0], think, fixed) is True, (first, then, n))
    fixed = Corrections(w.tmp / "c2.json")
    check("a line you only skipped is decided by the AI, a line you answered isn't", settle(mine, ai, qs[0], think, fixed) is False
          and settle(mine, ai, qs[0], fell, fixed) is False and settle(mine, ai, qs[0], bought, fixed) is True)
    _, said = quiet(TB.show_answers, b, setups, qs, lambda q, t: settle(mine, ai, q, t, fixed), fixed)
    check("the answers are shown under each question", all(q in said for q in qs) and "✓ 0x01" in said and "= bought it" in said, said)


def switch_test(w):
    print("\nG. The switch-off test")
    b = brain_for(w)
    qs = ["what happened with the bike?", "do you drink coffee?"]
    setups, easy, secs = TB.results(b, qs, live=False)
    check("it tries every part that can change something", {f"without {s}" for s in SWITCHES if s != "conflict alarm"} <= set(setups), setups.keys())
    j = Judgements(w.tmp / "j.json")
    said = iter(["9999", "1 2", "none"])
    done, text = quiet(TB.judge, b, setups, qs, j, lambda _: next(said))
    check("wrong numbers are asked again", done == qs and "Just the numbers" in text, (done, text))
    check("it never says what found it", "vector" not in text and "graph" not in text and "0x" not in text)
    done, text = quiet(TB.judge, b, setups, qs, Judgements(w.tmp / "j.json"), lambda _: 1 / 0)
    check("you're never asked twice", done == qs)
    ai_judging(w, b, setups, qs)
    s = TB.score(b, setups, qs, j.get)
    out, text = quiet(TB.report, s, 2, easy, secs)
    check("the report has a verdict for every part", len(out) == 7 and "can't tell yet" in text, text)
    fake = {TB.ALL: (10, 5, 3), "without reranker": (7, 4, 3), "without graph vote": (12, 5, 3), "without rare words": (10, 5, 3)}
    out, text = quiet(TB.report, fake, 5, 1, 1.0)
    check("helps / hurts / can't tell are the right way round", "HELPS" in text.split("without reranker")[1].split("\n")[0]
          and "HURTS" in text.split("without graph vote")[1].split("\n")[0] and "can't tell" in text.split("without rare words")[1].split("\n")[0], text)
    check("the questions file loads", len(TB.questions(ROOT / "test_stack" / "brain_questions.txt")) >= 10)


def reranker_code():
    """Runs the real reranker code on a tiny made-up model, if torch and transformers are installed."""
    print("\nH. Reranker code")
    try:
        import torch
        from tokenizers import Tokenizer, models, pre_tokenizers
        from transformers import PreTrainedTokenizerFast, Qwen3Config, Qwen3ForCausalLM
    except ImportError:
        print("  -  skipped (torch or transformers isn't installed)")
        return
    from test_stack.brain.prefrontal import PREFIX, SUFFIX, TASK, Reranker
    words = sorted(set((PREFIX + SUFFIX + TASK + " <Instruct>: <Query>: <Document>: yes no do you like tea i a very long one here").split()))
    tk = Tokenizer(models.WordLevel({w: n for n, w in enumerate(["<unk>", "<pad>"] + words)}, unk_token="<unk>"))
    tk.pre_tokenizer = pre_tokenizers.WhitespaceSplit()
    tok = PreTrainedTokenizerFast(tokenizer_object=tk, unk_token="<unk>", pad_token="<pad>", padding_side="left")
    torch.manual_seed(1)
    m = Qwen3ForCausalLM(Qwen3Config(vocab_size=len(words) + 2, hidden_size=32, intermediate_size=64, num_hidden_layers=2,
                                     num_attention_heads=2, num_key_value_heads=1, head_dim=16)).eval()
    texts = ["i like tea", "i a very long one here " * 3, "tea"]
    together = Reranker(m, tok).scores("do you like tea", texts, batch=3)
    apart = [Reranker(m, tok).scores("do you like tea", [x])[0] for x in texts]
    check("scores are between 0 and 1", all(0 < s < 1 for s in together), together)
    check("padding doesn't change the scores", np.allclose(together, apart, atol=1e-4), (together, apart))


if __name__ == "__main__":
    os.chdir(ROOT)
    w = world()
    addresses(w)
    note_tests(w)
    notes_change()
    times()
    last_july()
    thinking(w)
    talking(w)
    your_design(w)
    switch_test(w)
    reranker_code()
    print(f"\n{len(PASSED)} passed, {len(FAILED)} failed")
    sys.exit(bool(FAILED))
