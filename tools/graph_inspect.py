#!/usr/bin/env python
"""Look inside the graph.

  python tools/graph_inspect.py camera          # facts about "camera", its slot values over time, typed links
  python tools/graph_inspect.py --stats         # counts + the ★ core facts
  python tools/graph_inspect.py --changes       # every SAID_LATER / OPPOSITE_FEELING label
  python tools/graph_inspect.py --slots         # every slot and its values over time
  python tools/graph_inspect.py --links         # typed links (shot_with / from / used_for / at)
  python tools/graph_inspect.py --viewer viewer1   # what a viewer said near you + your replies
"""
import argparse
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.config import Config
from graph_memory.graph_block import day, session_name
from graph_memory.graph_store import GraphStore
from retrieval.gradient import stem


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("word", nargs="?")
    ap.add_argument("--stats", action="store_true")
    ap.add_argument("--changes", action="store_true")
    ap.add_argument("--slots", action="store_true")
    ap.add_argument("--links", action="store_true")
    ap.add_argument("--viewer")
    args = ap.parse_args()

    config = Config.load()
    if not Path(config.graph_path).exists():
        sys.exit(f"no graph at {config.graph_path} - build it with: python tools/graph_build.py")
    g = GraphStore(config.graph_path, read_only=True)

    if args.stats or not (args.word or args.changes or args.slots or args.links or args.viewer):
        print(f"\n🕸️  {config.graph_path}  {g.meta().get('built_at', '')}")
        for k, v in g.meta().get("stats", {}).items():
            print(f"   {k:<15} {v}")
        print("\n★ core facts (most central to you):")
        for f in g.rows("MATCH (f:Fact) WHERE f.core RETURN f.text AS text, f.support AS support, "
                        "f.salience AS s ORDER BY s DESC LIMIT 15"):
            print(f"   {f['s']:.2f}  {f['support']}x  {f['text']}")

    if args.changes:
        print("\n↻ SAID_LATER (newer -> older, both kept):")
        for r in g.rows("MATCH (n:Fact)-[r:SAID_LATER]->(o:Fact) RETURN n.text AS n, o.text AS o, r.reason AS why, "
                        "n.said_at AS t ORDER BY t DESC LIMIT 40"):
            print(f"   {day(r['t'])}  {r['n']}\n              ↳ earlier: {r['o']}   ({r['why']})")
        print("\n⚡ OPPOSITE_FEELING:")
        for r in g.rows("MATCH (n:Fact)-[r:OPPOSITE_FEELING]->(o:Fact) RETURN n.text AS n, o.text AS o, "
                        "r.reason AS why LIMIT 40"):
            print(f"   {r['n']}\n      vs {r['o']}   ({r['why']})")

    if args.slots:
        rows = g.rows("MATCH (f:Fact) WHERE f.slot <> '' RETURN f.slot AS slot, f.value AS value, f.slot_kind AS k, "
                      "f.said_at AS t ORDER BY slot, t")
        by = defaultdict(list)
        for r in rows:
            by[(r["slot"], r["k"])].append(r)
        print(f"\n🎛️  {len(by)} slots:")
        for (slot, kind), vals in sorted(by.items(), key=lambda kv: -len(kv[1])):
            seq = " → ".join(f"{v['value']} ({day(v['t'])})" for v in vals[:8])
            print(f"   {slot:<12} {kind:<6} {seq}")

    if args.links:
        print("\n🔗 typed links:")
        for r in g.rows("MATCH (a:Thing)-[r:REL]->(b:Thing) MATCH (f:Fact {id: r.fact}) "
                        "RETURN r.kind AS kind, a.id AS a, b.id AS b, f.text AS text, r.said_at AS t "
                        "ORDER BY t DESC LIMIT 60"):
            print(f"   {r['kind']:<9} {r['a']} → {r['b']:<15} {day(r['t'])}  \"{r['text']}\"")

    if args.viewer:
        who = args.viewer.lower().lstrip("@")
        rows = g.rows("MATCH (m:Message)-[:SAID_BY]->(p:Person {id: $w}) OPTIONAL MATCH (m)-[:IN_SESSION]->(s:Session) "
                      "RETURN m.id AS id, m.text AS text, m.said_at AS t, s.id AS sid ORDER BY t DESC LIMIT 30",
                      {"w": who})
        if not rows:
            sys.exit(f"\n'{who}' has no messages near yours in the graph")
        print(f"\n👤 {who}: {len(rows)} recent messages near yours")
        for r in rows:
            rep = g.rows("MATCH (mine:Message)-[:REPLIED_TO]->(v:Message {id: $id}) RETURN mine.text AS text",
                         {"id": int(r["id"])})
            print(f"   {day(r['t'])}  {session_name(r['sid']):<30}  {r['text']}")
            for x in rep:
                print(f"              ↳ you replied: {x['text']}")

    if args.word:
        w = stem(args.word.lower())
        facts = g.rows("MATCH (f:Fact)-[:ABOUT]->(t:Thing {id: $w}) RETURN f.id AS id, f.text AS text, "
                       "f.support AS support, f.said_at AS said_at, f.lasting AS lasting, f.slot AS slot, "
                       "f.value AS value ORDER BY said_at", {"w": w})
        if not facts:
            sys.exit(f"\n'{w}' is not in the graph")
        print(f"\n🔎 {len(facts)} facts about '{w}':")
        for f in facts:
            tag = f"{f['slot']}={f['value']}" if f["slot"] else ""
            print(f"   #{f['id']:<5} {day(f['said_at'])}  {f['support']}x  {'lasting' if f['lasting'] else 'moment':<7} "
                  f"{tag:<18} {f['text']}")
        rel = g.rows("MATCH (a:Thing {id: $w})-[r:RELATED]-(b:Thing) RETURN b.id AS b, r.weight AS weight "
                     "ORDER BY weight DESC LIMIT 12", {"w": w})
        print("\n🔗 said together with: " + ", ".join(f"{r['b']} ({int(r['weight'])})" for r in rel))
        typed = g.rows("MATCH (a:Thing)-[r:REL]-(b:Thing) WHERE a.id = $w RETURN r.kind AS kind, b.id AS b LIMIT 12",
                       {"w": w})
        if typed:
            print("🔗 typed: " + ", ".join(f"{r['kind']} {r['b']}" for r in typed))
    print()


if __name__ == "__main__":
    main()
