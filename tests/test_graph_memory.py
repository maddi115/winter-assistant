#!/usr/bin/env python
"""Offline tests for graph memory (Winter's 5th result).

No Ollama, no embedding download, no real data: builds a small fake graph in a temp folder.
Run from the winter-assistant folder:   python tests/test_graph_memory.py
"""
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from graph_memory import graph_router
from graph_memory.graph_block import GraphMemory, render
from graph_memory.graph_extract import find_slot, find_rels, is_moment, norm_text
from graph_memory.graph_links import build
from graph_memory.graph_store import build_fresh

PASSED, FAILED = [], []
ME = "streamerx"                      # the owner's handle in these tests (placeholder)


def check(name, cond, info=""):
    (PASSED if cond else FAILED).append(name)
    print(("  ✅ " if cond else "  ❌ ") + name + ("" if cond else f"   -> {info}"))


def msg(i, text, when, author=ME, channel="twitch"):
    day, _, clock = when.partition(" ")
    return {"id": i, "text": text, "ts": f"2026-{day}T{clock or '20:00:00'}", "date": f"2026-{day}",
            "channel": channel, "author": author, "is_owner": author == ME}


ROWS = [
    msg(1, "my main camera is the a7iii", "10-03"),
    msg(2, "the a7iii is my main camera fr", "10-10"),
    msg(3, "i switched my camera to the a7iv", "11-18"),
    msg(4, "i shot the coliseum game with my a7iv", "11-22 20:00:00"),
    msg(5, "yo where are the pics from the game?", "11-22 20:01:30", author="viewer1"),
    msg(6, "my photos from the game are up on my page", "11-22 20:02:00"),
    msg(7, "lol", "11-22 20:01:00", author="viewer2"),
    msg(8, "i love sushi", "09-01"),
    msg(9, "i hate sushi now ngl", "11-01"),
    msg(10, "i love pineapple pizza", "11-02"),
    msg(11, "i hate pineapple pizza", "11-03"),
    msg(12, "i used to play valorant every night", "08-15"),
    msg(13, "do you like tacos?", "11-04"),                                     # a question: never a fact
    msg(14, "my therapist said to rest", "11-05"),                              # private: never anywhere
    msg(15, "i drink matcha every morning", "11-01"),
    msg(16, "i drink matcha every morning lol", "11-08"),
    msg(17, "i drink matcha every morning", "11-15"),
    msg(18, f"good morning {ME} we got your application and will call you", "11-16"),  # a paste
    msg(19, "we " + "blah " * 45, "11-17"),                                     # a long paste
    msg(20, "im drinking coffee right now", "11-20"),                           # a moment
    msg(21, "i drink black coffee every morning", "10-01"),                     # a habit
    msg(22, "cuz if i do pig out now its mostly home made foods", "09-03"),
    msg(23, "my daddy made chicken wings", "06-01"),
    msg(24, "anyone seen the game", "01-05", author="viewer1"),                 # nowhere near you: dropped
    # hopscotch: "coffee" and "break my fast" are never in the same line, but the same session joins them
    msg(25, "i always drink plain black coffee no sugar", "08-23 11:50:00", channel="helgascreator"),
    msg(26, "i break my fast with greek yogurt every morning", "08-23 11:53:00", channel="helgascreator"),
    # noise that made junk before
    msg(27, "took a taxi once with my momma after the party", "08-10"),
    msg(28, "i went to take a nap lol", "07-26"),
    msg(29, "my body is totally messed up", "06-05"),
    msg(30, "XDDD IM DYING", "06-10"), msg(31, "XDDD IM DYING", "06-11"), msg(32, "XDDD IM DYING", "06-12"),
    msg(33, "i dont like plain yogurt", "07-21"),
    msg(34, "dont worry viewer3 u have us now", "08-27"),
    msg(35, "yeah we here viewer3", "08-26"),
    msg(36, "i drink the white monster energy", "07-16"),
    msg(37, "i felt dizzy in the morning with black and white flashes", "07-18"),
    msg(38, "a cop stopped me on my bike", "08-18"),
    msg(39, "i love iced coffee", "06-24", channel="matsheart"),          # same line said in two chats
    msg(40, "i love iced coffee", "06-25", channel="helgascreator"),
]
PRIVATE = ["therapist", "therapy"]


class FakeEmbedder:
    """Bag-of-words hashing vectors: shared words -> similar vectors (no model download)."""
    dim = 128

    def _vec(self, text):
        import hashlib
        import numpy as np
        from retrieval.gradient import tokenize
        v = np.zeros(self.dim, dtype=np.float32)
        for w in tokenize(text):
            v[int(hashlib.md5(w.encode()).hexdigest(), 16) % self.dim] += 1.0
        n = np.linalg.norm(v)
        return v / n if n else v

    def encode_docs(self, texts):
        import numpy as np
        return np.stack([self._vec(t) for t in texts])

    def encode_query(self, text):
        return self._vec(text)


def make(tmp, cabinet="", vectors=False):
    emb = FakeEmbedder() if vectors else None
    mine = [r for r in ROWS if r["is_owner"]]
    msg_vec = {r["id"]: emb._vec(r["text"]) for r in mine} if vectors else None
    # the fake embedder only counts shared words, so it scores paraphrases lower than Qwen3 does
    graph, vecs, stats = build(mine, msg_vec, cabinet_path=cabinet, private_topics=PRIVATE, embedder=emb,
                               persona=ME, own_names=[ME], all_rows=ROWS, later_sim=0.3 if vectors else 0.5)
    path = os.path.join(tmp, "winter.lbdb")
    build_fresh(path, graph, vecs, {"embedding_model": "fake" if vectors else "", "stats": stats})
    return path, stats


def texts(r):
    return [e["text"] for e in r["evidence"]]


def piece(r, word):
    return next((e for e in r["evidence"] if word in e["text"]), None)


def main():
    tmp = tempfile.mkdtemp()
    cab = os.path.join(tmp, "facts")
    os.makedirs(cab)
    with open(os.path.join(cab, "games.json"), "w") as f:
        json.dump({"question": "what games do you play?", "typed_by_you": "minecraft and roblox",
                   "facts": [{"fact": "plays minecraft", "stasis": 0.8, "mentions": 6, "days": 9}]}, f)
    with open(os.path.join(cab, "_unsure.json"), "w") as f:
        json.dump({"facts": [{"fact": "secret thing", "stasis": 0.9}]}, f)

    print("\npatterns (phase 3)")
    check("slot: my main camera is the a7iii", find_slot(norm_text("my main camera is the a7iii")) == ("camera", "a7iii", "single"))
    check("slot: switched my camera to", find_slot(norm_text("i switched my camera to the a7iv"))[:2] == ("camera", "a7iv"))
    check("slot: i got a new camera", find_slot(norm_text("i got a new camera lol"))[:2] == ("camera", "(new)"))
    check("slot: i play valorant (stacks)", find_slot(norm_text("i play valorant while cooking")) == ("play", "valorant", "multi"))
    check("typed link: shot_with", ("shot_with", ["coliseum", "game"], ["a7iv"]) in find_rels(norm_text("i shot the coliseum game with my a7iv")),
          find_rels(norm_text("i shot the coliseum game with my a7iv")))
    check("typed link: photos from", any(k == "from" and "photo" in a and "game" in b
                                         for k, a, b in find_rels(norm_text("my photos from the game are up"))))
    check("moment: im eating right now", is_moment("im eating right now"))
    check("lasting: i drink black coffee every morning", not is_moment("i drink black coffee every morning"))
    check("lasting: i love hiking", not is_moment("i love hiking"))

    print("\nbuild")
    path, stats = make(tmp, cab)
    check("graph file written", os.path.exists(path), os.listdir(tmp))
    check("SAID_LATER labels found (camera)", stats["said_later"] >= 1, stats)
    check("OPPOSITE_FEELING found (pineapple pizza, sushi)", stats["opposite"] == 2, stats)
    check("sessions found", stats["sessions"] >= 1, stats)
    check("viewer near you kept, far one dropped", stats["viewers"] == 2, stats)
    check("reply found (viewer1 asked, you answered)", stats["replies"] >= 1, stats)
    check("moments found", stats["moments"] >= 1, stats)
    check("cabinet facts read, _unsure skipped", stats["cabinet_facts"] == 2, stats)

    g = GraphMemory(path)
    check("GraphMemory ready", g.ready)
    all_text = [f["text"] for f in g.walker.facts] + [m["text"] for m in g.walker.msgs]
    check("private message never in graph", not any("therapist" in t for t in all_text))
    check("paste with my own name skipped as a fact", not any("application" in f["text"] for f in g.walker.facts))
    check("long paste skipped as a fact", not any("blah" in f["text"] for f in g.walker.facts))
    check("old camera fact still there (nothing deleted)", any("a7iii" in f["text"] for f in g.walker.facts))
    check("far-away viewer message dropped", not any("anyone seen" in m["text"] for m in g.walker.msgs))
    things = {t["id"] for t in g.walker.things}
    check("chat filler is never a Thing", not ({"cuz", "made", "fucking", "wtf", "now"} & things), things)
    matcha = next(f for f in g.walker.facts if "matcha" in f["text"])
    check("support counts repeats", matcha["support"] == 3 and matcha["days"] == 3, matcha)

    print("\nrouter")
    check("current", graph_router.plan("what camera do you use?")["type"] == "current")
    check("history", graph_router.plan("what camera did you use before?")["type"] == "history")
    check("yes/no", graph_router.plan("do you like sushi?")["type"] == "yes_no")
    check("related", graph_router.plan("what do you shoot the coliseum games with?")["type"] == "related")

    print("\nstacking (phase 1): nothing hidden, labels only")
    r = g.answer("what camera do you use?")
    new, old = piece(r, "a7iv"), piece(r, "a7iii")
    check("both cameras stacked", new is not None and old is not None, texts(r))
    check("a7iv labelled newest", new and any("(newest)" in l for l in new["labels"]), new and new["labels"])
    check("a7iv said later than the a7iii", new and old and any(f"said later than [{old['n']}]" in l for l in new["labels"]),
          new and new["labels"])

    r = g.answer("what camera did you use before?")
    check("history: oldest first", r["evidence"] and "a7iii" in r["evidence"][0]["text"], texts(r))

    r = g.answer("do you like sushi?")
    check("sushi: both feelings stacked", piece(r, "love sushi") and piece(r, "hate sushi"), texts(r))

    r = g.answer("do you like pineapple pizza?")
    hate = piece(r, "hate pineapple")
    check("pizza: opposite feeling labelled", hate and any("opposite feeling" in l for l in hate["labels"]),
          hate and hate["labels"])

    r = g.answer("do you drink coffee?")
    moment, habit = piece(r, "right now"), piece(r, "black coffee")
    check("coffee: moment + habit both stacked", moment and habit, texts(r))
    check("coffee: moment labelled moment, habit lasting",
          moment and habit and "moment" in moment["labels"] and "lasting" in habit["labels"])
    check("coffee: a moment never gets 'said later' over a habit",
          moment and not any("said later" in l for l in moment["labels"]), moment and moment["labels"])

    r = g.answer("do you still play valorant?")
    v = piece(r, "valorant")
    check("valorant: labelled said as past", v and "said as past" in v["labels"], v and v["labels"])

    r = g.answer("do you skydive?")
    check("unanswerable -> nothing, says what's missing", not r["evidence"] and "skydive" in r["reason"], r["reason"])

    r = g.answer("what games do you play?")
    check("cabinet topic is reachable", any(e["source"] != "chat" for e in r["evidence"]), texts(r))

    print("\nepisodes (phase 2): the chain question")
    q = "did viewer1 see the photos from the game i shot with my new camera?"
    r = g.answer(q)
    asked = next((e for e in r["evidence"] if e["kind"] == "viewer"), None)
    shot, photos = piece(r, "shot the coliseum"), piece(r, "photos from the game")
    check("viewer1 is found as a person", ("viewer1", True) in r["words"], r["words"])
    check("viewer1's question is stacked", asked and asked["who"] == "viewer1", texts(r))
    check("viewer2 (not asked about) never shows", not any(e.get("who") == "viewer2" for e in r["evidence"]))
    check("shot_with link shown", shot and any(l.startswith("shot_with") for l in shot["labels"]), shot and shot["labels"])
    check("photos fact says it answered viewer1", photos and any("answering viewer1" in l for l in photos["labels"]),
          photos and photos["labels"])
    check("viewer1's line says you replied", asked and any(l.startswith("you replied") for l in asked["labels"]),
          asked and asked["labels"])
    check("same session labelled", any("same session" in l for e in r["evidence"] for l in e["labels"]), texts(r))
    check("newest camera in the stack", piece(r, "a7iv") is not None, texts(r))

    print("\nfixes")
    check("'morning' is a Thing again", "morning" in {t["id"] for t in g.walker.things})
    check("no typed link from 'took a taxi with my momma'",
          not any("taxi" in g.walker.facts[g.walker.at["Fact"][r["fact"]]]["text"] for r in g.walker.edges["REL"]))
    check("no 'at' link from 'went to take a nap'",
          not any("nap" in g.walker.facts[g.walker.at["Fact"][r["fact"]]]["text"] for r in g.walker.edges["REL"]))
    body = next(f for f in g.walker.facts if "body" in f["text"])
    check("'my body is...' is never a slot", body["slot"] == "", body)
    xd = next(f for f in g.walker.facts if "DYING" in f["text"])
    check("'XDDD IM DYING' said 3x is a reaction, never core", xd["reaction"] and not xd["core"], xd)
    opp = [(g.walker.facts[g.walker.at["Fact"][r["a"]]]["text"], g.walker.facts[g.walker.at["Fact"][r["b"]]]["text"])
           for r in g.walker.edges["OPPOSITE_FEELING"]]
    check("'plain yogurt' vs 'plain coffee' is not opposite", not any("yogurt" in a + b and "coffee" in a + b for a, b in opp), opp)
    later = [(g.walker.facts[g.walker.at["Fact"][r["a"]]]["text"]) for r in g.walker.edges["SAID_LATER"]]
    check("'u have us now' is not a 'said later'", not any("have us now" in t for t in later), later)
    check("private question -> nothing", not g.answer("what did your therapist say?")["evidence"])
    r = g.answer("what games do you play?")
    check("cabinet pieces count as proof", all(h["ok"] for h in r["hops"] if h["name"] == "proof"), r["hops"])

    print("\nhopscotch")
    r = g.answer("do you drink plain coffee when you break your fast?")
    path = r.get("path")
    check("a hop path is found", path is not None, r["hops"])
    check("the path covers coffee + fast", path and {"coffee", "fast"} <= set(path["covered"]), path)
    check("the path jumps through the same session", path and any(k == "same session" for _, k, _ in path["steps"]), path)
    check("path pieces come first in the stack", path and [n for n, _, _ in path["steps"]] == list(range(1, len(path["steps"]) + 1)), path)
    from core.colors import strip
    b = strip(g.block("do you drink plain coffee when you break your fast?"))   # your terminal adds colors
    check("block shows the hop line", " hop " in b and "—same session→" in b, b)
    r = g.answer("what camera do you use?")
    check("one-word question needs no hop", r.get("path") is None, r.get("path"))
    r = g.answer("did viewer1 see the photos from the game i shot with my new camera?")
    check("chain question gets a hop path too", r.get("path") is not None and len(r["path"]["covered"]) >= 3,
          r.get("path"))

    hs = g.walker.hop
    hs.want = {"drink", "morning"}
    check("hop bridge: 'coffee' (said with drink a lot) is allowed", hs.bridge_ok("coffee"))
    check("hop bridge: 'white' (black and white flashes) is not", not hs.bridge_ok("white"))
    later = [g.walker.facts[g.walker.at["Fact"][r["a"]]]["text"] for r in g.walker.edges["SAID_LATER"]]
    check("'a cop stopped me' is not a change", not any("cop stopped" in t for t in later), later)

    gn = GraphMemory(g.path, names=["winter", "agentwinter"])
    r = gn.answer("do you like sushi winter?")
    check("the bot's name is never a missing word", not any(w == "winter" for w, _ in r["words"]), r["words"])
    del gn

    print("\nchannels (phase 2 with your own data)")
    r = g.answer("what did you say in helgas chat about coffee?")
    check("'helgas' finds the helgascreator channel", ("in helgascreator", True) in r["words"], r["words"])
    check("only that channel's facts", r["evidence"] and all("helgascreator" in (e["session"] or "") for e in r["evidence"]),
          [(e["text"], e["session"]) for e in r["evidence"]])
    r = g.answer("what did you say in helgas chat about iced coffee?")
    iced = piece(r, "iced coffee")
    check("a line said in two chats shows the helga one", iced and "helgascreator" in (iced["session"] or ""),
          iced and iced["session"])

    print("\nblock")
    b = g.block("what camera do you use?")
    check("block has the graph marker + numbered pieces", "🕸️" in b and "[1]" in b and "[2]" in b, b)
    check("block shows hops", "✓ find things" in b and "✓ stack" in b, b)
    check("nothing block says what's missing", "skydive" in g.block("do you skydive?"))
    check("render never crashes", "nothing" in render(g.answer("asdfgh qwerty?")))
    check("evidence() returns the stack", len(g.evidence("what camera do you use?")) >= 2)

    print("\nrebuild")
    del g
    path2, stats2 = make(tmp, cab)
    check("rebuild replaces the graph cleanly", stats2 == stats and GraphMemory(path2).ready)
    check("no leftover .building folder", not os.path.exists(os.path.join(tmp, ".building")))

    print("\nwith vectors (meaning match on)")
    tmp2 = tempfile.mkdtemp()
    path3, stats3 = make(tmp2, cab, vectors=True)
    gv = GraphMemory(path3, embedder=FakeEmbedder(), model_name="fake")
    check("vectors loaded", gv.walker.vectors is not None)
    r = gv.answer("what camera do you use?")
    check("vectors: both cameras still stacked", piece(r, "a7iv") and piece(r, "a7iii"), texts(r))
    r = gv.answer("do you skydive?")
    check("vectors don't rescue nonsense", not r["evidence"], texts(r))
    del gv

    print("\nother results untouched")
    from adapters.conversation_adapter import ConversationAdapter
    from core.config import Config
    from transport import TransportResult

    class FakeTransport:
        searcher = None

        def answer(self, q, exclude=(), tone_source=None):
            return TransportResult("i use the a7iv", "algo", [1], {})

    class FakeStorage:
        def save_turn(self, *a, **k):
            pass

    cfg = Config()
    plain = ConversationAdapter(FakeStorage(), None, None, transport=FakeTransport(), config=cfg)
    withg = ConversationAdapter(FakeStorage(), None, None, transport=FakeTransport(), config=cfg,
                                graph=GraphMemory(path2))
    a = [x for x in plain.chat("what camera do you use?") if not x.startswith("\n\n⏱️")]
    b = [x for x in withg.chat("what camera do you use?") if not x.startswith("\n\n⏱️")]
    check("Winter's answer is identical with or without the graph", b[:len(a)] == a, (a, b))
    check("graph block is added after it", len(b) == len(a) + 1 and "🕸️" in b[-1], b)

    print(f"\n{len(PASSED)} passed, {len(FAILED)} failed")
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    main()
