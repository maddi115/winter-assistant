"""GraphMemory: Winter's 5th result, shown under the answer (and the cabinet block).

Display only: nothing here changes Winter's answer or gets saved to chat history.
The block STACKS evidence - every piece is numbered, with labels saying how it relates
to the others (said later than [2], same session as [1], viewer1 said...). Nothing is hidden.
Colors: violet -> cyan for your words, dim for viewers'. ✓/✗ for every hop.

Try it:   python graph_memory/graph_block.py "what camera do you use?"
"""
import os
import sys
from datetime import datetime, timezone
from typing import Dict

COLOR = sys.stdout.isatty() and not os.environ.get("NO_COLOR")
VIOLET, CYAN = (170, 80, 255), (0, 230, 255)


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
                 min_support: int = 2, max_hops: int = 4, stack: int = 6, private_topics=None):
        from graph_memory.graph_store import GraphStore
        from graph_memory.graph_walk import GraphWalker
        self.path = os.path.expanduser(path or "")
        self.walker = None
        if not self.path or not os.path.exists(self.path):
            return
        self.store = GraphStore(self.path, read_only=True)
        self.walker = GraphWalker(self.store, embedder, model_name, match_min, min_support, max_hops, stack,
                                  private_topics)

    @classmethod
    def from_config(cls, config, embedder=None):
        return cls(getattr(config, "graph_path", ""), embedder, getattr(config, "embedding_model", ""),
                   getattr(config, "graph_match_min", 0.6), stack=getattr(config, "graph_stack", 6),
                   private_topics=getattr(config, "private_topics", []))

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

    def evidence(self, question: str):
        """Just the stacked pieces (numbered, labelled) - ready to hand to something else later."""
        return self.answer(question).get("evidence", [])

    def block(self, question: str) -> str:
        """The graph block under Winter's answer ("" if there's no graph)."""
        if not self.ready:
            return ""
        try:
            return render(self.answer(question))
        except Exception as e:
            return f"\n🕸️  {dim('graph · error: ' + str(e))}"


def session_name(sid) -> str:
    """'helgascreator:2025-07-17:3' -> 'helgascreator · 2025-07-17'"""
    if not sid:
        return ""
    parts = str(sid).split(":")
    return " · ".join(parts[:2]) if len(parts) >= 2 else str(sid)


def render(r: Dict) -> str:
    ev = r.get("evidence", [])
    head = "graph · " + (f"{len(ev)} pieces" if ev else "✗ nothing")
    sessions = {e["session"] for e in ev if e.get("session")}
    if sessions:
        head += f" · {len(sessions)} session{'s' if len(sessions) > 1 else ''}"
    if r.get("words"):
        head += " · " + " ".join(f"{w} {'✓' if ok else '✗'}" for w, ok in r["words"])
    if r.get("reason"):
        head += f" · {r['reason']}"
    lines = [f"\n🕸️  {dim(head)}"]
    path = r.get("path")
    if path:
        steps = path["steps"]
        chain = f"[{steps[0][0]}]" + "".join(f" —{why}→ [{n}]" for n, _, why in steps[1:])
        cover = " ".join(f"{w} ✓" for w in path["covered"]) + "".join(f" {w} ✗" for w in path["missing"])
        lines.append(f"   {violet_cyan(' hop ')} {dim(chain + ' · covers ' + cover)}")
    for e in ev:
        when = day(e["said_at"]) if e["said_at"] >= 0 else e["source"]
        where = str(e.get("session") or "").split(":")[0]          # the channel (the date is already shown)
        meta = " · ".join([when] + ([where] if where and e["kind"] == "fact" else []) + e["labels"])
        if e["kind"] == "fact":
            text = violet_cyan(" " + e["text"] + " ")
        else:
            text = dim(f" {e['who']}: {e['text']} ")
        lines.append(f"   [{e['n']}]{text}  {dim(meta)}")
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
