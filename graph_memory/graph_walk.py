"""Step 4: walk the graph for a question. No LLM.

  1. seeds      the question's words that exist as Things (+ facts that mean the same, if vectors exist)
  2. spread     spreading activation = personalized PageRank over Fact <-> Thing <-> Thing links
                (written in numpy so it works offline; LadybugDB's algo extension downloads at runtime)
  3. hops       per question type (graph_router): latest version / older version / connect A-B
  4. verify     graph_verify checks every chosen fact
  5. verdict    ok | weak | conflict | past | idk  (+ which link is missing)
"""
from typing import Dict, List

import numpy as np

from graph_memory import graph_router, graph_verify
from graph_memory.graph_router import WEAK
from retrieval.gradient import stem

ALPHA = 0.35          # chance each step jumps back to the question (keeps the walk close to it)
STEPS = 25


class GraphWalker:
    def __init__(self, store, embedder=None, model_name: str = "", match_min: float = 0.6,
                 min_support: int = 2, max_hops: int = 4):
        self.store = store
        self.embedder = embedder
        self.match_min = match_min
        self.min_support = min_support
        self.max_hops = max_hops
        self._load(model_name)

    # ---------- load the graph into arrays (for spreading) ----------
    def _load(self, model_name: str):
        s = self.store
        self.facts = s.rows("MATCH (f:Fact) RETURN f.id AS id, f.text AS text, f.source AS source, "
                            "f.polarity AS polarity, f.past AS past, f.said_at AS said_at, f.last_said AS last_said, "
                            "f.valid_to AS valid_to, f.support AS support, f.days AS days, f.stasis AS stasis, "
                            "f.salience AS salience, f.core AS core ORDER BY id")
        self.things = s.rows("MATCH (t:Thing) RETURN t.id AS id, t.kind AS kind, t.df AS df")
        self.fact_at = {f["id"]: i for i, f in enumerate(self.facts)}
        self.thing_at = {t["id"]: i for i, t in enumerate(self.things)}
        nf = len(self.facts)
        about = s.rows("MATCH (f:Fact)-[a:ABOUT]->(t:Thing) RETURN f.id AS f, t.id AS t, a.weight AS w")
        related = s.rows("MATCH (a:Thing)-[r:RELATED]->(b:Thing) RETURN a.id AS a, b.id AS b, r.weight AS w")
        repl = s.rows("MATCH (n:Fact)-[r:REPLACES]->(o:Fact) RETURN n.id AS n, o.id AS o")
        self.fact_things = {}
        src, dst, w = [], [], []

        def edge(u, v, weight):
            src.extend((u, v)); dst.extend((v, u)); w.extend((weight, weight))

        for r in about:
            fi, ti = self.fact_at[r["f"]], nf + self.thing_at[r["t"]]
            edge(fi, ti, float(r["w"]))
            self.fact_things.setdefault(r["f"], set()).add(r["t"])
        for r in related:
            edge(nf + self.thing_at[r["a"]], nf + self.thing_at[r["b"]], 0.5 * float(np.log1p(r["w"])))
        for r in repl:
            edge(self.fact_at[r["n"]], self.fact_at[r["o"]], 1.0)
        self.n = nf + len(self.things)
        self.src = np.array(src, dtype=np.int64)
        self.dst = np.array(dst, dtype=np.int64)
        w = np.array(w, dtype=np.float64)
        out = np.zeros(self.n)
        np.add.at(out, self.src, w)
        self.w = w / np.maximum(out[self.src], 1e-12) if len(w) else w

        self.vectors = None
        vecs, meta = s.vectors(), s.meta()
        if (vecs is not None and self.embedder is not None and len(vecs) == nf and vecs.shape[1] > 1
                and meta.get("embedding_model") == model_name and np.any(vecs)):
            self.vectors = vecs

    @property
    def ready(self) -> bool:
        return bool(self.facts)

    def spread(self, seeds: Dict[int, float]) -> np.ndarray:
        """Personalized PageRank from the seed nodes. Returns a score per fact."""
        s = np.zeros(self.n)
        for node, weight in seeds.items():
            s[node] += weight
        if s.sum() <= 0:
            return np.zeros(len(self.facts))
        s /= s.sum()
        r = s.copy()
        for _ in range(STEPS):
            nxt = np.zeros(self.n)
            if len(self.w):
                np.add.at(nxt, self.dst, r[self.src] * self.w)
            r = ALPHA * s + (1 - ALPHA) * nxt
        return r[:len(self.facts)]

    # ---------- the walk ----------
    def walk(self, question: str) -> Dict:
        p = graph_router.plan(question)
        out = {"question": question, "plan": p, "hops": [], "verdict": "idk", "reason": "",
               "fact": None, "older": [], "newer": [], "also": [], "conflicts": [], "proof": [], "path": [],
               "checks": {}}
        hop = lambda name, ok, detail: out["hops"].append({"name": name, "ok": ok, "detail": detail})
        nf = len(self.facts)

        # 1. seeds
        present = [a for a in p["anchors"] if a in self.thing_at]
        missing = [a for a in p["strong"] if a not in self.thing_at]
        topics = [t["id"] for t in self.things if t["kind"] == "topic"
                  and stem(t["id"][6:]) in p["strong"]]
        seeds = {}
        for a in present:
            t = self.things[self.thing_at[a]]
            seeds[nf + self.thing_at[a]] = (0.3 if a in WEAK else 1.0) / max(1, t["df"]) ** 0.5
        for t in topics:
            seeds[nf + self.thing_at[t]] = 1.0
        vec_hits = []                     # facts that MEAN the same as the question (only if vectors exist)
        if self.vectors is not None:
            sims = self.vectors @ self.embedder.encode_query(question)
            for i in np.argsort(-sims)[:5]:
                if sims[i] >= self.match_min:
                    vec_hits.append((int(i), float(sims[i])))
                    seeds[int(i)] = seeds.get(int(i), 0.0) + 0.5 * float(sims[i])
        strong_present = [a for a in p["strong"] if a in self.thing_at]
        out["plan"]["missing"] = missing

        if p["type"] == "related":
            a, b = (p["strong"] + [None, None])[:2]
            hop("find thing A", a in self.thing_at, a or "-")
            hop("find thing B", b in self.thing_at, b or "-")
        else:
            detail = ", ".join([f"{a} ✓" for a in strong_present + topics] + [f"{a} ✗" for a in missing])
            hop("find things", bool(seeds), detail or ("meaning match" if vec_hits else "-"))
        if not seeds:
            out["reason"] = "nothing in my memory about " + (", ".join(missing or p["anchors"]) or "that")
            return out
        coverage = len(strong_present) / len(p["strong"]) if p["strong"] else 1.0
        # a meaning match can only stand in for MISSING words, and only when it's strong
        rescue = {self.facts[i]["id"] for i, sim in vec_hits if sim >= self.match_min + 0.15} if coverage < 1 else set()
        strong_vec = bool(rescue)
        if coverage < 0.5 and not strong_vec:
            out["reason"] = "no link for " + ", ".join(missing)
            return out

        # 2. spread
        scores = self.spread(seeds)
        want = set(strong_present) | set(topics) or set(present)
        cands = []
        for i in np.argsort(-scores):
            if scores[i] <= 0 or len(cands) >= 30:
                break
            f = self.facts[i]
            touched = self.fact_things.get(f["id"], set())
            if touched & want or f["id"] in rescue:
                cands.append(dict(f, score=float(scores[i]), touched=sorted(touched & want)))
        hop("spread", bool(cands), f"{len(cands)} facts lit up")
        if not cands:
            out["reason"] = "the words exist but no fact about you uses them"
            return out

        # 3. hops by type
        if p["type"] == "related":
            both = [c for c in cands if len(set(c["touched"]) & set(p["strong"][:2])) >= 2]
            if both:
                hop("connect A-B", True, f"fact #{both[0]['id']} mentions both")
                cands = both
            else:
                path = self._path(p["strong"][0], p["strong"][1]) if all(
                    x in self.thing_at for x in p["strong"][:2]) else []
                hop("connect A-B", bool(path), " → ".join(path) if path else "no path")
                out["path"] = path
                out["path_only"] = True
                if not path:
                    out["reason"] = f"nothing links {p['strong'][0]} and {p['strong'][1]}"
                    return out
        self._want = want
        self._strong = set(strong_present) | set(topics)
        chosen = self._pick(p["type"], cands, hop)
        if chosen is None:
            out["reason"] = out["reason"] or "only old facts, nothing still true"
            return out
        fact, kind = chosen
        out["fact"] = fact
        out["older"] = [o for o in graph_verify.older_versions(self.store, fact["id"]) if self._same_topic(o)]
        out["newer"] = [n for n in graph_verify.newer_versions(self.store, fact["id"]) if self._same_topic(n)]
        out["also"] = [c for c in cands if c["id"] != fact["id"] and c["valid_to"] == -1][:2]

        # 4. verify
        ch = graph_verify.check(self.store, fact, self.min_support)
        ch["conflict_rows"] = [c for c in ch["conflict_rows"] if self._same_topic(c)]
        ch["conflict"] = bool(ch["conflict_rows"])
        out["checks"] = {k: ch[k] for k in ("proof", "latest", "support", "conflict")}
        out["proof"], out["conflicts"] = ch["proof_rows"], ch["conflict_rows"]
        hop("proof", ch["proof"], f"{len(ch['proof_rows'])} messages" if ch["proof_rows"] else
            ("cabinet" if fact["source"] != "chat" else "none"))

        # 5. verdict
        if not ch["proof"]:
            out["verdict"], out["reason"] = "idk", "fact has no source"
        elif ch["conflict"]:
            out["verdict"], out["reason"] = "conflict", "I've said both"
        elif kind == "past":
            out["verdict"], out["reason"] = "past", "used to, not anymore"
        elif p["type"] == "history":
            out["verdict"] = "ok" if out["newer"] or fact["valid_to"] != -1 else "weak"
            out["reason"] = "" if out["verdict"] == "ok" else "no older version found, this is the only one"
        elif missing:
            out["verdict"], out["reason"] = "weak", "no link for " + ", ".join(missing)
        elif out.get("path_only"):
            mid = [x for x in out["path"][1:-1] if not x.startswith("fact#")]
            out["verdict"], out["reason"] = "weak", (f"{p['strong'][0]} and {p['strong'][1]} only connect through "
                                                     + (", ".join(mid) or "other facts"))
        elif set(p["strong"]) - set(fact.get("touched", [])) - set(missing) and p["type"] != "related":
            out["verdict"] = "weak"
            out["reason"] = "doesn't mention " + ", ".join(sorted(set(p["strong"]) - set(fact.get("touched", []))))
        elif not ch["support"]:
            out["verdict"], out["reason"] = "weak", f"said only {fact['support']}x"
        else:
            out["verdict"] = "ok"
        return out

    def _same_topic(self, f) -> bool:
        """A replacement only counts for this question if it's about the same thing."""
        return bool(self.fact_things.get(f["id"], set()) & self._want)

    def _rank(self, c) -> float:
        """Spread score, boosted by how many of the question's words the fact covers, then salience."""
        want = getattr(self, "_strong", set()) or self._want
        cover = len(set(c.get("touched", [])) & want) / max(1, len(want))
        return c["score"] * (0.25 + 0.75 * cover) * (0.5 + 0.5 * c["salience"])

    def _pick(self, kind: str, cands: List[Dict], hop):
        """Returns (fact, how) or None."""
        if kind == "history":
            old = [c for c in cands if c["valid_to"] != -1
                   and (c["past"] or any(self._same_topic(n) for n in graph_verify.newer_versions(self.store, c["id"])))]
            if old:
                f = max(old, key=self._rank)
                hop("older version", True, f"fact #{f['id']} (no longer true)")
                return f, "history"
            f = max(cands, key=self._rank)
            hop("older version", False, "nothing replaced - showing the only version")
            return f, "history"
        # current / yes_no / related: follow REPLACES to the still-true version
        seen, best = {}, []
        for c in cands:
            if c["valid_to"] == -1:
                seen.setdefault(c["id"], c)
                continue
            versions = [n for n in graph_verify.newer_versions(self.store, c["id"]) if self._same_topic(n)]
            newer = [n for n in versions if n["valid_to"] == -1]
            if newer:
                n = self.facts[self.fact_at[newer[-1]["id"]]]
                seen.setdefault(n["id"], dict(n, score=c["score"], via=c["id"],
                                              touched=sorted(self.fact_things.get(n["id"], set()) & self._want)))
            elif not versions and not c["past"]:
                seen.setdefault(c["id"], c)       # replaced, but about something else: still true for this
        best = sorted(seen.values(), key=self._rank, reverse=True)
        if best:
            f = best[0]
            hop("latest version", True, f"fact #{f['id']}" + (f" (replaced #{f['via']})" if f.get("via") else ""))
            return f, "current"
        past = [c for c in cands if c["past"]]
        if past:
            f = max(past, key=self._rank)
            hop("latest version", True, f"fact #{f['id']} is in the past")
            return f, "past"
        hop("latest version", False, "every match was replaced or ended")
        return None

    def _path(self, a: str, b: str) -> List[str]:
        try:
            rows = self.store.rows(
                f"MATCH p = (a:Thing {{id: $a}})-[:ABOUT|RELATED* SHORTEST 1..{int(self.max_hops) * 2}]-"
                "(b:Thing {id: $b}) RETURN nodes(p) AS ns LIMIT 1", {"a": a, "b": b})
        except Exception:
            return []
        if not rows:
            return []
        names = []
        for n in rows[0]["ns"]:
            names.append(n["id"] if n.get("_LABEL") == "Thing" else f"fact#{n['id']}")
        return names
