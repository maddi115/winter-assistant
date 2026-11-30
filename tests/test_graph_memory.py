#!/usr/bin/env python
"""Offline tests for graph memory (Winter's 5th result).

No Ollama, no embedding download, no real data: builds a small fake graph in a temp folder.
Run from the winter-assistant folder:   python tests/test_graph_memory.py
"""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import json

from graph_memory import graph_router
from graph_memory.graph_block import GraphMemory, render
from graph_memory.graph_links import build
from graph_memory.graph_store import build_fresh

PASSED, FAILED = [], []


def check(name, cond, info=""):
    (PASSED if cond else FAILED).append(name)
    print(("  ✅ " if cond else "  ❌ ") + name + ("" if cond else f"   -> {info}"))


def msg(i, text, day, channel="twitch"):
    return {"id": i, "text": text, "ts": f"2026-{day}T20:00:00", "date": f"2026-{day}", "channel": channel}


ROWS = [
    msg(1, "my main camera is the a7iii", "10-03"),
    msg(2, "the a7iii is my main camera fr", "10-10"),
    msg(3, "i switched my camera to the a7iv for the coliseum games", "11-20"),
    msg(4, "i love sushi", "09-01"),
    msg(5, "i hate sushi now ngl", "11-01"),
    msg(6, "i love pineapple pizza", "11-02"),
    msg(7, "i hate pineapple pizza", "11-03"),
    msg(8, "i used to play valorant every night", "08-15"),
    msg(9, "do you like tacos?", "11-04"),                       # a question: never a fact
    msg(10, "my therapist said to rest", "11-05"),               # private: never a fact
    msg(11, "i shoot photos at the coliseum games", "11-21"),
    msg(12, "viewer1 is so funny", "11-22"),                     # not about me: never a fact
    msg(13, "i drink matcha every morning", "11-01"),
    msg(14, "i drink matcha every morning lol", "11-08"),
    msg(15, "i drink matcha every morning", "11-15"),
    # noise from real chats: none of these may become facts or links
    msg(16, "good morning viewer1 we got your application and will call you", "11-16"),  # pasted, says my name
    msg(17, "we " + "blah " * 45, "11-17"),                                               # a long paste
    msg(18, "my daddy made chicken wings", "06-01"),
    msg(19, "cuz if i do pig out now its mostly home made foods", "09-03"),           # "now" far from anything shared
    msg(20, "i fucking love this guy already wtf", "07-01"),
    msg(21, "eww wtf dont do that", "07-02"),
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
    msg_vec = {r["id"]: emb._vec(r["text"]) for r in ROWS} if vectors else None
    # the fake embedder only counts shared words, so it scores paraphrases lower than Qwen3 does
    graph, vecs, stats = build(ROWS, msg_vec, cabinet_path=cabinet, private_topics=PRIVATE, embedder=emb,
                               persona="viewer1", own_names=["viewer1"], replace_sim=0.3 if vectors else 0.5)
    path = os.path.join(tmp, "winter.lbdb")
    build_fresh(path, graph, vecs, {"embedding_model": "fake" if vectors else "", "stats": stats})
    return path, stats


def main():
    tmp = tempfile.mkdtemp()
    cab = os.path.join(tmp, "facts")
    os.makedirs(cab)
    with open(os.path.join(cab, "games.json"), "w") as f:
        json.dump({"question": "what games do you play?", "typed_by_you": "minecraft and roblox",
                   "facts": [{"fact": "plays minecraft", "stasis": 0.8, "mentions": 6, "days": 9}]}, f)
    with open(os.path.join(cab, "_unsure.json"), "w") as f:
        json.dump({"facts": [{"fact": "secret thing", "stasis": 0.9}]}, f)

    print("\nbuild")
    path, stats = make(tmp, cab)
    check("graph file written", os.path.exists(path), os.listdir(tmp))
    check("questions / private / not-about-me / pastes are skipped", stats["messages_used"] == 15, stats)
    check("REPLACES found (camera, sushi)", stats["replaces"] == 2, stats)
    check("CONTRADICTS found (pineapple pizza)", stats["contradicts"] == 1, stats)
    check("cabinet facts read, _unsure skipped", stats["cabinet_facts"] == 2, stats)

    g = GraphMemory(path)
    check("GraphMemory ready", g.ready)
    texts = [f["text"] for f in g.walker.facts]
    check("private message never in graph", not any("therapist" in t for t in texts))
    check("same thing said twice = one fact", sum("a7iii" in t for t in texts) == 1, texts)
    check("message with my own name (a paste) skipped", not any("application" in t for t in texts))
    check("long paste skipped", not any("blah" in t for t in texts))
    things = {t["id"] for t in g.walker.things}
    check("chat filler is never a Thing", not ({"cuz", "made", "fucking", "wtf"} & things), things)
    matcha = next(f for f in g.walker.facts if "matcha" in f["text"])
    check("support counts repeats", matcha["support"] == 3, matcha)

    print("\nrouter")
    check("current", graph_router.plan("what camera do you use?")["type"] == "current")
    check("history", graph_router.plan("what camera did you use before?")["type"] == "history")
    check("yes/no", graph_router.plan("do you like sushi?")["type"] == "yes_no")
    check("related", graph_router.plan("what do you shoot the coliseum games with?")["type"] == "related")

    print("\nwalks")
    r = g.answer("what camera do you use?")
    check("latest camera wins", r["fact"] and "a7iv" in r["fact"]["text"], r.get("fact"))
    check("old camera shown as replaced", any("a7iii" in o["text"] for o in r["older"]), r["older"])
    check("camera verdict ok or weak", r["verdict"] in ("ok", "weak"), r["verdict"])

    r = g.answer("what camera did you use before?")
    check("history -> old camera", r["fact"] and "a7iii" in r["fact"]["text"], r.get("fact"))

    r = g.answer("do you like sushi?")
    check("changed mind: hate sushi now", r["fact"] and "hate sushi" in r["fact"]["text"], r.get("fact"))

    r = g.answer("do you like pineapple pizza?")
    check("conflict flagged", r["verdict"] == "conflict", (r["verdict"], r["reason"]))

    r = g.answer("do you like camera bags?")
    check("decoy: camera bags is not ok", r["verdict"] in ("weak", "idk"), (r["verdict"], r["reason"]))

    r = g.answer("do you skydive?")
    check("unanswerable -> idk", r["verdict"] == "idk" and "skydive" in r["reason"], (r["verdict"], r["reason"]))

    r = g.answer("do you still play valorant?")
    check("past fact -> past", r["verdict"] == "past", (r["verdict"], r.get("fact")))

    r = g.answer("what do you shoot the coliseum games with?")
    check("related: links coliseum + game", r["fact"] and "coliseum" in r["fact"]["text"], r.get("fact"))

    r = g.answer("what games do you play?")
    check("cabinet topic is reachable", r["fact"] is not None, r)

    r = g.answer("do you drink matcha?")
    check("well-supported fact -> ok", r["verdict"] == "ok", (r["verdict"], r["reason"]))

    print("\nblock")
    b = g.block("what camera do you use?")
    check("block has the graph marker", "🕸️" in b and "graph ·" in b, b)
    check("block shows hops", "✓ find things" in b, b)
    check("idk block says what's missing", "skydive" in g.block("do you skydive?"))
    check("render never crashes on idk", "idk" in render(g.answer("asdfgh qwerty?")))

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
    check("REPLACES still found with vectors", stats3["replaces"] == 2, stats3)
    r = gv.answer("what camera do you use?")
    check("vectors don't hijack: latest camera wins", r["fact"] and "a7iv" in r["fact"]["text"], r.get("fact"))
    r = gv.answer("do you skydive?")
    check("vectors don't rescue nonsense: idk", r["verdict"] == "idk", (r["verdict"], r.get("fact")))
    r = gv.answer("are you still into valorant?")
    check("vectors: past fact", r["verdict"] == "past", (r["verdict"], r.get("fact")))
    del gv

    print("\nadapter")
    from adapters.conversation_adapter import ConversationAdapter
    from core.config import Config
    from transport import TransportResult

    class FakeTransport:
        searcher = None
        def answer(self, q, exclude=(), tone_source=None):
            return TransportResult("i use the a7iv", "algo", [1], {})

    class FakeStorage:
        def save_turn(self, *a, **k): pass

    cfg = Config()
    ad = ConversationAdapter(FakeStorage(), None, None, transport=FakeTransport(), config=cfg,
                             graph=GraphMemory(path2))
    out = "".join(ad.chat("what camera do you use?"))
    check("graph block shows under Winter's answer", "i use the a7iv" in out and "🕸️" in out, out)

    print(f"\n{len(PASSED)} passed, {len(FAILED)} failed")
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    main()
