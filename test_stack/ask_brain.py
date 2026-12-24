#!/usr/bin/env python
"""Ask the brain one thing, without the chat screen.

  python test_stack/ask_brain.py "what did you say about coffee?"
  python test_stack/ask_brain.py read 0x01:1A2F
  python test_stack/ask_brain.py --no-ai "what games do you play?"
"""
import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def load(ai=True, config=None):
    """The brain with Winter's real messages, graph and models."""
    os.chdir(ROOT)
    from core.config import Config
    from core.embedder import get_embedder
    from storage.evidence_store import EvidenceStore
    from test_stack.brain.brainstem import Brain
    config = config or Config.load()
    store = EvidenceStore(config)
    embedder, walker, llm = get_embedder(config), None, None
    try:
        from graph_memory.graph_block import GraphMemory
        walker = GraphMemory.from_config(config, embedder).walker
    except Exception as e:
        print(f"⚠️  No graph: {e}")
    if ai:
        from core.llm_ollama import OllamaLLM
        try:
            llm = OllamaLLM(config.model_name, num_ctx=config.num_ctx, think=config.think, timeout=config.llm_timeout)
        except Exception:
            print("   Going on without the LLM.")
    brain = Brain(config, store, embedder, walker, llm)
    if not brain.ready:
        sys.exit("No addresses yet. Run this first:\n"
                 "  WINTER_ALLOW_DOWNLOAD=1 python test_stack/setup_brain.py --messages PATH/chat_messages.csv")
    return brain


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("words", nargs="+")
    ap.add_argument("--no-ai", action="store_true")
    args = ap.parse_args()
    text = " ".join(args.words)
    from test_stack.brain.brainstem import STAGES
    from test_stack.brain.callosum import parse
    from test_stack.progress import Bar
    brain = load(ai=not args.no_ai and not parse(text))
    print(f"🧠 {brain.status()}\n")
    if parse(text):
        print(brain.read(text))
        return
    with Bar(STAGES, note_room=20) as bar:
        t = brain.think(text, bar=bar)
        bar.finish(f"{t.path or 'stopped'} path")
    print(brain.block(t))


if __name__ == "__main__":
    main()
