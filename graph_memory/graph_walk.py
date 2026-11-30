"""Step 4: walk the graph for a question and STACK the evidence. No LLM, nothing hidden.

  1. seeds   the question's words that exist as Things, people it names (viewer1),
             and facts that mean the same (if vectors exist)
  2. spread  spreading activation = personalized PageRank over every link:
             fact-thing, thing-thing, typed links (shot_with/from/...), fact-message,
             message-thing, message-person, message-session, replies, said-later
             (numpy, so it works offline)
  3. stack   your facts that touch the question's words (+ the viewers' messages when the
             question names a viewer), ranked - never one "winner", nothing dropped for being old
  4. labels  each piece says how it relates to the others: said later than [2], opposite
             feeling to [3], same session as [1], camera = a7iv (newest of 2), viewer1 asked,
             you replied, lasting / moment, said 3x on 2 days
"""
from collections import defaultdict
from datetime import datetime, timezone
from typing import Dict, List

import numpy as np

from graph_memory import graph_router, graph_verify
from graph_memory.graph_hop import Hopscotch
from graph_memory.graph_router import WEAK
from retrieval.gradient import stem
from transport import classify

ALPHA = 0.35          # chance each step jumps back to the question (keeps the walk close to it)
BEAM_STARTS = 5       # hopscotch start squares
STEPS = 25
W = {"ABOUT": 1.0, "RELATED": 0.5, "REL": 1.5, "SAID_LATER": 1.0, "OPPOSITE_FEELING": 0.5,
     "SUPPORTED_BY": 1.0, "MENTIONS": 0.6, "SAID_BY": 1.0, "IN_SESSION": 0.3, "REPLIED_TO": 1.2}


def day(secs) -> str:
    try:
        secs = int(secs)
    except Exception:
        return "?"
    return datetime.fromtimestamp(secs, tz=timezone.utc).strftime("%Y-%m-%d") if secs >= 0 else "?"


class GraphWalker:
    def __init__(self, store, embedder=None, model_name: str = "", match_min: float = 0.6,
                 min_support: int = 2, max_hops: int = 4, stack: int = 6, private_topics=None, names=()):
        self.store = store
        self.embedder = embedder
        self.match_min = match_min
        self.min_days = min_support
        self.max_hops = max_hops
        self.stack_size = stack
        self.private_topics = private_topics or []
        from retrieval.gradient import stem as _stem
        self.names = {_stem(n.lower()) for n in names if n}       # agentWinter, winter, your handles
        self._load(model_name)
        self.hop = Hopscotch(self)

    # ---------- load the graph into arrays ----------
    def _load(self, model_name: str):
        s = self.store
        self.facts = s.rows("MATCH (f:Fact) RETURN f.id AS id, f.text AS text, f.source AS source, f.slot AS slot, "
                            "f.value AS value, f.slot_kind AS slot_kind, f.lasting AS lasting, "
                            "f.polarity AS polarity, f.past AS past, f.said_at AS said_at, f.last_said AS last_said, "
                            "f.support AS support, f.days AS days, f.stasis AS stasis, f.salience AS salience, "
                            "f.core AS core, f.habit AS habit, f.reaction AS reaction ORDER BY id")
        self.things = s.rows("MATCH (t:Thing) RETURN t.id AS id, t.kind AS kind, t.df AS df")
        self.msgs = s.rows("MATCH (m:Message) RETURN m.id AS id, m.text AS text, m.author AS author, "
                           "m.is_owner AS is_owner, m.channel AS channel, m.said_at AS said_at")
        self.people = s.rows("MATCH (p:Person) RETURN p.id AS id, p.messages AS messages")
        self.sessions = s.rows("MATCH (x:Session) RETURN x.id AS id, x.channel AS channel, x.started AS started")
        nf, nt, nm, npp = len(self.facts), len(self.things), len(self.msgs), len(self.people)
        self.off = {"Fact": 0, "Thing": nf, "Message": nf + nt, "Person": nf + nt + nm,
                    "Session": nf + nt + nm + npp}
        self.n = nf + nt + nm + npp + len(self.sessions)
        self.at = {"Fact": {f["id"]: i for i, f in enumerate(self.facts)},
                   "Thing": {t["id"]: i for i, t in enumerate(self.things)},
                   "Message": {m["id"]: i for i, m in enumerate(self.msgs)},
                   "Person": {p["id"]: i for i, p in enumerate(self.people)},
                   "Session": {x["id"]: i for i, x in enumerate(self.sessions)}}
        self.msg = {m["id"]: m for m in self.msgs}
        self.session_info = {x["id"]: x for x in self.sessions}
        self.channels = sorted({x["channel"] for x in self.sessions if x["channel"]})

        q = {"ABOUT": ("Fact", "Thing"), "RELATED": ("Thing", "Thing"), "REL": ("Thing", "Thing"),
             "SAID_LATER": ("Fact", "Fact"), "OPPOSITE_FEELING": ("Fact", "Fact"),
             "SUPPORTED_BY": ("Fact", "Message"), "MENTIONS": ("Message", "Thing"),
             "SAID_BY": ("Message", "Person"), "IN_SESSION": ("Message", "Session"),
             "REPLIED_TO": ("Message", "Message")}
        src, dst, w = [], [], []
        self.edges = defaultdict(list)
        for rel, (A, B) in q.items():
            extra = {"RELATED": ", r.weight AS w", "ABOUT": ", r.weight AS w", "REL": ", r.kind AS kind, r.fact AS fact",
                     "SAID_LATER": ", r.reason AS why", "OPPOSITE_FEELING": ", r.reason AS why",
                     "REPLIED_TO": ", r.secs AS secs"}.get(rel, "")
            for r in s.rows(f"MATCH (a:{A})-[r:{rel}]->(b:{B}) RETURN a.id AS a, b.id AS b{extra}"):
                self.edges[rel].append(r)
                u, v = self.off[A] + self.at[A][r["a"]], self.off[B] + self.at[B][r["b"]]
                weight = W[rel] * (float(np.log1p(r["w"])) if rel == "RELATED" else
                                   float(r["w"]) if rel == "ABOUT" else 1.0)
                src += [u, v]; dst += [v, u]; w += [weight, weight]
        self.src, self.dst = np.array(src, dtype=np.int64), np.array(dst, dtype=np.int64)
        w = np.array(w, dtype=np.float64)
        out = np.zeros(self.n)
        np.add.at(out, self.src, w)
        self.w = w / np.maximum(out[self.src], 1e-12) if len(w) else w

        # quick lookups for labels
        self.fact_things = defaultdict(set)
        for r in self.edges["ABOUT"]:
            self.fact_things[r["a"]].add(r["b"])
        self.fact_msgs = defaultdict(list)
        for r in self.edges["SUPPORTED_BY"]:
            self.fact_msgs[r["a"]].append(r["b"])
        self.msg_things = defaultdict(set)
        for r in self.edges["MENTIONS"]:
            self.msg_things[r["a"]].add(r["b"])
        self.msg_session = {r["a"]: r["b"] for r in self.edges["IN_SESSION"]}
        self.msg_person = {r["a"]: r["b"] for r in self.edges["SAID_BY"]}
        self.replied = defaultdict(list)          # viewer msg -> [your msgs answering it]
        self.answering = {}                       # your msg -> viewer msg it answered
        for r in self.edges["REPLIED_TO"]:
            self.replied[r["b"]].append(r["a"])
            self.answering[r["a"]] = r["b"]
        self.later = defaultdict(list)            # newer fact -> [(older, why)]
        self.earlier = defaultdict(list)          # older fact -> [(newer, why)]
        for r in self.edges["SAID_LATER"]:
            self.later[r["a"]].append((r["b"], r["why"]))
            self.earlier[r["b"]].append((r["a"], r["why"]))
        self.opposite = defaultdict(list)
        for r in self.edges["OPPOSITE_FEELING"]:
            self.opposite[r["a"]].append(r["b"])
            self.opposite[r["b"]].append(r["a"])
        self.fact_rels = defaultdict(list)
        for r in self.edges["REL"]:
            self.fact_rels[r["fact"]].append((r["kind"], r["a"], r["b"]))

        self.vectors = None
        vecs, meta = s.vectors(), s.meta()
        if (vecs is not None and self.embedder is not None and len(vecs) == nf and vecs.shape[1] > 1
                and meta.get("embedding_model") == model_name and np.any(vecs)):
            self.vectors = vecs

    @property
    def ready(self) -> bool:
        return bool(self.facts)

    def match_channels(self, words) -> List[str]:
        """'helga' / "helgas" -> helgascreator, 'plax' -> plaxj_ (4+ letters, or the exact name)."""
        out = []
        for w in words:
            w = w.strip("?.,!").replace("'", "")
            for cand in {w, w[:-1] if w.endswith("s") else w}:
                if len(cand) < 4 and cand not in self.channels:
                    continue
                for c in self.channels:
                    flat = c.lower().replace("_", "")
                    if cand == c.lower() or (len(cand) >= 4 and flat.startswith(cand)):
                        if c not in out:
                            out.append(c)
        return out

    def spread(self, seeds: Dict[int, float]) -> np.ndarray:
        """Personalized PageRank from the seed nodes. Returns a score per node."""
        s = np.zeros(self.n)
        for node, weight in seeds.items():
            s[node] += weight
        if s.sum() <= 0:
            return s
        s /= s.sum()
        r = s.copy()
        for _ in range(STEPS):
            nxt = np.zeros(self.n)
            if len(self.w):
                np.add.at(nxt, self.dst, r[self.src] * self.w)
            r = ALPHA * s + (1 - ALPHA) * nxt
        return r

    # ---------- the walk ----------
    def walk(self, question: str) -> Dict:
        p = graph_router.plan(question)
        out = {"question": question, "plan": p, "hops": [], "verdict": "idk", "reason": "", "evidence": [],
               "words": [], "path": None}
        hop = lambda name, ok, detail: out["hops"].append({"name": name, "ok": ok, "detail": detail})
        T, F, M, P = self.off["Thing"], self.off["Fact"], self.off["Message"], self.off["Person"]
        if classify.is_private(question, self.private_topics):
            out["reason"] = "private"
            hop("find things", False, "private topic")
            return out

        # 1. seeds
        named = [w for w in p["words"] if w in self.at["Person"]]
        chans = self.match_channels(p["words"])
        strong = [a for a in p["strong"] if a not in named and not any(a in c for c in chans) and a not in self.names]
        present = [a for a in p["anchors"] if a in self.at["Thing"] and a not in named]
        strong_present = [a for a in strong if a in self.at["Thing"]]
        missing = [a for a in strong if a not in self.at["Thing"]]
        topics = [t["id"] for t in self.things if t["kind"] == "topic" and stem(t["id"][6:]) in strong]
        seeds = {}
        for a in present:
            t = self.things[self.at["Thing"][a]]
            seeds[T + self.at["Thing"][a]] = (0.3 if a in WEAK else 1.0) / max(1, t["df"]) ** 0.5
        for t in topics:
            seeds[T + self.at["Thing"][t]] = 1.0
        for who in named:
            seeds[P + self.at["Person"][who]] = 1.0
        S = self.off["Session"]
        chan_sessions = {x["id"] for x in self.sessions if x["channel"] in chans}
        for sid in chan_sessions:
            seeds[S + self.at["Session"][sid]] = 1.0 / max(1, len(chan_sessions))
        vec_hits = []
        if self.vectors is not None:
            sims = self.vectors @ self.embedder.encode_query(question)
            for i in np.argsort(-sims)[:5]:
                if sims[i] >= self.match_min:
                    vec_hits.append((int(i), float(sims[i])))
                    seeds[F + int(i)] = seeds.get(F + int(i), 0.0) + 0.5 * float(sims[i])
        out["words"] = ([(a, True) for a in strong_present + topics] + [(w, True) for w in named]
                        + [(f"in {c}", True) for c in chans] + [(a, False) for a in missing])
        hop("find things", bool(seeds), ", ".join(f"{a} {'✓' if ok else '✗'}" for a, ok in out["words"]) or "-")
        if not seeds:
            out["reason"] = "nothing in my memory about " + (", ".join(missing or p["anchors"]) or "that")
            return out
        coverage = len(strong_present) / len(strong) if strong else 1.0
        rescue = {self.facts[i]["id"] for i, sim in vec_hits if sim >= self.match_min + 0.15} if coverage < 1 else set()
        if coverage < 0.5 and not rescue and not named and not chans:
            out["reason"] = "no link for " + ", ".join(missing)
            return out

        # 2. spread
        score = self.spread(seeds)
        want = set(strong_present) | set(topics) or set(present)
        hop("spread", True, f"{len(seeds)} seeds")

        # 3. stack: your facts
        cands = []
        for f in self.facts:
            sc = score[F + self.at["Fact"][f["id"]]]
            touched = self.fact_things.get(f["id"], set()) & want
            in_chan = chans and any(self.msg_session.get(m) in chan_sessions for m in self.fact_msgs.get(f["id"], []))
            if sc <= 0 or not (touched or f["id"] in rescue or (in_chan and not strong_present)):
                continue
            if chans and not in_chan:
                continue                                 # "in helga's chat" means only that channel
            cover = len(touched) / max(1, len(want))
            words = len(f["text"].split())
            rank = (sc * (0.25 + 0.75 * cover) * (1.0 if f["lasting"] else 0.6) * (0.5 + 0.5 * f["salience"])
                    * (1.3 if f.get("habit") else 1.0) * (0.3 if f.get("reaction") else 1.0)
                    * min(1.0, 15 / max(1, words)))      # long rambles touch words by chance
            cands.append(dict(f, kind="fact", rank=rank, touched=sorted(touched)))
        cands.sort(key=lambda c: -c["rank"])
        stack = cands[:self.stack_size]
        # keep the other side of any said-later / opposite link next to what's shown
        shown = {c["id"] for c in stack}
        for c in list(stack):
            for other in [o for o, _ in self.later.get(c["id"], [])] + [o for o, _ in self.earlier.get(c["id"], [])] \
                    + self.opposite.get(c["id"], []):
                if other not in shown and len(stack) < self.stack_size + 3:
                    f = self.facts[self.at["Fact"][other]]
                    if self.fact_things.get(other, set()) & want:
                        stack.append(dict(f, kind="fact", rank=0.0, touched=sorted(self.fact_things[other] & want)))
                        shown.add(other)

        # 3a. hopscotch: a readable path that covers more of the question's words
        path = None
        if len(want) >= 2 and cands:
            rarest = min(want, key=lambda t: len(self.hop.thing_facts.get(t, [])) or 1 << 30)
            starts = [c["id"] for c in cands if rarest in c["touched"]][:BEAM_STARTS] or [cands[0]["id"]]
            starts = [i for i in starts if len(self.facts[self.at["Fact"][i]]["text"].split()) <= 30] or starts
            spread_f = {f["id"]: float(score[F + i]) for i, f in enumerate(self.facts)}
            path = self.hop.run(want, spread_f, starts)
            if path:
                for fid, _, _ in path["path"]:
                    if fid not in shown:
                        f = self.facts[self.at["Fact"][fid]]
                        stack.append(dict(f, kind="fact", rank=0.0, touched=sorted(self.fact_things[fid] & want)))
                        shown.add(fid)
                hop("hopscotch", not path["missing"], f"{len(path['path']) - 1} jumps · covers "
                    + ", ".join(path["covered"]) + (" · missing " + ", ".join(path["missing"]) if path["missing"] else ""))

        # 3b. viewers' messages, only when the question names a viewer
        if named:
            sessions = {self.msg_session.get(m) for c in stack for m in self.fact_msgs.get(c["id"], [])} - {None}
            vs = []
            for m in self.msgs:
                who = self.msg_person.get(m["id"])
                if m["is_owner"] or who not in named:
                    continue
                touched = self.msg_things.get(m["id"], set()) & want
                if not touched and self.msg_session.get(m["id"]) not in sessions:
                    continue
                sc = score[M + self.at["Message"][m["id"]]]
                vs.append(dict(m, kind="viewer", who=who, rank=sc * (0.25 + 0.75 * len(touched) / max(1, len(want))),
                               touched=sorted(touched)))
            vs.sort(key=lambda v: -v["rank"])
            stack += vs[:3]
            hop("viewer", bool(vs), f"{len(vs)} messages from {', '.join(named)}")
        if not stack:
            hop("stack", False, "the words exist but nothing you said uses them")
            out["reason"] = "the words exist but nothing you said uses them"
            return out

        # order: history = oldest first. otherwise by rank, but facts linked by SAID_LATER stay together,
        # newest of them first (nothing is dropped - the older ones sit right under it)
        facts_only = [c for c in stack if c["kind"] == "fact"]
        viewers = [c for c in stack if c["kind"] != "fact"]
        if p["type"] == "history":
            facts_only.sort(key=lambda c: (c["said_at"] if c["said_at"] >= 0 else 1 << 62))
        else:
            ids = {c["id"] for c in facts_only}
            group = {c["id"]: c["id"] for c in facts_only}

            def root(x):
                while group[x] != x:
                    x = group[x]
                return x
            for c in facts_only:
                for older, _ in self.later.get(c["id"], []):
                    if older in ids:
                        group[root(older)] = root(c["id"])
            best = defaultdict(float)
            for c in facts_only:
                best[root(c["id"])] = max(best[root(c["id"])], c["rank"])
            facts_only.sort(key=lambda c: (-best[root(c["id"])], root(c["id"]), -c["said_at"]))
        stack = facts_only + viewers
        # path pieces first, in path order, so the hop reads top to bottom
        if path:
            order = {fid: i for i, (fid, _, _) in enumerate(path["path"])}
            on = [c for c in stack if c["kind"] == "fact" and c["id"] in order]
            on.sort(key=lambda c: order[c["id"]])
            stack = on + [c for c in stack if not (c["kind"] == "fact" and c["id"] in order)]
        hop("stack", True, f"{len(stack)} pieces")
        out["evidence"] = self._label(stack, p, want, chan_sessions)
        if path:
            num = {e["id"]: e["n"] for e in out["evidence"] if e["kind"] == "fact"}
            out["path"] = {"steps": [(num[fid], kind, why) for fid, kind, why in path["path"]],
                           "covered": path["covered"], "missing": path["missing"]}
        proven = sum(bool(e["proof"]) or e["source"].startswith("cabinet") for e in out["evidence"])
        hop("proof", proven == len(out["evidence"]), f"{proven}/{len(out['evidence'])} have a source")
        out["verdict"] = "found"
        if missing:
            out["reason"] = "no link for " + ", ".join(missing)
        return out

    # ---------- labels: how each piece relates to the others ----------
    def _label(self, stack: List[Dict], p: Dict, want, prefer_sessions=frozenset()) -> List[Dict]:
        num = {}
        for i, c in enumerate(stack, 1):
            num[(c["kind"], c["id"])] = i
        timelines = {}
        ev = []
        for i, c in enumerate(stack, 1):
            labels = []
            if c["kind"] == "fact":
                # newest message first; for "in helga's chat" questions, that channel's message first
                msgs = sorted(self.fact_msgs.get(c["id"], []),
                              key=lambda m: (self.msg_session.get(m) not in prefer_sessions, -self.msg[m]["said_at"]))
                proof = msgs[0] if msgs else None
                labels.append("lasting" if c["lasting"] else "moment")
                if c["support"] > 1:
                    labels.append(f"said {c['support']}x on {c['days']} days")
                if c["past"]:
                    labels.append("said as past")
                if c["core"]:
                    labels.append("★ core")
                if c["slot"] and c["slot_kind"] == "single":
                    if c["slot"] not in timelines:
                        timelines[c["slot"]] = graph_verify.slot_timeline(self.store, c["slot"])
                    tl = [t for t in timelines[c["slot"]] if t["value"]]
                    values = list(dict.fromkeys(t["value"] for t in tl))
                    tag = f"{c['slot']} = {c['value']}"
                    if len(values) > 1 and tl:
                        tag += " (newest)" if tl[-1]["value"] == c["value"] else f" (earlier · {len(values)} values)"
                    labels.append(tag)
                elif c["slot"]:
                    labels.append(f"{c['slot'].replace('_', ' ')}: {c['value']}")
                older = [(num[("fact", o)], why) for o, why in self.later.get(c["id"], []) if ("fact", o) in num]
                if older:
                    older.sort()
                    labels.append("said later than " + ", ".join(f"[{n}]" for n, _ in older) + f" · {older[0][1]}")
                for other in self.opposite.get(c["id"], []):
                    if ("fact", other) in num:
                        labels.append(f"opposite feeling to [{num[('fact', other)]}]")
                for kind, a, b in self.fact_rels.get(c["id"], []):
                    labels.append(f"{kind}: {a} → {b}")
                for m in msgs:
                    v = self.answering.get(m)
                    if v is not None:
                        who = self.msg_person.get(v, "someone")
                        hit = num.get(("viewer", v))
                        labels.append(f"answering {who}" + (f" [{hit}]" if hit else f": \"{self.msg[v]['text'][:50]}\""))
                        break
                session = self.msg_session.get(proof) if proof is not None else None
                ev.append({"n": i, "kind": "fact", "id": c["id"], "text": c["text"], "who": "you",
                           "said_at": c["said_at"], "source": c["source"], "session": session,
                           "proof": proof, "labels": labels, "touched": c["touched"]})
            else:
                labels.append(f"{c['who']} said")
                for mine in self.replied.get(c["id"], []):
                    hit = [n for (k, fid), n in num.items() if k == "fact" and mine in self.fact_msgs.get(fid, [])]
                    labels.append(f"you replied [{hit[0]}]" if hit else f"you replied: \"{self.msg[mine]['text'][:50]}\"")
                    break
                ev.append({"n": i, "kind": "viewer", "id": c["id"], "text": c["text"], "who": c["who"],
                           "said_at": c["said_at"], "source": "chat", "session": self.msg_session.get(c["id"]),
                           "proof": c["id"], "labels": labels, "touched": c["touched"]})
        # same session as an earlier piece
        first_in = {}
        for e in ev:
            sid = e["session"]
            if sid and sid in first_in:
                e["labels"].append(f"same session as [{first_in[sid]}]")
            elif sid:
                first_in[sid] = e["n"]
        return ev
