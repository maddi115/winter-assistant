"""Step 2: links between facts. Rules only, no LLM.

  merge        near-duplicate facts (vector similarity >= merge_sim, same polarity) -> one fact, support added up
  REPLACES     a newer fact replaces an older one about the same thing, when the newer one says it changed:
               "switched", "now", "new", "anymore", "these days", "upgraded", "instead"...
               The change word must sit NEAR the shared thing ("switched to the a7iv camera",
               "hate sushi now"), the two facts must mean nearly the same (vectors >= replace_sim),
               and one new fact replaces at most MAX_REPLACED old ones.
               The old fact is NEVER deleted: it gets valid_to = when the new one was said.
  CONTRADICTS  opposite feelings pointed AT the same thing ("i love sushi" / "i hate sushi"),
               nothing says it changed, and the facts mean nearly the same
  salience     how central a fact is to you: said often + said over many days (+ cabinet stasis)
               core = salience >= core_min and still true
"""
import math
import re
from collections import defaultdict
from typing import Dict, List, Optional

import numpy as np

from retrieval.gradient import stem, tokenize
from transport.verdict import polarity_about

MAX_REPLACED = 2      # one new fact can replace at most this many old ones
NEAR = 4              # change word must be within this many words of the shared thing
CHANGE = re.compile(r"\b(switched|switching|switch to|now|new|anymore|no longer|these days|nowadays|"
                    r"upgraded|upgrade|changed|instead|replaced|got rid of|moved to|moved on|ditched|"
                    r"not anymore|stopped|quit|finally got)\b")


def _norm(v):
    n = np.linalg.norm(v, axis=-1, keepdims=True) + 1e-9
    return v / n


def fact_vectors(facts: List[Dict], msg_vec: Dict[int, np.ndarray], embedder=None, dim: int = 0) -> np.ndarray:
    """A chat fact's vector = average of its messages' vectors (already in the evidence table).
    Cabinet facts are embedded with Winter's embedder when one is given, otherwise left at zero."""
    if not facts:
        return np.zeros((0, max(dim, 1)), dtype=np.float32)
    if not dim:
        dim = next((len(v) for v in msg_vec.values()), 0) or (embedder.dim if embedder else 1)
    out = np.zeros((len(facts), dim), dtype=np.float32)
    need = []
    for i, f in enumerate(facts):
        vs = [msg_vec[m] for m in f["msg_ids"] if m in msg_vec]
        if vs:
            out[i] = np.mean(vs, axis=0)
        elif embedder is not None:
            need.append(i)
    if need:
        out[need] = embedder.encode_docs([facts[i]["text"] for i in need])
    nz = np.linalg.norm(out, axis=1) > 0
    out[nz] = _norm(out[nz])
    return out


def merge_duplicates(facts: List[Dict], vecs: Optional[np.ndarray], merge_sim: float = 0.92):
    """Union near-identical facts. Returns (facts, vecs)."""
    if vecs is None or len(facts) < 2 or not np.any(vecs):
        return facts, vecs
    parent = list(range(len(facts)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    n = len(facts)
    for start in range(0, n, 1024):                      # in chunks: 20k facts never need a 20k x 20k matrix
        sims = vecs[start:start + 1024] @ vecs.T
        for r, i in enumerate(range(start, min(n, start + 1024))):
            for j in np.where(sims[r, i + 1:] >= merge_sim)[0] + i + 1:
                a, b = facts[i], facts[j]
                if a["source"] == b["source"] == "chat" and a["polarity"] == b["polarity"] and a["past"] == b["past"]:
                    parent[find(j)] = find(i)
    groups = defaultdict(list)
    for i in range(len(facts)):
        groups[find(i)].append(i)
    merged, mvecs = [], []
    for idxs in groups.values():
        if len(idxs) == 1:
            merged.append(facts[idxs[0]])
            mvecs.append(vecs[idxs[0]])
            continue
        fs = [facts[i] for i in idxs]
        newest = max(fs, key=lambda f: f["last_said"])
        known = [f["said_at"] for f in fs if f["said_at"] >= 0]
        terms = []
        for f in fs:
            terms += [t for t in f["terms"] if t not in terms]
        m = dict(newest, terms=terms[:12], support=sum(f["support"] for f in fs),
                 days=sum(f["days"] for f in fs), msg_ids=sum((f["msg_ids"] for f in fs), []),
                 said_at=min(known) if known else -1, valid_from=min(known) if known else -1,
                 last_said=max(f["last_said"] for f in fs))
        merged.append(m)
        mvecs.append(_norm(np.mean(vecs[idxs], axis=0)))
    return merged, np.stack(mvecs).astype(np.float32)


def cue_near(text: str, shared) -> Optional[str]:
    """The change word, only if it's within NEAR words of a shared thing."""
    low = text.lower().replace("'", "")
    toks = tokenize(low)
    st = [stem(t) for t in toks]
    spots = [i for i, t in enumerate(st) if t in shared]
    for m in CHANGE.finditer(low):
        at = len(tokenize(low[:m.start()]))
        if any(abs(at - i) <= NEAR for i in spots):
            return m.group(0)
    return None


def find_links(facts: List[Dict], vecs: Optional[np.ndarray], things: Dict, replace_sim: float = 0.50,
               window: int = 30):
    """Returns (replaces, contradicts) as lists of (newer_idx, older_idx, reason).
    Facts are only compared when they share a word (Thing), and only with the `window`
    facts said just before them about that word - so a word you say a lot stays fast."""
    use_vec = vecs is not None and np.any(vecs)
    by_thing = defaultdict(list)
    for i, f in enumerate(facts):
        if f["said_at"] < 0:
            continue
        for t in f["terms"]:
            if t in things:
                by_thing[t].append(i)
    pairs = {}
    for t, idxs in by_thing.items():
        idxs.sort(key=lambda i: facts[i]["said_at"])
        for y in range(1, len(idxs)):
            for x in range(max(0, y - window), y):
                pairs.setdefault((idxs[x], idxs[y]), []).append(t)

    replaces, contradicts = [], []
    for (i, j), shared in pairs.items():
        a, b = facts[i], facts[j]
        if a["said_at"] < 0 or b["said_at"] < 0 or a["said_at"] == b["said_at"]:
            continue                                     # need two different known times
        old, new = (i, j) if a["said_at"] < b["said_at"] else (j, i)
        fo, fn = facts[old], facts[new]
        sim = float(vecs[i] @ vecs[j]) if use_vec else 0.1 * len(shared)   # no vectors: more shared words = closer
        if use_vec and sim < replace_sim:
            continue
        about = ", ".join(sorted(shared))
        cue = cue_near(fn["text"], set(shared))
        if cue:
            replaces.append((new, old, f"'{cue}' · same {about}", sim))
            continue
        po, pn = polarity_about(fo["text"], shared), polarity_about(fn["text"], shared)
        if po * pn == -1:
            contradicts.append((new, old, f"opposite feeling about {about}"))
    # each old fact: only its newest replacement. each new fact: only its MAX_REPLACED closest old ones
    best = {}
    for new, old, why, sim in replaces:
        if old not in best or facts[new]["said_at"] > facts[best[old][0]]["said_at"]:
            best[old] = (new, why, sim)
    per_new = defaultdict(list)
    for old, (new, why, sim) in best.items():
        per_new[new].append((sim, old, why))
    replaces = []
    for new, olds in per_new.items():
        for sim, old, why in sorted(olds, reverse=True)[:MAX_REPLACED]:
            replaces.append((new, old, why))
    return replaces, contradicts


def apply_time(facts: List[Dict], replaces):
    """Old facts stop being true when the new one was said (never deleted)."""
    for new, old, _ in replaces:
        end = facts[new]["said_at"]
        if facts[old]["valid_to"] == -1 or facts[old]["valid_to"] > end:
            facts[old]["valid_to"] = end


def salience(facts: List[Dict], core_min: float = 0.7):
    for f in facts:
        s_support = min(1.0, math.log1p(f["support"]) / math.log1p(5))
        s_days = min(1.0, f["days"] / 14)
        s = 0.6 * s_support + 0.4 * s_days
        s = max(s, f.get("stasis", 0.0))                 # cabinet facts bring their own stasis
        if f["valid_to"] != -1:
            s *= 0.5                                     # no longer true: still remembered, less central
        f["salience"] = round(s, 3)
        f["core"] = bool(s >= core_min and f["valid_to"] == -1)


# ---------------------------------------------------------------- everything together
def build(rows: List[Dict], msg_vec: Dict[int, np.ndarray] = None, cabinet_path: str = "",
          private_topics=None, embedder=None, persona: str = "me", replace_sim: float = 0.50,
          merge_sim: float = 0.92, core_min: float = 0.7, own_names=None):
    """rows (your evidence) + cabinet -> (graph dict for GraphStore.write, fact vectors, stats)."""
    from graph_memory.graph_extract import extract_messages, extract_cabinet, things_for, idf

    msg_vec = msg_vec or {}
    got = extract_messages(rows, private_topics, own_names)
    facts = got["facts"] + extract_cabinet(cabinet_path, private_topics)
    vecs = fact_vectors(facts, msg_vec, embedder) if (msg_vec or embedder is not None) else None
    facts, vecs = merge_duplicates(facts, vecs, merge_sim)
    things = things_for(facts)
    replaces, contradicts = find_links(facts, vecs, things, replace_sim)
    apply_time(facts, replaces)
    salience(facts, core_min)

    n = len(facts)
    node_rows = {
        "Me": [{"id": "me", "name": persona}],
        "Channel": [{"id": c} for c in sorted({m["channel"] for m in got["messages"]})],
        "Message": got["messages"],
        "Fact": [], "Thing": list(things.values()),
    }
    rels = defaultdict(list)
    used_msgs = set()
    related = defaultdict(float)
    for i, f in enumerate(facts):
        node_rows["Fact"].append({k: f[k] for k in ("text", "source", "polarity", "past", "said_at", "last_said",
                                                    "valid_from", "valid_to", "support", "days", "stasis",
                                                    "salience", "core")} | {"id": i})
        rels["HAS_FACT"].append(("me", i, {}))
        for m in f["msg_ids"]:
            rels["SUPPORTED_BY"].append((i, m, {}))
            used_msgs.add(m)
        ts = [t for t in f["terms"] if t in things]
        for t in ts:
            rels["ABOUT"].append((i, t, {"weight": round(idf(things[t]["df"], n), 4)}))
        if f.get("topic"):
            rels["ABOUT"].append((i, f["topic"], {"weight": 1.0}))
            ts = ts + [f["topic"]]
        for x in range(len(ts)):
            for y in range(x + 1, len(ts)):
                a, b = sorted((ts[x], ts[y]))
                related[(a, b)] += 1.0
    node_rows["Message"] = [m for m in got["messages"] if m["id"] in used_msgs]
    node_rows["Channel"] = [{"id": c} for c in sorted({m["channel"] for m in node_rows["Message"]})]
    for m in node_rows["Message"]:
        rels["IN_CHANNEL"].append((m["id"], m["channel"], {}))
    for (a, b), w in related.items():
        rels["RELATED"].append((a, b, {"weight": w}))
    for new, old, why in replaces:
        rels["REPLACES"].append((new, old, {"reason": why}))
    for new, old, why in contradicts:
        rels["CONTRADICTS"].append((new, old, {"reason": why}))

    if vecs is None:
        vecs = np.zeros((n, 1), dtype=np.float32)
    stats = {"messages_read": len(rows), "messages_used": len(node_rows["Message"]), "facts": n,
             "things": len(things), "replaces": len(replaces), "contradicts": len(contradicts),
             "core": sum(f["core"] for f in facts), "cabinet_facts": sum(f["source"] != "chat" for f in facts)}
    return {"nodes": node_rows, "rels": dict(rels)}, vecs, stats
