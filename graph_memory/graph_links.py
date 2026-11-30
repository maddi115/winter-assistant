"""Step 2: links between facts and episodes. Rules only, no LLM. Nothing is ever judged or hidden.

  merge             near-duplicate facts (vectors >= merge_sim, same feeling) -> one fact, support added up
  SAID_LATER        newer fact -> older fact, when:
                      - same SINGLE slot, different value ("my camera is a7iii" ... "switched to the a7iv"), or
                      - both lasting, same thing, a change word within NEAR words of it
                        ("switched", "anymore", "these days"...), and the facts mean nearly the same
                    It's only a label: both facts stay, both can be shown.
  OPPOSITE_FEELING  "i love X" vs "i hate X" (the feeling must point AT the same thing)
  salience          said often + said on many days (+ cabinet stasis); core = salience >= core_min
"""
import math
import re
from collections import defaultdict
from typing import Dict, List, Optional

import numpy as np

from retrieval.gradient import stem, tokenize
from transport.verdict import polarity_about

MAX_LATER = 2         # one fact is SAID_LATER than at most this many others (closest first)
NEAR = 4              # change word must be within this many words of the shared thing
# "now" / "new" are NOT change words: in chat they mostly mean "at this moment" ("u have us now").
# "stopped" / "quit" / "used to" only in their "it changed" sense: "i stopped using", "i quit drinking",
# "i used to play" - never "a cop stopped me", "got used to them", "quit the idea".
CHANGE = re.compile(r"\b(switched|switching|switch to|anymore|no longer|these days|nowadays|"
                    r"upgraded|changed my|instead of|replaced|got rid of|moved to|moved on|ditched|"
                    r"not anymore|i stopped|stopped \w+ing|i quit|quit \w+ing|i used to|i use to)\b")
OPPOSITE_OVERLAP = 0.5    # both lines must be mostly about the same things ("plain yogurt" vs "plain coffee" is not)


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
                if (a["source"] == b["source"] == "chat" and a["polarity"] == b["polarity"]
                        and a["past"] == b["past"] and (a["slot"], a["value"]) == (b["slot"], b["value"])):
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
                 rels=sum((f["rels"] for f in fs), []), lasting=any(f["lasting"] for f in fs),
                 habit=any(f.get("habit") for f in fs), reaction=all(f.get("reaction") for f in fs),
                 said_at=min(known) if known else -1, last_said=max(f["last_said"] for f in fs))
        m["lasting"] = m["lasting"] or m["days"] >= 2
        merged.append(m)
        mvecs.append(_norm(np.mean(vecs[idxs], axis=0)))
    return merged, np.stack(mvecs).astype(np.float32)


def cue_near(text: str, shared) -> Optional[str]:
    """The change word, only if it's within NEAR words of a shared thing."""
    low = text.lower().replace("'", "")
    st = [stem(t) for t in tokenize(low)]
    spots = [i for i, t in enumerate(st) if t in shared]
    for m in CHANGE.finditer(low):
        at = len(tokenize(low[:m.start()]))
        if any(abs(at - i) <= NEAR for i in spots):
            return m.group(0)
    return None


def find_links(facts: List[Dict], vecs: Optional[np.ndarray], things: Dict, later_sim: float = 0.50,
               window: int = 30):
    """Returns (said_later, opposite) as lists of (newer_idx, older_idx, reason).
    Facts are only compared when they share a word (Thing), and only with the `window`
    facts said just before them about that word - so a word you say a lot stays fast."""
    use_vec = vecs is not None and np.any(vecs)
    later = []
    # 1. same single slot, new value
    by_slot = defaultdict(list)
    for i, f in enumerate(facts):
        if f["slot"] and f["slot_kind"] == "single" and f["said_at"] >= 0:
            by_slot[f["slot"]].append(i)
    slot_pairs = set()
    for slot, idxs in by_slot.items():
        idxs.sort(key=lambda i: facts[i]["said_at"])
        for y in range(1, len(idxs)):
            for x in range(y - 1, -1, -1):              # the closest older different value
                a, b = facts[idxs[x]], facts[idxs[y]]
                if a["value"] != b["value"]:
                    later.append((idxs[y], idxs[x], f"{slot}: {a['value']} → {b['value']}", 1.0))
                    slot_pairs.add((idxs[x], idxs[y]))
                    break

    # 2. same thing + change word (lasting facts only)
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

    opposite = []
    for (i, j), shared in pairs.items():
        a, b = facts[i], facts[j]
        if a["said_at"] == b["said_at"]:
            continue
        old, new = (i, j) if a["said_at"] < b["said_at"] else (j, i)
        fo, fn = facts[old], facts[new]
        sim = float(vecs[i] @ vecs[j]) if use_vec else 0.1 * len(shared)   # no vectors: more shared words = closer
        if use_vec and sim < later_sim:
            continue
        about = ", ".join(sorted(shared))
        if (old, new) not in slot_pairs and fo["lasting"] and fn["lasting"]:
            cue = cue_near(fn["text"], set(shared))
            if cue:
                later.append((new, old, f"'{cue}' · same {about}", sim))
                continue
        ta, tb = set(fo["terms"]), set(fn["terms"])
        overlap = len(ta & tb) / max(1, min(len(ta), len(tb)))
        po, pn = polarity_about(fo["text"], shared), polarity_about(fn["text"], shared)
        if po * pn == -1 and overlap >= OPPOSITE_OVERLAP and len(ta & tb) >= max(1, len(ta | tb) // 2):
            opposite.append((new, old, f"opposite feeling about {about}"))

    # keep it readable: each new fact links to at most MAX_LATER older ones (closest first)
    per_new = defaultdict(list)
    for new, old, why, sim in later:
        per_new[new].append((sim, facts[old]["said_at"], old, why))
    later = [(new, old, why) for new, olds in per_new.items()
             for sim, _, old, why in sorted(olds, reverse=True)[:MAX_LATER]]
    return later, opposite


def salience(facts: List[Dict], core_min: float = 0.7):
    for f in facts:
        s_support = min(1.0, math.log1p(f["support"]) / math.log1p(5))
        s_days = min(1.0, f["days"] / 14)
        s = 0.6 * s_support + 0.4 * s_days
        if f.get("habit"):
            s = min(1.0, s + 0.15)                       # "every morning", "always": a habit about you
        s = max(s, f.get("stasis", 0.0))                 # cabinet facts bring their own stasis
        if not f["lasting"]:
            s *= 0.5                                     # a moment: still evidence, less central
        if f.get("reaction"):
            s *= 0.3                                     # "XDDD IM DYING": said a lot, says nothing about you
        f["salience"] = round(s, 3)
        f["core"] = bool(s >= core_min and f["lasting"] and not f.get("reaction")
                         and (f["days"] >= 2 or f["source"] != "chat"))


# ---------------------------------------------------------------- everything together
def build(rows: List[Dict], msg_vec: Dict[int, np.ndarray] = None, cabinet_path: str = "",
          private_topics=None, embedder=None, persona: str = "me", later_sim: float = 0.50,
          merge_sim: float = 0.92, core_min: float = 0.7, own_names=None, all_rows: List[Dict] = None,
          gap_min: int = 30, context_sec: int = 300, reply_sec: int = 180):
    """rows (your evidence) + all_rows (everyone, for episodes) + cabinet
    -> (graph dict for GraphStore.write, fact vectors, stats)."""
    from graph_memory.graph_extract import (extract_messages, extract_cabinet, extract_episodes, things_for,
                                            idf, fact_terms)

    msg_vec = msg_vec or {}
    mine = [r for r in rows if r.get("is_owner", True)]
    got = extract_messages(mine, private_topics, own_names)
    facts = got["facts"] + extract_cabinet(cabinet_path, private_topics)
    vecs = fact_vectors(facts, msg_vec, embedder) if (msg_vec or embedder is not None) else None
    facts, vecs = merge_duplicates(facts, vecs, merge_sim)
    things = things_for(facts)
    for f in facts:                                      # typed links may name words the fact list cut
        for _, a, b in f["rels"]:
            for t in a + b:
                if t not in things:
                    things[t] = {"id": t, "kind": "self" if t == "me" else "word", "df": 1}
    later, opposite = find_links(facts, vecs, things, later_sim)
    salience(facts, core_min)

    ep = extract_episodes(all_rows if all_rows is not None else mine, private_topics, gap_min, context_sec,
                          reply_sec, own_names)
    n = len(facts)
    node_rows = {"Me": [{"id": "me", "name": persona}], "Fact": [], "Thing": list(things.values()),
                 "Person": ep["people"], "Session": ep["sessions"]}
    rels = defaultdict(list)
    fact_msgs = set()
    related = defaultdict(float)
    for i, f in enumerate(facts):
        node_rows["Fact"].append({k: f[k] for k in ("text", "source", "slot", "value", "slot_kind", "lasting",
                                                    "polarity", "past", "said_at", "last_said", "support", "days",
                                                    "stasis", "salience", "core")}
                                 | {"id": i, "habit": bool(f.get("habit")), "reaction": bool(f.get("reaction"))})
        rels["HAS_FACT"].append(("me", i, {}))
        fact_msgs.update(f["msg_ids"])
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
        for kind, a_terms, b_terms in f["rels"]:
            for a in a_terms:
                for b in b_terms:
                    if a != b:
                        rels["REL"].append((a, b, {"kind": kind, "fact": i, "said_at": f["said_at"]}))

    # messages: every episode message + any fact message the episodes missed (no timestamp)
    msgs = {m["id"]: m for m in ep["messages"]}
    for m in got["messages"]:
        if m["id"] in fact_msgs and m["id"] not in msgs:
            msgs[m["id"]] = dict(m, author="", is_owner=True)
    node_rows["Message"] = [{"id": m["id"], "text": m["text"], "author": m.get("author", ""),
                             "is_owner": bool(m.get("is_owner", True)), "channel": m["channel"],
                             "said_at": m["said_at"]} for m in msgs.values()]
    for i, f in enumerate(facts):
        for m in f["msg_ids"]:
            if m in msgs:
                rels["SUPPORTED_BY"].append((i, m, {}))
    people = {p["id"] for p in ep["people"]}
    for m in msgs.values():
        sid = ep["session_of"].get(m["id"])
        if sid:
            rels["IN_SESSION"].append((m["id"], sid, {}))
        if not m.get("is_owner", True) and m.get("author") in people:
            rels["SAID_BY"].append((m["id"], m["author"], {}))
        for t in set(fact_terms(m["text"])):
            if t in things:
                rels["MENTIONS"].append((m["id"], t, {}))
    for mine_id, viewer_id, secs in ep["replies"]:
        if mine_id in msgs and viewer_id in msgs:
            rels["REPLIED_TO"].append((mine_id, viewer_id, {"secs": int(secs)}))
    for (a, b), w in related.items():
        rels["RELATED"].append((a, b, {"weight": w}))
    for new, old, why in later:
        rels["SAID_LATER"].append((new, old, {"reason": why}))
    for new, old, why in opposite:
        rels["OPPOSITE_FEELING"].append((new, old, {"reason": why}))

    if vecs is None:
        vecs = np.zeros((n, 1), dtype=np.float32)
    stats = {"your_messages": len(mine), "facts": n, "lasting": sum(f["lasting"] for f in facts),
             "moments": sum(not f["lasting"] for f in facts), "slot_facts": sum(bool(f["slot"]) for f in facts),
             "typed_links": len(rels["REL"]), "said_later": len(later), "opposite": len(opposite),
             "things": len(things), "sessions": len(ep["sessions"]), "viewers": len(ep["people"]),
             "messages": len(node_rows["Message"]), "replies": len(rels["REPLIED_TO"]),
             "core": sum(f["core"] for f in facts), "cabinet_facts": sum(f["source"] != "chat" for f in facts)}
    return {"nodes": node_rows, "rels": dict(rels)}, vecs, stats
