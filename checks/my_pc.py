#!/usr/bin/env python
"""Is everything on THIS PC all right? It only looks, and nothing goes online.

  python checks/my_pc.py            the card, Ollama, her memory, every address, the graph, the cabinet, the clipboard
  python checks/my_pc.py --think    does Qwen pick better if he may think for 20 seconds first? 12 made-up questions, both ways
  python checks/my_pc.py --think 10 the same with 10 seconds. 0 = only with thinking off, and that takes a few seconds

It opens only what Winter already reads: her own databases, your chat file, and the notes she already knows.
check_all.py tests the code. This one tests your PC.
"""
import argparse
import contextlib
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "decision-model-branch")]
import paths                                                 # noqa: F401  it makes everything else findable
import S5_pick

OK, WARN, BAD = "✅", "⚠️ ", "❌"
# (question, lines, the right ones). Made up, and made hard: lines on the same topic, jokes, someone else, the wrong time
QUIZ = [
    ("do you like soda?", ["who left a soda on the desk", "soda is my favorite drink", "the soda machine is broken again", "water is fine too"], {2}),
    ("do you like olives?", ["i had olives before and it tasted awful", "olives are green", "my brother eats olives all day", "pizza with extra cheese please"], {1}),
    ("what is your favorite color?", ["the red one is sold out", "my cousin only wears black", "green, always been green", "color settings are in the menu"], {3}),
    ("do you have a pet?", ["the neighbors dog is loud", "i want a cat one day", "that pet store closed", "nice dog"], set()),
    ("what do you do for work?", ["i fix bikes at a small shop", "work was long today", "that doesnt work", "he works at a bank"], {1}),
    ("have you been to japan?", ["japan looks so cool in that movie", "never been to japan but i want to go", "she flew to japan last week", "japanese food is great"], {2}),
    ("do you play guitar?", ["i sold my guitar years ago, dont play anymore", "that guitar solo was crazy", "play the next song", "he plays drums"], {1}),
    ("what did you eat yesterday?", ["im so hungry", "yesterday was fun", "had leftover soup last night", "what did you eat"], {3}),
    ("do you like horror movies?", ["that movie was a horror to edit", "cant do scary movies, i never sleep after", "horror is a genre", "the cinema is far"], {2}),
    ("how old is your car?", ["my car is from 2009", "cars are expensive", "old songs are better", "the car wash is open"], {1}),
    ("do you drink coffee?", ["coffee shop on 5th is closed", "i quit coffee in march, only tea now", "coffee colored paint", "drink some water"], {2}),
    ("what time do you wake up?", ["wake up chat", "time flies", "whats the time there", "that woke me up lol"], set()),
]


def line(sign, what, more="", fix=""):
    print(f"{sign} {what}" + (f"   {more}" if more else "") + (f"\n      do this: {fix}" if fix and sign != OK else ""), flush=True)
    return sign


def tried(what, do):
    """One broken check never stops the others."""
    try:
        return do()
    except KeyboardInterrupt:
        raise
    except (Exception, SystemExit) as e:
        return line(BAD, what, f"{type(e).__name__}: {str(e)[:160]}")


def the_card():
    import torch
    if not torch.cuda.is_available():
        return line(BAD, "The graphics card", "Python can't use it, so searching is slow", "nvidia-smi   (no table? then the NVIDIA driver is missing)")
    free, all_ = torch.cuda.mem_get_info()
    return line(OK, "The graphics card", f"{torch.cuda.get_device_name(0)}, {free / 1e9:.1f} of {all_ / 1e9:.1f} GB free")


def qwen(config):
    from core.llm_ollama import OllamaLLM
    llm = OllamaLLM(config.model_name, num_ctx=config.num_ctx, think=False, timeout=180, warm_up=False)
    names = [str(m.get("model") or m.get("name")) for m in llm.client.list()["models"]]
    if config.model_name not in names:
        return line(BAD, "Qwen", f"{config.model_name} isn't on this PC", f"ollama pull {config.model_name}")
    llm.warm_up()
    q, lines, right = QUIZ[0]
    t = time.time()
    what, got = S5_pick.pick(q, lines, llm, "viewer1")
    took, on = time.time() - t, 1.0
    for m in llm.client.ps()["models"]:
        if str(m.get("model") or m.get("name")) == config.model_name and m.get("size"):
            on = (m.get("size_vram") or 0) / m["size"]
    if what == S5_pick.SILENT:
        return line(BAD, "Qwen", "he didn't answer with a number", "paste this to Claude")
    line(OK if {n + 1 for n in got} == right else WARN, "Qwen picks", f"{config.model_name}, {took:.1f}s, " + ("the right line" if {n + 1 for n in got} == right else "but not the right line in an easy test"))
    return line(OK if on > 0.99 else WARN, "Qwen is on the graphics card", f"{on:.0%} of him" + ("" if on > 0.99 else ". The rest is on the processor, and that's slower"), "close games and other AI programs, then: ollama stop " + config.model_name)


def small_models(config):
    from huggingface_hub import try_to_load_from_cache
    lost = [m for m in (config.embedding_model, "Qwen/Qwen3-Reranker-0.6B") if not Path(m).exists() and not isinstance(try_to_load_from_cache(m, "config.json"), str)]
    return line(BAD if lost else OK, "The two small models", "not here: " + ", ".join(lost) if lost else "both are here", "bash setup.sh")


def memory(config):
    from storage.evidence_store import EvidenceStore
    n = len(EvidenceStore(config).rows)
    return line(OK if n else BAD, "Her memory", f"{n:,} of your messages", "CONTEXT.md, part 2")


def addresses():
    """Opens every address and compares it with the real file."""
    from test_stack.brain.callosum import AddressBook
    file = ROOT / "test_stack" / "brain_data" / "addresses.db"
    if not file.exists():
        return line(BAD, "The addresses", "there are none yet", "CONTEXT.md, part 2")
    book = AddressBook(file)
    files = book.db.execute("SELECT DISTINCT f.path, f.kind FROM files f JOIN pieces p ON p.file=f.no WHERE f.no>0 AND p.alive=1").fetchall()
    gone = [(Path(p), kind) for p, kind in files if not Path(p).exists()]
    for kind, name in (("messages", "Your chat file"), ("notes", "Your notes")):
        lost, all_ = [p for p, k in gone if k == kind], [p for p, k in files if k == kind]
        if not all_:
            line(WARN, name, "none")
        elif lost:
            line(BAD, name, f"{len(lost)} of {len(all_)} aren't where she thinks they are, like {lost[0]}",
                 f"python test_stack/setup_brain.py --messages PATH/{lost[0].name}" if kind == "messages" else 'python test_stack/setup_brain.py --only-notes --notes "PATH/to/your/notes"')
        else:
            line(OK, name, f"{len(all_)} file{'s' * (len(all_) != 1)}, all there")
    right, total, bad = book.verify()
    return line(OK if total and not bad else BAD, "Every address opened", f"{right:,} of {total:,} show the right words", "fix the files above first, then run this again" if gone else "paste this to Claude")


def graph(config):
    from graph_memory.graph_block import GraphMemory
    g = GraphMemory.from_config(config, None)
    return line(OK if g.ready else BAD, "The graph", f"{g.size['facts']:,} facts, {g.size['things']:,} things" if g.ready else "not there", "python tools/graph_build.py")


def cabinet(config):
    p = Path(config.cabinet_path).expanduser()
    n = len(list(p.rglob("*.*"))) if p.is_dir() else 0
    return line(OK if n else WARN, "The cabinet", f"{n} files" if n else f"not in {p}. She works without it, with one part of the stack less", "put your localjev folder back in your home folder")


def pickers():
    from picker import P1_choose
    name = P1_choose.chosen()
    if not name:
        return line(OK, "Who picks", "Qwen alone, nothing goes online")
    key = bool(P1_choose.key_of(name))
    return line(OK if key else WARN, "Who picks", f"{P1_choose.SERVICES[name].NAME}" + (" and Qwen" if P1_choose.with_qwen() else " alone") + (". The key is there (not tried, that would go online)" if key else ", but there's no key, so Qwen does it"), "type /picker in Winter")


def clipboard():
    import os
    import shutil
    way = next((x for x in ("clip.exe", "xclip", "xsel") if shutil.which(x)), "") or ("wl-copy" if shutil.which("wl-copy") and os.environ.get("WAYLAND_DISPLAY") else "") \
        or ("Ghostty does it" if os.environ.get("TERM_PROGRAM", "").lower() == "ghostty" else "")
    return line(OK if way else WARN, "The clipboard, for her prompts", way or "she can't reach it", "sudo apt install -y xclip")


class Thinker:
    """Qwen thinks for a few seconds. Then he's cut off, and picks a number from what he has so far. His thoughts are thrown away."""
    def __init__(self, thinks, quick, seconds, room=2500):
        self.thinks, self.quick, self.seconds, self.room = thinks, quick, seconds, room
        self.thought = self.cut = 0

    def chat_json(self, messages, schema, max_tokens=60, temperature=0.0):
        start, thoughts, done = time.time(), "", False
        parts = self.thinks._call(messages=messages, stream=True, options=self.thinks._options(temperature, self.room))
        try:
            for part in parts:
                thoughts += part["message"].get("thinking") or ""
                done = bool(part["message"].get("content"))  # he's done thinking and starts to answer
                if done or time.time() - start >= self.seconds:
                    break
        finally:
            getattr(parts, "close", lambda: None)()          # Ollama stops too
        self.thought += bool(thoughts.strip())
        self.cut += not done
        if thoughts.strip():
            last = messages[-1]
            messages = messages[:-1] + [last | {"content": f"{last['content']}\n\nYour thoughts so far:\n{thoughts[-5000:]}\n\nTime is up. Decide now."}]
        return self.quick.chat_json(messages, schema, max_tokens=max_tokens, temperature=temperature)


def quiz(llm, name):
    """(how many right, seconds for one, how many without an answer, [what he picked, or None])"""
    good, silent, picks = 0, 0, []
    t = time.time()
    for n, (q, lines, right) in enumerate(QUIZ, 1):
        print(f"\r   thinking {name}: question {n} of {len(QUIZ)}, {good} right so far   ", end="", flush=True)
        what, got = S5_pick.pick(q, lines, llm, "viewer1")
        silent += what == S5_pick.SILENT
        picks.append(None if what == S5_pick.SILENT else {x + 1 for x in got})
        good += picks[-1] == right
    secs = (time.time() - t) / len(QUIZ)
    print(f"\r   thinking {name}: {good} of {len(QUIZ)} right, {secs:.1f}s for one pick" + (f", {silent} without an answer" if silent else "") + " " * 20, flush=True)
    return good, secs, silent, picks


def show(picks):
    """Every question, and what he picked. picks = {"thinking off": [...], "thinking on": [...]}. All the lines only show when one was wrong."""
    say = lambda x, lines: "no answer" if x is None else "none of them fits" if not x else " and ".join(f'"{lines[n - 1]}"' for n in sorted(x))
    out = []
    for n, (q, lines, right) in enumerate(QUIZ):
        wrong = {name: p[n] for name, p in picks.items() if p[n] != right}
        out.append(f"{BAD if wrong else OK} {n + 1:2}. {q}   {say(right, lines)}")
        if wrong:
            out += [f"          {k}. {x}" + ("   <- right" if k in right else "") for k, x in enumerate(lines, 1)]
            out += [f"      {name} picked: {say(p, lines)}" for name, p in wrong.items()]
    return "\n".join(out)


def think(config, seconds):
    import io
    from core.llm_ollama import OllamaLLM
    print(f"{len(QUIZ)} made-up questions, with thinking off.\n" if not seconds else f"{len(QUIZ)} made-up questions, first with thinking off, then with {seconds} seconds to think. That's {len(QUIZ) * (seconds + 3) // 60 + 1} minutes at most, if he fits on the card.\n")
    with contextlib.redirect_stdout(io.StringIO()):
        quick, thinks = (OllamaLLM(config.model_name, num_ctx=config.num_ctx, think=on, timeout=120, warm_up=not on) for on in (False, True))
    off = quiz(quick, "off")
    if not seconds:
        print("\n" + show({"thinking off": off[3]}))
        return
    thinker = Thinker(thinks, quick, seconds)
    on = quiz(thinker, "on")
    print("\n" + show({"thinking off": off[3], "thinking on": on[3]}))
    print(f"\nHe was cut off {thinker.cut} of {len(QUIZ)} times. The other times he was done by himself.")
    more = on[0] - off[0]
    print("This test says nothing: he didn't really think." if thinker.thought < len(QUIZ) / 2 else
          "Thinking helped here. Paste this to Claude, then we test it on your real questions." if more >= 3 else
          "Too close to call. It's only 12 questions, so 1 or 2 more is luck." if more > 0 else "Thinking didn't help here, so off stays the best choice.")
    print("Nothing was switched.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--think", nargs="?", type=int, const=20, metavar="SECONDS")
    args = ap.parse_args()
    from core.config import Config
    config = Config.load()
    try:
        bad = look(config, args.think)
    finally:                                                 # also after Ctrl+C: leave the card empty, so Winter fits when she starts
        import room
        with contextlib.suppress(Exception):
            room.unload({config.model_name})
    sys.exit(bool(bad))


def look(config, seconds):
    if seconds is not None:
        think(config, max(0, seconds))
        return 0
    signs = [tried(what, do) for what, do in (
        ("The graphics card", the_card), ("Qwen", lambda: qwen(config)), ("The two small models", lambda: small_models(config)), ("Her memory", lambda: memory(config)),
        ("The addresses", addresses), ("The graph", lambda: graph(config)), ("The cabinet", lambda: cabinet(config)), ("Who picks", pickers), ("The clipboard", clipboard))]
    bad = signs.count(BAD)
    print(f"\n{'❌ ' + str(bad) + ' to fix. Paste this to Claude if the fix does not work' if bad else '✅ Your PC is ready for Winter'}")
    return bad


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nStopped. Nothing was changed.")
