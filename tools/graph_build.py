#!/usr/bin/env python
"""Build (or rebuild) Winter's graph memory from your evidence + localjev's cabinet.

  python tools/graph_build.py               # uses the vectors already in your evidence table
  python tools/graph_build.py --no-embed    # words only (no vectors, faster, less smart)

READS ONLY: your LanceDB 'evidence' table (your messages + viewers' messages near yours, for sessions
and replies) and the cabinet drawers. Nothing there is changed.
WRITES: graph_db/winter.lbdb (+ graph_fact_vectors.npy, graph_meta.json). Rebuilding replaces
only those generated files, and only after the new graph is fully built.
"""
import argparse
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.config import Config


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-embed", action="store_true", help="skip vectors (words only)")
    ap.add_argument("--out", help="graph file (default: config graph_path)")
    ap.add_argument("--cabinet", help="cabinet folder (default: config cabinet_path, '' to skip)")
    args = ap.parse_args()

    config = Config.load()
    out = args.out or config.graph_path
    cabinet = config.cabinet_path if args.cabinet is None else args.cabinet
    t0 = time.time()

    from storage.evidence_store import EvidenceStore
    store = EvidenceStore(config)
    if not store.ready:
        sys.exit("No evidence yet. Import first: python tools/import_chats.py <your_chats.csv> --source twitch")
    print(f"📥 {len(store.rows)} of your messages (private topics already removed)")
    from storage.evidence_store import TABLE
    cols = ["id", "text", "author", "is_owner", "date", "ts", "channel"]
    table = store.db.open_table(TABLE).to_arrow()
    everyone = table.select([c for c in cols if c in table.column_names]).to_pylist()
    print(f"📥 {len(everyone)} messages in the table (everyone) - viewers' lines near yours become episodes")

    msg_vec, embedder = {}, None
    if not args.no_embed:
        msg_vec = {int(r["id"]): store.vectors[i] for i, r in enumerate(store.rows)}
        try:
            from core.embedder import get_embedder
            embedder = get_embedder(config)          # only for cabinet facts + questions
        except Exception as e:
            print(f"⚠️  Embedder not loaded ({e}) - cabinet facts get no vectors")

    from graph_memory.graph_links import build
    from graph_memory.graph_store import build_fresh
    graph, vecs, stats = build(store.rows, msg_vec, cabinet, config.private_topics, embedder,
                               config.persona_name, config.graph_later_sim, config.graph_merge_sim,
                               config.graph_core_min, own_names=[config.persona_name] + list(config.owner_handles),
                               all_rows=everyone, gap_min=config.graph_session_gap_min,
                               context_sec=config.graph_context_sec, reply_sec=config.graph_reply_sec)
    meta = {"embedding_model": "" if args.no_embed else config.embedding_model,
            "built_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "stats": stats}
    build_fresh(out, graph, vecs, meta)

    print(f"\n🕸️  Graph built in {time.time() - t0:.1f}s -> {out}")
    for k, v in stats.items():
        print(f"   {k:<15} {v}")
    print("\nTry it:   python graph_memory/graph_block.py \"what camera do you use?\"")
    print("Compare:  python tools/graph_compare.py --file tests/graph_questions.txt --no-ai\n")


if __name__ == "__main__":
    main()
