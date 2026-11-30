#!/usr/bin/env python
"""Ask questions and see EVERY result together: Winter's answer, the cabinet block, the graph block.

  python tools/graph_compare.py "what camera do you use?" "do you like sushi?"
  python tools/graph_compare.py --file tests/graph_questions.txt            # lines starting with # are skipped
  python tools/graph_compare.py --file tests/graph_questions.txt --no-ai    # algorithm only, no Ollama
  python tools/graph_compare.py --file tests/graph_questions.txt --out graph_compare_results.txt

Nothing is saved to your chat history. Ends with a table: Winter's route vs the graph's verdict.
"""
import argparse
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.config import Config
from core import colors


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("questions", nargs="*")
    ap.add_argument("--file")
    ap.add_argument("--no-ai", action="store_true", help="transport_mode=algo, skip Ollama")
    ap.add_argument("--out", help="also write a plain-text copy here")
    args = ap.parse_args()

    qs = list(args.questions)
    if args.file:
        qs += [l.strip() for l in Path(args.file).read_text().splitlines()
               if l.strip() and not l.strip().startswith("#")]
    if not qs:
        sys.exit("Give questions as arguments or --file tests/graph_questions.txt")

    config = Config.load()
    if args.no_ai:
        config.transport_mode = "algo"
        config.idk_mode = "template"

    from storage.lancedb_storage import LanceDBStorage
    from adapters.conversation_adapter import ConversationAdapter
    from retrieval.hybrid_rag import HybridRAG
    from main import build_transport, build_cabinet, build_graph

    storage = LanceDBStorage(config)
    ai = llm = None
    if not args.no_ai:
        from core.ai_engine import OllamaAI
        ai = OllamaAI(config)
        llm = ai.model
    transport, style = build_transport(config, storage, llm)
    if ai:
        ai.style = style
    cabinet = build_cabinet(config, transport)
    graph = build_graph(config, transport)
    if graph is None:
        sys.exit("No graph yet - build it with: python tools/graph_build.py")

    class NoAI:
        def generate(self, *_):
            yield "(general chat - skipped with --no-ai)"

    adapter = ConversationAdapter(storage, HybridRAG(config), ai or NoAI(), transport=transport, config=config,
                                  cabinet=cabinet, graph=graph)
    adapter._save = lambda *a, **k: None       # don't save test questions into your real chat history

    plain, table = [], []
    verdicts = Counter()
    for q in qs:
        shown = "".join(adapter.chat(q)).split("\n\n⏱️")[0]
        g = graph.answer(q)
        ev = g.get("evidence", [])
        verdicts["found" if ev else "nothing"] += 1
        table.append((q, adapter.last_route or "-", "yes" if "🗄️" in shown else "-",
                      (f"{len(ev)}" + (f"+hop{len(g['path']['steps']) - 1}" if g.get("path") else "")) if ev else "nothing",
                      ev[0]["text"] if ev else g.get("reason", "")))
        block = f"\n{'─' * 70}\n❓ {q}\n🤖 {shown}"
        print(block)
        plain.append(colors.strip(block))

    w = max(len(t[0]) for t in table)
    lines = ["", "=" * 70, f"{'question':<{min(w, 45)}}  winter route   cabinet  graph       graph [1]", "-" * 70]
    for q, route, cab, verdict, said in table:
        lines.append(f"{q[:45]:<{min(w, 45)}}  {route:<13}  {cab:<7}  {verdict:<10}  {said[:50]}")
    lines.append("-" * 70)
    lines.append("graph: " + ", ".join(f"{k} {v}" for k, v in verdicts.most_common()))
    print("\n".join(lines) + "\n")
    plain += lines
    if args.out:
        Path(args.out).write_text("\n".join(plain) + "\n")
        print(f"📝 wrote {args.out}\n")


if __name__ == "__main__":
    main()
