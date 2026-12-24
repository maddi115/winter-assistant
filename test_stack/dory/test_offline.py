#!/usr/bin/env python
"""Offline tests for the Dory experiment, with a pretend Dory. No downloads.   python test_stack/dory/test_offline.py"""
import json
import os
import sys
import tempfile
from pathlib import Path

TMP = Path(tempfile.mkdtemp())
os.environ["DORY_HOME"] = str(TMP / "dory-test")
ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from fixed_tests import scoreboard
from fixed_tests.coding_tasks import TASKS
from fixed_tests.score_coding import ModelError
from test_stack.dory import COMMIT, HOME, MARK, MODEL, SERVER, remove_dory, setup_dory, test_dory
from test_stack.dory.server import Dory
from tests.test_fixed_tests import quiet

PASSED, FAILED = [], []

FAKE = f"""#!{sys.executable}
import json, sys, time
sys.path.insert(0, {str(ROOT)!r})
from http.server import BaseHTTPRequestHandler, HTTPServer
args = sys.argv
if "broken" in args[args.index("-m") + 1]:
    print("error: failed to load model: unknown architecture"); sys.exit(1)
from tests.test_fixed_tests import BY_ID, GOOD, reply
class H(BaseHTTPRequestHandler):
    def out(self, o):
        b = json.dumps(o).encode(); self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self): self.out({{"status": "ok"}})
    def do_POST(self):
        d = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        open(args[args.index("-m") + 1] + ".log", "a").write(json.dumps({{"args": args[1:], "body": d}}) + "\\n")
        if "response_format" in d: return self.out({{"choices": [{{"message": {{"content": '{{"ok": true}}'}}}}]}})
        i = next(k for k, t in BY_ID.items() if t["ask"] in d["messages"][1]["content"])
        text = "no code, sorry" if i == "fix_pages" else reply(GOOD[i])
        self.out({{"choices": [{{"message": {{"content": text, "reasoning_content": "hmm"}}}}], "usage": {{"total_tokens": 100}}}})
    def log_message(self, *a): pass
HTTPServer(("127.0.0.1", int(args[args.index("--port") + 1])), H).serve_forever()
"""


def check(name, cond, info=""):
    (PASSED if cond else FAILED).append(name)
    print(("  ✅ " if cond else "  ❌ ") + name + ("" if cond else f"   -> {info}"))


def says(f, *a, **k):
    """Everything a function says when it stops with a message."""
    try:
        _, out = quiet(f, *a, **k)
        return out
    except SystemExit as e:
        return str(e)


def main():
    fake, model = TMP / "llama-server", TMP / "model.gguf"
    fake.write_text(FAKE)
    fake.chmod(0o755)

    print("\nA. Running Dory")
    HOME.mkdir(parents=True)
    with Dory(2, True, fake, model, 8197, 30) as d:
        items, secs = quiet(test_dory.run, d, live=False)[0]
        check("Dory can give locked-shape JSON, like Winter's model", d.chat_json([{"role": "user", "content": "x"}], {"type": "object"}) == '{"ok": true}')
        proc = d.proc
    check("it scores all 15 tasks", len(items) == 15 and items["write_slug"]["outcome"] == "right" and items["fix_pages"]["outcome"] == "caught", items)
    check("it's always stopped afterwards", proc.poll() is not None)
    seen = [json.loads(x) for x in (TMP / "model.gguf.log").read_text().splitlines()]
    a, body = seen[0]["args"], seen[0]["body"]
    check("the loops are set", "dory2.num_loops=int:2" in " ".join(a))
    check("only this PC can reach it", a[a.index("--host") + 1] == "127.0.0.1")
    check("thinking on: NVIDIA's settings and room to think", body["temperature"] == 1.0 and body["max_tokens"] == 9000
          and body["chat_template_kwargs"] == {"enable_thinking": True} and a[a.index("--reasoning") + 1] == "on")
    with Dory(2, False, fake, model, 8198, 30) as d:
        d.ask([{"role": "user", "content": "x"}], {"type": "object"})
    last = json.loads((TMP / "model.gguf.log").read_text().splitlines()[-1])
    check("thinking off: no randomness, same as Qwen's test", last["body"]["temperature"] == 0 and last["body"]["chat_template_kwargs"] == {"enable_thinking": False})
    try:
        with Dory(2, False, fake, TMP / "broken.gguf", 8199, 30):
            said = "started?"
    except ModelError as e:
        said = str(e)
    check("if it can't start, it shows why", "unknown architecture" in said, said)

    print("\nB. Comparing with Qwen")
    ver = {t["id"]: t["version"] for t in TASKS}
    qwen = {i: {"type": "x", "outcome": "right", "expect": v, "tokens": 1} for i, v in ver.items()}
    old = {i: {**x, "expect": None} for i, x in qwen.items()}
    mk = lambda items, model="qwen3.5:9b (potions 1)": {"suite": "coding", "model": model, "items": items}
    check("it uses Qwen's newest run with today's wording", test_dory.rival([mk(qwen), mk(old), mk({}, "qwen3.5:4b (potions 1)")]) == qwen)
    check("an old-wording run isn't used", test_dory.rival([mk(old)]) is None)
    check("the verdict is fair about luck", "WINS" in test_dory.verdict(11, 14, "x") and "Qwen WINS" in test_dory.verdict(14, 11, "x")
          and "Too close" in test_dory.verdict(13, 14, "x") and "Too close" in test_dory.verdict(13, 13, "x"))
    test_dory.SERVER, test_dory.MODEL = fake, model
    model.write_text("x")
    scoreboard.HISTORY = TMP / "history.jsonl"
    scoreboard.save(mk(qwen))
    real, test_dory.Dory = test_dory.Dory, lambda l, t, seed=1: Dory(l, t, fake, model, 8200 + l + t, 30, seed)
    argv, sys.argv = sys.argv, ["x"]
    out = says(test_dory.main)
    sys.argv, test_dory.Dory = argv, real
    check("the whole test runs and saves 3 settings", out.count("🐟") == 3 and len(scoreboard.load()) == 4 and "Too close" in out, out)

    print("\nC. Setup")
    S = setup_dory
    keep = {n: getattr(S, n) for n in ("find_nvcc", "gpu", "run", "check", "code", "build")}
    S.gpu, S.find_nvcc = lambda: ("Fake GPU", "86"), lambda: None
    check("no CUDA toolkit: says so, installs nothing", "CUDA toolkit isn't installed" in says(S.check))
    S.gpu = lambda: (None, None)
    check("no GPU: says so", "can't see an NVIDIA GPU" in says(S.check))
    out = says(S.run, [sys.executable, "-c", "print('boom: real reason'); raise SystemExit(3)"])
    check("a failed step shows its last lines", "boom: real reason" in out and "Paste this to Claude" in out, out)
    S.run = lambda *a, **k: None
    SERVER.parent.parent.parent.mkdir(parents=True)
    check("a different version of the code is never built", "isn't the exact version" in says(S.code))
    calls = []
    S.run = lambda cmd, cwd=None, env=None: calls.append([str(c) for c in cmd])
    S.build("86", "/usr/bin/nvcc", "cmake")
    check("it builds for your GPU, 4 jobs at most", "-DCMAKE_CUDA_ARCHITECTURES=86" in calls[0] and int(calls[1][-1]) <= 4, calls)
    check("it's pinned to one exact version", len(COMMIT) == 40)
    real_run, real_which = S.subprocess.run, S.shutil.which
    S.subprocess.run = lambda *a, **k: type("R", (), {"stdout": "9\n"})()
    S.shutil.which = lambda x: None
    check("old compiler: says what to install", "sudo apt install -y g++-10" in says(S.newer_compiler))
    S.shutil.which = lambda x: "/usr/bin/g++-10" if x == "g++-10" else None
    calls.clear()
    S.build("86", "/usr/bin/nvcc", "cmake")
    used = [x for x in calls[0] if "CXX_COMPILER_LAUNCHER" in x]
    check("newer compiler installed: it's used", used and '"/usr/bin/g++-10"' in Path(used[0].split("=")[1]).read_text(), calls)
    S.subprocess.run = lambda *a, **k: type("R", (), {"stdout": "13\n"})()
    check("a new enough compiler is left alone", S.newer_compiler() is None)
    S.subprocess.run, S.shutil.which = real_run, real_which

    check("a folder that isn't ours is left alone", "already has other files" in says(S.main) and "won't touch it" in says(remove_dory.main))
    import shutil
    shutil.rmtree(HOME)
    HOME.mkdir()
    big = HOME / S.HF_FILE

    def pretend(cmd, cwd=None, env=None):
        if "Q6_K" in cmd:
            Path(cmd[2]).write_bytes(b"small")
    S.run, S.check, S.code, S.build = pretend, lambda: ("Fake GPU", "86", "nvcc", "cmake"), lambda: None, lambda *a: None
    MARK.write_text("x")
    big.write_bytes(b"big")
    out = says(S.main)
    check("setup ends with a small model, and the 8 GB one is gone", "Dory is ready" in out and MODEL.exists() and not big.exists(), out)
    check("running it again skips what's done", "Dory is ready" in says(S.main))
    for n, f in keep.items():
        setattr(S, n, f)

    print("\nD. Removing")
    says(remove_dory.main, lambda _: "n")
    check("only 'yes' deletes", MARK.exists())
    out = says(remove_dory.main, lambda _: "yes")
    check("yes deletes the folder, and only that", not HOME.exists() and TMP.exists() and "Deleted" in out)
    check("nothing there: says so", "Nothing to delete" in says(remove_dory.main))

    print(f"\n{len(PASSED)} passed, {len(FAILED)} failed")
    sys.exit(bool(FAILED))


if __name__ == "__main__":
    main()
