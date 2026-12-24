#!/usr/bin/env python
"""Gives every message and note an address, and gets the brain ready. Run it again any time something changes.

  WINTER_ALLOW_DOWNLOAD=1 python test_stack/setup_brain.py --messages PATH/chat_messages.csv
  python test_stack/setup_brain.py --notes PATH/to/one/folder
  python test_stack/setup_brain.py                              -> refresh the same files as last time

Winter's databases and your files are only READ. Everything new goes in test_stack/brain_data/, which git ignores.
"""
import argparse
import json
import math
import os
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import numpy as np

from test_stack.brain import DATA, amygdala, notes
from test_stack.brain.callosum import AddressBook, csv_records, fingerprint
from test_stack.brain.hippocampus import moment_text, save_keys
from test_stack.progress import Bar

STAGES = ["messages", "notes", "links", "moments", "check"]


def embed(embedder, texts, tell):
    out = []
    for i in range(0, len(texts), 256):
        tell(f"{i}/{len(texts)}")
        out.append(embedder.encode_docs(texts[i:i + 256]))
    return np.vstack(out).astype(np.float32) if out else np.zeros((0, embedder.dim), dtype=np.float32)


def do_messages(book, store, files, tell):
    known = 0
    for f in files:
        tell(Path(f).name)
        header = next(csv_records(f), ([],))[0]
        columns = book.columns(header)
        if not columns[0]:
            raise SystemExit(f"❌ {f} has no message column I recognise")
        known += book.add_messages(f, store.rows, columns)
    have = set(book.by_message())
    book.add_unknown([r for r in store.rows if int(r["id"]) not in have])
    return known


def do_notes(book, embedder, config, paths, folder, tell):
    """Cut, check, address and embed the notes. Returns (pieces, how many were left out as private)."""
    import lancedb
    rows, left_out = [], 0
    for f in notes.find_files(paths):
        good = []
        for p in notes.pieces(notes.read_lines(f)):
            everything = f"{f.stem} {p['heading']} {p['text']}"
            if amygdala.private(everything, config.private_topics) or amygdala.secret(everything):
                left_out += 1
            else:
                good.append(p)
        addrs = book.write(book.file_no(f, "notes"), [(fingerprint(p["text"]), None, p["first"], p["last"]) for p in good])
        rows += [{"addr": a, "text": p["text"], "heading": p["heading"], "file": str(f), "secs": int(f.stat().st_mtime),
                  "search": notes.search_text(p, f)} for a, p in zip(addrs, good)]
    db = lancedb.connect(str(folder / "notes_db"))
    if rows:
        vecs = embed(embedder, [r["search"] for r in rows], tell)
        table = [{k: v for k, v in r.items() if k != "search"} | {"vector": v.tolist()} for r, v in zip(rows, vecs)]
        db.create_table("notes", data=table, mode="overwrite")
    return rows, left_out


def do_links(book, store, note_rows):
    """A note and a message are linked when they share 2 or more rare words. Rules only."""
    from retrieval.gradient import content_terms
    addr = book.by_message()
    texts = [(addr.get(int(r["id"])), r["text"]) for r in store.rows] + [(n["addr"], n["text"]) for n in note_rows]
    words = [(a, set(content_terms(t))) for a, t in texts if a]
    df = Counter(w for _, ws in words for w in ws)
    limit = max(5, len(words) // 100)                         # rare = in under 1 of 100 memories
    where = {}
    for a, ws in words[:len(words) - len(note_rows)]:
        for w in ws:
            if 1 < df[w] <= limit:
                where.setdefault(w, []).append(a)
    links = []
    for a, ws in words[len(words) - len(note_rows):]:
        shared = {}
        for w in ws:
            for m in where.get(w, []):
                shared.setdefault(m, []).append(w)
        best = sorted(((sum(math.log(len(words) / df[w]) for w in s), m, s) for m, s in shared.items() if len(s) >= 2),
                      key=lambda x: (-x[0], x[1]))[:5]
        links += [(a, m, " + ".join(sorted(s, key=lambda w: df[w])[:2])) for _, m, s in best]
    book.set_links(links)
    return len(links)


def do_moments(store, embedder, folder, model, tell):
    """One more vector per message, made from it AND the messages right around it."""
    texts = [moment_text(store, i) for i in range(len(store.rows))]
    changed = [i for i, x in enumerate(texts) if x != store.rows[i]["text"]]
    vecs = np.array(store.vectors, dtype=np.float32, copy=True)
    if changed:
        vecs[changed] = embed(embedder, [texts[i] for i in changed], tell)
    save_keys(folder, vecs, store, model)
    return len(changed)


def setup(config, store, embedder, messages=None, note_paths=None, folder=DATA, live=None):
    book = AddressBook(folder / "addresses.db")
    messages = [str(Path(p).expanduser().resolve()) for p in messages] if messages else json.loads(book.get("messages", "[]"))
    note_paths = [str(Path(p).expanduser().resolve()) for p in note_paths] if note_paths else json.loads(book.get("notes", "[]"))
    for p in messages:
        if not Path(p).exists():
            raise SystemExit(f"❌ Not found: {p}")
    with Bar(STAGES, live=live, note_room=22) as bar:
        bar.stage("messages")
        known = do_messages(book, store, messages, lambda s: bar.stage("messages", s))
        bar.stage("notes")
        rows, left_out = (do_notes(book, embedder, config, note_paths, folder, lambda s: bar.stage("notes", s))
                          if note_paths else ([], 0))
        bar.stage("links")
        links = do_links(book, store, rows) if rows else 0
        moments = do_moments(store, embedder, folder, config.embedding_model, lambda s: bar.stage("moments", s))
        bar.stage("check", "opening every address")
        right, total, bad = book.verify()
        book.set("messages", json.dumps(messages))
        book.set("notes", json.dumps(note_paths))
        bar.finish("done", ok=not bad)
    return {"known": known, "all": len(store.rows), "notes": len(rows), "left_out": left_out, "links": links,
            "moments": moments, "right": right, "total": total, "bad": bad}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--messages", nargs="+", help="the chat file(s) you imported into Winter")
    ap.add_argument("--notes", nargs="+", help="folders or files with your .txt / .md notes")
    args = ap.parse_args()
    args.messages = [os.path.abspath(os.path.expanduser(p)) for p in args.messages or []]
    args.notes = [os.path.abspath(os.path.expanduser(p)) for p in args.notes or []]
    os.chdir(ROOT)

    from core.config import Config
    from core.embedder import get_embedder
    from storage.evidence_store import EvidenceStore
    from tools.reembed import pooling_mode
    config = Config.load()
    store = EvidenceStore(config)
    if not store.ready:
        sys.exit("❌ Winter has no messages loaded yet. See 'import your messages' in README.md")
    embedder = get_embedder(config)
    if "qwen3" in config.embedding_model.lower() and pooling_mode(embedder) not in ("lasttoken", None):
        sys.exit("❌ The embedding model loaded the wrong way (mean pooling). Run this once, then try again:\n"
                 "   WINTER_ALLOW_DOWNLOAD=1 python tools/reembed.py --dry-run")
    print(f"\n{len(store.rows)} messages in Winter (private topics already left out)\n")
    r = setup(config, store, embedder, args.messages, args.notes)
    print(f"\n📍 {r['known']} of {r['all']} messages have an address with a file and line")
    if r["known"] < r["all"]:
        print(f"   {r['all'] - r['known']} have an address but no file (0x00). Add their file with --messages")
    if r["notes"] or r["left_out"]:
        print(f"📝 {r['notes']} note pieces · {r['left_out']} left out because they looked private · {r['links']} links to messages")
    print(f"🧵 {r['moments']} messages can now be found by the moment around them")
    print(f"{'✅' if not r['bad'] else '❌'} Address test: {r['right']} of {r['total']} open the right words")
    if r["bad"]:
        print(f"   wrong: {', '.join(r['bad'][:5])}")

    print("\n🔎 Loading the reranker (about 1.2 GB the first time)...")
    try:
        from test_stack.brain.prefrontal import Reranker
        s = Reranker().scores("what do you drink?", ["i drink water every day", "the stream was laggy last night"])
        print(f"✅ Reranker works (good match {s[0]:.2f}, bad match {s[1]:.2f})" if s[0] > s[1] + 0.2 else
              f"⚠️  Reranker loaded, but its scores look wrong ({s[0]:.2f} and {s[1]:.2f}). Tell Claude.")
    except Exception as e:
        print(f"⚠️  No reranker: {str(e).splitlines()[0][:120]}")
        print("   The brain still works without it. To download it, put WINTER_ALLOW_DOWNLOAD=1 in front of this command.")


if __name__ == "__main__":
    main()
