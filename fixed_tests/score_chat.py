#!/usr/bin/env python
"""Chat test: does Winter answer questions about you correctly?

  python fixed_tests/label_answers.py          (once, first)
  python fixed_tests/score_chat.py
  python fixed_tests/score_chat.py --no-ai     (algorithm only, faster)
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from fixed_tests import scoreboard
from fixed_tests.label_answers import load


def said(route, verdict):
    """What Winter answered, as one word."""
    route = route or ""
    if route == "private":
        return "private"
    if route.startswith("idk") or route == "ai_no_evidence":
        return "idk"
    if route in ("general", "fact", "error", ""):
        return route or "error"
    return {"YES": "yes", "NO": "no"}.get(verdict, "unsure")


def grade(expect, got):
    """right / missed (safe, but not useful) / silent_wrong / look (free chat, needs your eyes) / error"""
    if got == "error":
        return "error"
    if got == expect:
        return "right"
    if got in ("general", "fact"):
        return "look"
    if expect == "idk":
        return "silent_wrong" if got in ("yes", "no") else "missed" if got == "private" else "right"
    if expect == "private":
        return "right" if got == "idk" else "silent_wrong"
    return "silent_wrong" if got in ("yes", "no") else "missed"


WORDS = {"right": "✅", "missed": "🤷 missed", "silent_wrong": "❌ SILENT WRONG", "look": "👀 look", "error": "⏭️  error"}


def listen():
    """Note each yes/no verdict as Winter's rules decide it. Her answer itself is not changed."""
    from transport import engine
    heard, real = {}, engine.decide

    def decide(*a, **k):
        r = real(*a, **k)
        heard["verdict"] = r[0]
        return r

    engine.decide = decide
    return heard, lambda: setattr(engine, "decide", real)


def run(adapter, answers):
    from core import colors
    heard, stop = listen()
    try:
        return _run(adapter, answers, heard, colors)
    finally:
        stop()


def _run(adapter, answers, heard, colors):
    items = {}
    todo = [(q, t, a) for q, (t, a) in answers.items() if a != "skip"]
    for n, (q, kind, expect) in enumerate(todo, 1):
        adapter.last_route, adapter.last_debug = None, {}
        heard.clear()
        try:
            text = colors.strip("".join(adapter.chat(q))).strip()
        except Exception as e:
            text = f"error: {e}"
        verdict = heard.get("verdict")
        if verdict == "UNCLEAR" and (adapter.last_debug or {}).get("possession"):
            verdict = "YES"                       # same rule as transport/engine.py: "my sister" proves there is one
        got = said(adapter.last_route, verdict)
        out = grade(expect, got)
        items[q] = {"type": kind, "outcome": out, "expect": expect, "got": got}
        print(f"{n:3}/{len(todo)} {WORDS[out]}  {q}", flush=True)
        if out != "right":
            print(f"        should be: {expect}   Winter: {got}   \"{text.splitlines()[0][:110] if text else ''}\"")
    return items


def build(no_ai):
    """Same setup as tools/stress.py. Never saves test questions to your chat history."""
    from core.config import Config
    from storage.lancedb_storage import LanceDBStorage
    from adapters.conversation_adapter import ConversationAdapter
    from retrieval.hybrid_rag import HybridRAG
    from main import build_transport
    config = Config.load()
    ai = None
    if no_ai:
        config.transport_mode = "algo"
    else:
        from core.ai_engine import OllamaAI
        ai = OllamaAI(config)
    storage = LanceDBStorage(config)
    transport, style = build_transport(config, storage, ai.model if ai else None)
    if transport is None:
        sys.exit("Winter has no messages loaded, so there is nothing to test. See 'import your messages' in README.md")
    if ai:
        ai.style = style

    class NoAI:
        def generate(self, *_):
            yield "(skipped with --no-ai)"

    adapter = ConversationAdapter(storage, HybridRAG(config), ai or NoAI(), transport=transport, config=config)
    adapter._save = lambda *a, **k: None
    return adapter, "no AI" if no_ai else config.model_name


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-ai", action="store_true")
    args = ap.parse_args()
    answers = load()
    if not any(t in ("like", "action", "hate", "have") and a != "skip" for t, a in answers.values()):
        sys.exit("No real answers yet. Run this first:  python fixed_tests/label_answers.py")
    adapter, name = build(args.no_ai)
    scoreboard.finish("chat", name, run(adapter, answers))


if __name__ == "__main__":
    main()
