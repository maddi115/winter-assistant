#!/usr/bin/env python
"""See each part of Winter's search BY ITSELF, step by step, for any question.

  python tools/search_parts.py "do you like coffee?"
  python tools/search_parts.py "do you like coffee?" --k 8      # show more hits per search

  1. embeddings       the question as a vector (Qwen3)          core/embedder.py
  2. vector search    your messages closest in MEANING          storage/evidence_store.py
  3. gradient search  your messages with the question's RARE words, radiating from the rarest one
                                                                  retrieval/gradient.py
  4. merge + rerank   both lists fused by rank, then 0.6 meaning + 0.4 keywords
                                                                  retrieval/evidence_search.py
  5. stasis gate      do the top 5 agree (stability) and fit the question (confidence)?
                                                                  retrieval/stasis.py

Read only: nothing is saved, no AI is called.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.config import Config
from core import colors


def cut(text: str, n: int = 90) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= n else text[:n - 3] + "..."


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("question")
    ap.add_argument("--k", type=int, default=5, help="hits to show per search")
    args = ap.parse_args()
    q, k = args.question, args.k

    config = Config.load()
    from core.embedder import get_embedder
    from storage.evidence_store import EvidenceStore
    from retrieval.evidence_search import EvidenceSearch
    from retrieval.gradient import content_terms
    from retrieval.stasis import gate, autotune
    import numpy as np

    store = EvidenceStore(config)
    if not store.ready:
        sys.exit("No evidence yet. Import first: python tools/import_chats.py <your_chats.csv> --source twitch")
    emb = get_embedder(config)
    search = EvidenceSearch(store, emb, k=config.evidence_k)

    print(f"\n❓ {q}\n")

    # 1. embeddings
    qvec = emb.encode_query(q)
    print(colors.dim("1. EMBEDDINGS") + f"   question → {len(qvec)} numbers   first 6: "
          + " ".join(f"{x:+.3f}" for x in qvec[:6]) + " ...")
    print(colors.dim(f"   {len(store.rows)} of your messages already have vectors\n"))

    # 2. vector search
    print(colors.vector_mark(" 2. VECTOR SEARCH ") + "   closest in meaning (cosine similarity)")
    for rank, (i, s) in enumerate(store.vector_search(qvec, k), 1):
        print(f"   {rank}. {s:.3f}  {cut(store.rows[i]['text'])}")
    print()

    # 3. gradient search
    terms = content_terms(q)
    if search.gradient is not None:
        rarity = search.gradient._rarity(terms)
        anchor = max(rarity, key=rarity.get) if rarity else None
        print(colors.gradient_mark("3. GRADIENT SEARCH") + f"   words: {', '.join(terms) or '-'}   "
              f"rarest (anchor): {anchor or '-'}")
        if rarity:
            print(colors.dim("   rarity: " + "  ".join(f"{w} {r:.2f}" for w, r in sorted(rarity.items(), key=lambda x: -x[1]))))
        hits = search.gradient.search(q, k)
        if not hits:
            print("   (no message has the anchor word)")
        for rank, (i, s) in enumerate(hits, 1):
            print(f"   {rank}. {s:.3f}  {cut(store.rows[i]['text'])}")
    print()

    # 4. merge + rerank
    cands = search.search(q)
    print(colors.dim("4. MERGE + RERANK") + "   combo = 0.6 meaning + 0.4 keywords (+ small bonuses)")
    for rank, c in enumerate(cands[:k], 1):
        by = "+".join(sorted(c["found_by"]))
        by = by.replace("vector", colors.vector_mark("vector")).replace("gradient", colors.gradient_mark("gradient"))
        fp = "I" if c["first_person"] else "-"
        print(f"   {rank}. combo {c['combo']:.3f}  (meaning {c['sem']:.2f} · keywords {c['kw']:.2f} · {by} · {fp})  "
              f"{cut(c['text'], 70)}")
    print(colors.dim("   I = said about yourself (first person)\n"))

    # 5. stasis gate - on the same top 5 the transport model uses
    own = [c for c in cands if c["first_person"] and not c["is_question"]]
    top = own[:config.vessels_k]
    print(colors.stasis_mark(" 5. PROBABILITY STASIS GATE ") + f"   on the top {len(top)} things you said about yourself")
    if not top:
        print("   nothing to check → idk\n")
        return
    vecs = np.stack([x["vector"] for x in top])
    sims = np.array([x["sem"] for x in top], dtype=np.float32)
    has_kw = any(x["kw"] > 0 for x in top)
    passed, stab, conf = gate(vecs, sims, has_kw, config.stability_min, config.confidence_min)
    _, _, temp = autotune(vecs, sims)
    print(f"   stability  {stab:.3f}  (need {config.stability_min})  {'✓' if stab >= config.stability_min else '✗'}"
          "   how tightly the top results agree with each other")
    print(f"   confidence {conf:.3f}  (need {config.confidence_min})  {'✓' if conf >= config.confidence_min else '✗'}"
          f"   how close they are to the question{' (keyword boost x1.25)' if has_kw else ''}")
    print(colors.dim(f"   softmax temperature auto-tuned to {temp:.2f}"))
    print(f"   → {'PASS: Winter answers from these' if passed else 'FAIL: Winter says idk'}\n")


if __name__ == "__main__":
    main()
