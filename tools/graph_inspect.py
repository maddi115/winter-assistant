#!/usr/bin/env python
"""Look inside the graph: everything linked to a word, or overall stats.

  python tools/graph_inspect.py camera          # facts about "camera", what replaced what, related words
  python tools/graph_inspect.py --stats         # counts + the ★ core facts
  python tools/graph_inspect.py --changes       # every REPLACES / CONTRADICTS link
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.config import Config
from graph_memory.graph_block import day
from graph_memory.graph_store import GraphStore
from retrieval.gradient import stem

STATUS = lambda f: "still true" if f["valid_to"] == -1 else ("ended" if f["past"] else "replaced")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("word", nargs="?")
    ap.add_argument("--stats", action="store_true")
    ap.add_argument("--changes", action="store_true")
    args = ap.parse_args()

    config = Config.load()
    if not Path(config.graph_path).exists():
        sys.exit(f"no graph at {config.graph_path} - build it with: python tools/graph_build.py")
    g = GraphStore(config.graph_path, read_only=True)

    if args.stats or not (args.word or args.changes):
        print(f"\n🕸️  {config.graph_path}  {g.meta().get('built_at', '')}")
        for k, v in g.meta().get("stats", {}).items():
            print(f"   {k:<15} {v}")
        print("\n★ core facts (most central to you):")
        for f in g.rows("MATCH (f:Fact) WHERE f.core RETURN f.text AS text, f.support AS support, "
                        "f.salience AS s ORDER BY s DESC LIMIT 15"):
            print(f"   {f['s']:.2f}  {f['support']}x  {f['text']}")

    if args.changes:
        print("\n↻ REPLACES (newer -> older):")
        for r in g.rows("MATCH (n:Fact)-[r:REPLACES]->(o:Fact) RETURN n.text AS n, o.text AS o, r.reason AS why, "
                        "n.said_at AS t ORDER BY t DESC LIMIT 40"):
            print(f"   {day(r['t'])}  {r['n']}\n              ↳ replaced: {r['o']}   ({r['why']})")
        print("\n⚡ CONTRADICTS:")
        for r in g.rows("MATCH (n:Fact)-[r:CONTRADICTS]->(o:Fact) RETURN n.text AS n, o.text AS o "
                        "LIMIT 40"):
            print(f"   {r['n']}\n      vs {r['o']}")

    if args.word:
        w = stem(args.word.lower())
        facts = g.rows("MATCH (f:Fact)-[:ABOUT]->(t:Thing {id: $w}) RETURN f.id AS id, f.text AS text, "
                       "f.support AS support, f.said_at AS said_at, f.valid_to AS valid_to, f.past AS past, "
                       "f.salience AS s ORDER BY said_at", {"w": w})
        if not facts:
            sys.exit(f"\n'{w}' is not in the graph")
        print(f"\n🔎 {len(facts)} facts about '{w}':")
        for f in facts:
            print(f"   #{f['id']:<5} {day(f['said_at'])}  {f['support']}x  {STATUS(f):<10}  {f['text']}")
        rel = g.rows("MATCH (a:Thing {id: $w})-[r:RELATED]-(b:Thing) RETURN b.id AS b, r.weight AS weight "
                     "ORDER BY weight DESC LIMIT 12", {"w": w})
        print("\n🔗 said together with: " + ", ".join(f"{r['b']} ({int(r['weight'])})" for r in rel))
    print()


if __name__ == "__main__":
    main()
