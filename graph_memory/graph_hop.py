"""Hopscotch: jump from fact to fact on purpose, every jump with a reason. No LLM.

Spreading activation lights up everything near the question (a bit blurry).
Hopscotch builds readable PATHS instead:

  1. start squares   the best facts that hit the question's rarest word
  2. jumps           from a fact you can jump to another fact that is:
                       said later / said earlier      (SAID_LATER)
                       linked by a typed link         (shot_with / from / used_for / at)
                       in the same session            (same stream, close in time)
                       about the same specific thing  (a word few facts use)
                       an opposite feeling            (OPPOSITE_FEELING)
  3. score           + new question words the jump covers (the main reward)
                     + how strong the link is (typed > said later > session > shared word)
                     + lasting / habit facts, and how lit up the fact is
                     - every extra jump costs a bit (keeps paths short and on topic)
  4. beam            keep the best BEAM paths each step, at most MAX_JUMPS jumps
  5. stop            when a path covers every question word, or no jump helps
"""
from collections import defaultdict
from typing import Dict, List, Optional, Set

BEAM = 5
MAX_JUMPS = 3
DECAY = 0.8                      # each jump keeps 80% of the path's score
LINK = {"said later": 1.2, "said earlier": 1.2, "typed": 1.5, "same session": 0.8, "same thing": 0.6,
        "opposite feeling": 0.8}
STRONG = {"said later", "said earlier", "typed"}     # may jump even without new words
MAX_DF = 30                      # "same thing" jumps only through specific words
BRIDGE_MIN = 2                   # ...and only words that ARE question words, or were said with one 2+ times


class Hopscotch:
    def __init__(self, walker):
        self.w = walker
        self.thing_facts = defaultdict(list)
        for fid, things in walker.fact_things.items():
            for t in things:
                self.thing_facts[t].append(fid)
        self.fact_sessions = defaultdict(set)
        self.session_facts = defaultdict(list)
        for fid, msgs in walker.fact_msgs.items():
            for m in msgs:
                sid = walker.msg_session.get(m)
                if sid:
                    self.fact_sessions[fid].add(sid)
        for fid, sids in self.fact_sessions.items():
            for sid in sids:
                self.session_facts[sid].append(fid)
        self.related = defaultdict(dict)
        for r in walker.edges["RELATED"]:
            self.related[r["a"]][r["b"]] = r["w"]
            self.related[r["b"]][r["a"]] = r["w"]
        self.want = set()

    def bridge_ok(self, t: str) -> bool:
        """'same coffee' is fine for a drink question; 'same white' (from 'black and white flashes') is not."""
        if t in self.want:
            return True
        return any(self.related.get(t, {}).get(q, 0) >= BRIDGE_MIN for q in self.want)

    def neighbors(self, fid: int):
        """(other fact, reason kind, readable reason)"""
        w = self.w
        for other, _ in w.later.get(fid, []):
            yield other, "said later", "said later than"
        for other, _ in w.earlier.get(fid, []):
            yield other, "said earlier", "said earlier than"
        for other in w.opposite.get(fid, []):
            yield other, "opposite feeling", "opposite feeling"
        for kind, a, b in w.fact_rels.get(fid, []):
            for end in (b, a):
                for other in self.thing_facts.get(end, [])[:40]:
                    yield other, "typed", f"{kind} {end}"
        for sid in self.fact_sessions.get(fid, ()):
            for other in self.session_facts.get(sid, [])[:60]:
                yield other, "same session", "same session"
        for t in w.fact_things.get(fid, ()):
            if len(self.thing_facts.get(t, ())) <= MAX_DF and self.bridge_ok(t):
                for other in self.thing_facts[t]:
                    yield other, "same thing", f"same {t}"

    def run(self, want: Set[str], spread: Dict[int, float], starts: List[int]) -> Optional[Dict]:
        """Best path covering the most question words. None when one fact already covers them all
        (no hop needed) or nothing connects."""
        if not want or not starts:
            return None
        self.want = set(want)
        w = self.w
        top = max(spread.values()) if spread else 1.0
        top = top or 1.0

        def touched(fid):
            return w.fact_things.get(fid, set()) & want

        def fact(fid):
            return w.facts[w.at["Fact"][fid]]

        beam = []
        for fid in starts:
            f = fact(fid)
            cov = touched(fid)
            beam.append({"path": [(fid, "start", "")], "covered": set(cov),
                         "score": 2.0 * len(cov) + 2.0 * spread.get(fid, 0) / top + (0.5 if f["lasting"] else 0)})
        if any(b["covered"] >= want for b in beam):
            return None                                  # one square already covers everything
        best = max(beam, key=lambda b: (len(b["covered"]), b["score"]))
        for _ in range(MAX_JUMPS):
            nxt = []
            for b in beam:
                if b["covered"] >= want:
                    nxt.append(b)
                    continue
                last = b["path"][-1][0]
                on_path = {fid for fid, _, _ in b["path"]}
                seen = {}
                for other, kind, why in self.neighbors(last):
                    if other in on_path:
                        continue
                    f = fact(other)
                    gain = touched(other) - b["covered"]
                    if not gain and kind not in STRONG:
                        continue
                    if f.get("reaction"):
                        continue
                    value = (2.0 * len(gain) + LINK[kind] + (0.5 if f["lasting"] else 0)
                             + 2.0 * spread.get(other, 0) / top)
                    if other not in seen or value > seen[other][0]:
                        seen[other] = (value, kind, why, gain)
                for other, (value, kind, why, gain) in seen.items():
                    nxt.append({"path": b["path"] + [(other, kind, why)], "covered": b["covered"] | gain,
                                "score": b["score"] * DECAY + value})
            if not nxt:
                break
            nxt.sort(key=lambda b: (len(b["covered"]), b["score"]), reverse=True)
            beam = nxt[:BEAM]
            if (len(beam[0]["covered"]), beam[0]["score"]) > (len(best["covered"]), best["score"]):
                best = beam[0]
            if beam[0]["covered"] >= want:
                break
        if len(best["path"]) < 2:
            return None
        # trim jumps at the end that added no words
        path = list(best["path"])
        while len(path) > 2 and not (touched(path[-1][0]) - set().union(*[touched(p[0]) for p in path[:-1]])):
            path.pop()
        covered = set().union(*[touched(p[0]) for p in path])
        return {"path": path, "covered": sorted(covered), "missing": sorted(want - covered)}
