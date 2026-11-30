"""GraphMemory: Winter's 5th result, shown under the answer (and the cabinet block).

Display only: nothing here changes Winter's answer or gets saved to chat history.
Colors: violet -> cyan. ✓/✗ for every hop, so you can see exactly where a chain broke.

Try it:   python graph_memory/graph_block.py "what camera do you use?"
"""
import os
import sys
from datetime import datetime, timezone
from typing import Dict

COLOR = sys.stdout.isatty() and not os.environ.get("NO_COLOR")
VIOLET, CYAN = (170, 80, 255), (0, 230, 255)
VERDICT_ICON = {"ok": "✓", "weak": "~", "conflict": "⚡", "past": "⌛", "idk": "✗"}


def violet_cyan(text: str) -> str:
    if not COLOR or not text:
        return text
    n, out = max(1, len(text) - 1), []
    for i, ch in enumerate(text):
        t = i / n
        r, g, b = (int(VIOLET[k] + (CYAN[k] - VIOLET[k]) * t) for k in range(3))
        out.append(f"\033[1;38;2;{r};{g};{b}m{ch}")
    return "".join(out) + "\033[0m"


def dim(text: str) -> str:
    return f"\033[2m{text}\033[0m" if COLOR else text


def day(secs) -> str:
    try:
        secs = int(secs)
    except Exception:
        return "?"
    if secs < 0:
        return "?"
    return datetime.fromtimestamp(secs, tz=timezone.utc).strftime("%Y-%m-%d")


class GraphMemory:
    def __init__(self, path: str, embedder=None, model_name: str = "", match_min: float = 0.6,
                 min_support: int = 2, max_hops: int = 4):
        from graph_memory.graph_store import GraphStore
        from graph_memory.graph_walk import GraphWalker
        self.path = os.path.expanduser(path or "")
        self.walker = None
        if not self.path or not os.path.exists(self.path):
            return
        self.store = GraphStore(self.path, read_only=True)
        self.walker = GraphWalker(self.store, embedder, model_name, match_min, min_support, max_hops)

    @classmethod
    def from_config(cls, config, embedder=None):
        return cls(getattr(config, "graph_path", ""), embedder, getattr(config, "embedding_model", ""),
                   getattr(config, "graph_match_min", 0.6), getattr(config, "graph_min_support", 2),
                   getattr(config, "graph_max_hops", 4))

    @property
    def ready(self) -> bool:
        return self.walker is not None and self.walker.ready

    @property
    def size(self) -> Dict:
        if not self.ready:
            return {}
        return {"facts": len(self.walker.facts), "things": len(self.walker.things)}

    def answer(self, question: str) -> Dict:
        return self.walker.walk(question) if self.ready else {}

    def block(self, question: str) -> str:
        """The graph block under Winter's answer ("" if there's no graph)."""
        if not self.ready:
            return ""
        try:
            return render(self.answer(question))
        except Exception as e:
            return f"\n🕸️  {dim('graph · error: ' + str(e))}"


def render(r: Dict) -> str:
    p = r["plan"]
    hops_ok = sum(h["ok"] for h in r["hops"])
    head = f"graph · {p['type']} · {VERDICT_ICON.get(r['verdict'], '?')} {r['verdict']}"
    head += f" · hops {hops_ok}/{len(r['hops'])}"
    if r["reason"]:
        head += f" · {r['reason']}"
    lines = [f"\n🕸️  {dim(head)}"]
    f = r.get("fact")
    if f:
        core = " · ★ core" if f.get("core") else ""
        when = f"{day(f['said_at'])}" if f["said_at"] >= 0 else f["source"]
        meta = f"#{f['id']} · said {f['support']}x · {when} · salience {f['salience']:.2f}{core}"
        lines.append(f"   {violet_cyan(' ' + f['text'] + ' ')}  {dim(meta)}")
        for o in r.get("older", [])[:2]:
            lines.append(f"   {dim('↳ replaced: ' + o['text'] + ' (' + day(o['said_at']) + ')')}")
        for n in r.get("newer", [])[-1:]:
            lines.append(f"   {dim('↳ later replaced by: ' + n['text'] + ' (' + day(n['said_at']) + ')')}")
        for c in r.get("conflicts", [])[:2]:
            lines.append(f"   {dim('⚡ also said: ' + c['text'] + ' (' + day(c['said_at']) + ')')}")
        for a in r.get("also", [])[:1]:
            lines.append(f"   {dim('+ also: ' + a['text'])}")
        for m in r.get("proof", [])[:1]:
            lines.append(f"   {dim('proof: msg #' + str(m['id']) + ' · ' + (m['channel'] or '-') + ' · ' + day(m['said_at']))}")
    if r.get("path"):
        lines.append(f"   {dim('path: ' + ' → '.join(r['path']))}")
    lines.append("   " + dim("  ".join(("✓ " if h["ok"] else "✗ ") + h["name"] for h in r["hops"])))
    return "\n".join(lines)


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from core.config import Config
    config = Config.load()
    emb = None
    if "--words-only" not in sys.argv:
        from core.embedder import get_embedder
        emb = get_embedder(config)
    q = " ".join(a for a in sys.argv[1:] if a != "--words-only") or "what camera do you use?"
    g = GraphMemory.from_config(config, emb)
    if not g.ready:
        sys.exit(f"no graph at {g.path} - build it with: python tools/graph_build.py")
    print(f"\n❓ {q}")
    print(g.block(q))
    print()
