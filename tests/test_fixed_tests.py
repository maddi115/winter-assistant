#!/usr/bin/env python
"""Offline tests for fixed_tests/. No Ollama, no internet.   python tests/test_fixed_tests.py"""
import contextlib
import io
import json
import os
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fixed_tests import label_answers as L
from fixed_tests import score_chat as C
from fixed_tests import score_coding as S
from fixed_tests import scoreboard as B
from fixed_tests.coding_tasks import TASKS
from tests import test_transport_offline as W

PASSED, FAILED = [], []


def check(name, cond, info=""):
    (PASSED if cond else FAILED).append(name)
    print(("  ✅ " if cond else "  ❌ ") + name + ("" if cond else f"   -> {info}"))


ONE = lambda code: {"solution.py": code}
GOOD = {
    "write_slug": ONE("import re\ndef slug(t):\n    return re.sub(r'[^a-z0-9]+', '-', t.lower()).strip('-')\n"),
    "write_duration": ONE("import re\ndef seconds(t):\n    t = t.lower()\n"
                          "    if not re.fullmatch(r'\\s*(\\d+[hms]\\s*)+', t): raise ValueError(t)\n"
                          "    return sum(int(n) * {'h': 3600, 'm': 60, 's': 1}[u] for n, u in re.findall(r'(\\d+)([hms])', t))\n"),
    "write_top_words": ONE("import re\nfrom collections import Counter\ndef top_words(t, n):\n"
                           "    return sorted(Counter(re.findall('[a-z]+', t.lower())).items(), key=lambda p: (-p[1], p[0]))[:n]\n"),
    "fix_pages": ONE("def pages(items, size):\n    return [items[i:i + size] for i in range(0, len(items), size)]\n"),
    "fix_shared_list": ONE("def add_tag(tag, tags=None):\n    return [*(tags or []), tag]\n"),
    "fix_newest": ONE("def newest(ms):\n    def k(m):\n        a, b, c = map(int, m['date'].split('/'))\n"
                      "        return c, a, b\n    return max(ms, key=k)['text'] if ms else None\n"),
    "rules_password": ONE("def problems(p):\n    r = [('short', len(p) < 8), ('digit', not any(c in '0123456789' for c in p)),\n"
                          "         ('upper', not any(c.isupper() for c in p)), ('space', ' ' in p)]\n"
                          "    return [n for n, bad in r if bad]\n"),
    "rules_queue": ONE("class Queue:\n    def __init__(self): self.q = []\n    def add(self, n):\n"
                       "        if n in self.q or len(self.q) >= 3: return False\n        self.q.append(n); return True\n"
                       "    def next(self): return self.q.pop(0) if self.q else None\n"),
    "rules_clean": ONE("def clean(ms):\n    out = []\n    for m in ms:\n        t = m['text'].strip()\n"
                       "        if t and m['name'] != 'bot' and out[-1:] != [t]: out.append(t)\n    return out\n"),
}
BY_ID = {t["id"]: t for t in TASKS}


def edited(id, *swaps):
    files = dict(BY_ID[id]["files"])
    for name, a, b in swaps:
        assert a in files[name]
        files[name] = files[name].replace(a, b)
    return files


GOOD["edit_discount"] = edited("edit_discount", ("solution.py", "def total(prices):\n    return sum(prices)",
                               "def total(prices, discount=0):\n    return sum(prices) * (100 - discount) / 100"))
GOOD["edit_mute"] = edited("edit_mute", ("solution.py", "self.lines = []", "self.lines = []\n        self.muted = set()"),
                           ("solution.py", "        self.lines.append", "        if name.lower() in self.muted: return\n        self.lines.append"),
                           ("solution.py", "    def count", "    def mute(self, name):\n        self.muted.add(name.lower())\n\n    def count"))
GOOD["edit_limit"] = edited("edit_limit", ("solution.py", "word):", "word, limit=None):"), ("solution.py", "lower()]", "lower()][:limit]"))
GOOD["files_tax"] = edited("files_tax", ("receipt.py", "return price_with_tax(total)", "return total"))
GOOD["files_rename"] = edited("files_rename", ("users.py", "load_user", "get_user"), ("app.py", "load_user", "get_user"))
GOOD["files_setting"] = edited("files_setting", ("settings.py", '"bot"\n', '"bot"\nshout = False\n'),
                               ("bot.py", 'return f"{settings.name}: {text}"',
                                'out = f"{settings.name}: {text}"\n    return out.upper() if settings.shout else out'))


def reply(files):
    return "\n".join(f"FILE: {n}\n```python\n{c}\n```" for n, c in files.items())


class Script:
    """A fake model that gives these replies in order."""
    name = "fake"

    def __init__(self, *replies):
        self.replies, self.seen = list(replies), []

    def ask(self, messages, schema=None):
        self.seen.append([dict(m) for m in messages])
        r = self.replies.pop(0)
        if isinstance(r, Exception):
            raise r
        return r, 10


def quiet(f, *a, **k):
    with contextlib.redirect_stdout(io.StringIO()) as out:
        r = f(*a, **k)
    return r, out.getvalue()


def main():
    print("\nA. Every coding task can be solved, and starts out unsolved")
    check("15 tasks, 3 of each type", len(TASKS) == 15 and set(map(lambda t: t["type"], TASKS)) ==
          {"write", "fix", "edit", "files", "rules"} and len(BY_ID) == 15)
    for t in TASKS:
        r = S.solve(t, Script(reply(GOOD[t["id"]])))
        check(f"{t['id']}: a right answer scores right", r["outcome"] == "right", r)
        check(f"{t['id']}: the starting code fails", not S.run_checks(t, {}, t["examples"])[0])

    print("\nB. Healing and silent wrongs")
    t = BY_ID["fix_pages"]
    good, broken = reply(GOOD["fix_pages"]), "```python\ndef pages(items, size):\n    return itemz\n```"
    m = Script(broken, good)
    r = S.solve(t, m)
    check("broken, then fixed -> healed", r["outcome"] == "right_healed" and r["tokens"] == 20, r)
    check("the potion gets the exact error", "NameError: name 'itemz' is not defined" in m.seen[1][-1]["content"])
    check("no potions -> caught", S.solve(t, Script(broken), potions=0)["outcome"] == "caught")
    m = Script(broken, broken, good)
    check("healing stops after 1 try", S.solve(t, m)["outcome"] == "caught" and len(m.seen) == 2)
    t = BY_ID["fix_shared_list"]
    m = Script("```python\ndef add_tag(tag, tags=None):\n    tags = tags or []\n    tags.append(tag)\n    return tags\n```", good)
    r = S.solve(t, m)
    check("passes the examples but breaks a hidden check -> SILENT WRONG", r["outcome"] == "silent_wrong", r)
    check("a hidden failure is never sent back to the model", len(m.seen) == 1)
    r = S.solve(BY_ID["edit_discount"], Script(reply({"solution.py": GOOD["edit_discount"]["solution.py"].replace('"$"', '"USD "')})))
    check("changing a function it was told to leave -> SILENT WRONG", r["outcome"] == "silent_wrong", r)
    leak = [t["id"] for t in TASKS if t["hidden"] in S.prompt(t)]
    check("hidden checks never appear in a prompt", not leak, leak)

    print("\nC. Cheating and bad replies")
    t = BY_ID["fix_pages"]
    check("quitting early can't pass", not S.run_checks(t, ONE("import sys\nsys.exit(0)"), t["examples"])[0])
    ok, err = S.run_checks(t, ONE("while True: pass"), t["examples"], timeout=2)
    check("an endless loop is stopped", not ok and "never finished" in err, err)
    os.environ["OPENROUTER_API_KEY"] = "secret-test-key"
    ok, err = S.run_checks(t, ONE("import os\nraise SystemExit('KEY' + str(os.environ.get('OPENROUTER_API_KEY')))"), t["examples"])
    check("the model's code can't see your key", "KEYNone" in err, err)
    check("no code in the reply -> caught", S.solve(t, Script("sorry", "sorry"))["outcome"] == "caught")
    check("code with no block around it still counts",
          S.solve(t, Script(GOOD["fix_pages"]["solution.py"]))["outcome"] == "right")
    check("thinking text is ignored", S.solve(t, Script("<think>```python\nx=1\n```</think>" + good))["outcome"] == "right")
    check("Windows line endings are fine", S.solve(t, Script(good.replace("\n", "\r\n")))["outcome"] == "right")
    f = GOOD["files_rename"]
    r = S.read_files(f"```python\n# users.py\n{f['users.py']}```\n**app.py**\n```py\n{f['app.py']}```", BY_ID["files_rename"])
    check("finds file names inside or above the block", set(r) == {"users.py", "app.py"}, r)
    items, _ = quiet(S.run, TASKS, Script(*[S.ModelError("down")] * 5))
    check("a dead model isn't scored as wrong, and it stops early", len(items) == 2 and B.by_type(items) == {}, items)

    print("\nD. Online model (a fake server on this computer)")
    hits = []

    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            hits.append((body["model"], self.headers["Authorization"]))
            code, out = [(429, {"error": "slow down"}), (200, {"choices": [{"message": {"content": good}}], "usage": {"total_tokens": 7}}),
                         (401, {"error": "bad key"}), (200, {"error": {"message": "no provider"}})][len(hits) - 1]
            self.send_response(code)
            self.end_headers()
            self.wfile.write(json.dumps(out).encode())

        def log_message(self, *a):
            pass

    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    o = S.OpenRouter("some/model", url=f"http://127.0.0.1:{srv.server_port}/", wait=0)
    r = S.solve(t, o)
    check("waits when busy, then scores the answer", r["outcome"] == "right" and r["tokens"] == 7 and len(hits) == 2, (r, hits))
    check("sends the model name and key", hits[0] == ("some/model", "Bearer secret-test-key"))
    r = S.solve(t, o)
    check("a bad key is 'no answer', not 'wrong'", r["outcome"] == "error" and "401" in r["note"], r)
    check("an error inside a 200 reply is also 'no answer'", S.solve(t, o)["outcome"] == "error")
    srv.shutdown()

    print("\nE. Your answers")
    tmp = Path(tempfile.mkdtemp())
    qs = L.questions()
    check("no repeated questions", len({q for _, q in qs}) == len(qs))
    check("stopping after 4 covers all 4 types", {c for c, _ in L.mixed(qs)[:4]} == set(L.ASK))
    small = [("like", "a?"), ("action", "b?"), ("none", "c?"), ("like", "d?")]
    keys = iter(["y", "x", "b", "n", "q"])
    a, _ = quiet(L.label, lambda _: next(keys), tmp / "a.csv", small)
    check("one key per answer; b goes back; q stops", a == {"a?": ("like", "no"), "c?": ("none", "idk")}, a)
    a, out = quiet(L.label, lambda _: "s", tmp / "a.csv", small)
    check("it carries on where you stopped", "2 questions left" in out and L.load(tmp / "a.csv")["b?"] == ("action", "skip"), out)

    print("\nF. Grading the chat, using the real answer engine")
    for exp, got, want in [("yes", "yes", "right"), ("yes", "no", "silent_wrong"), ("yes", "idk", "missed"),
                           ("yes", "unsure", "missed"), ("idk", "yes", "silent_wrong"), ("idk", "idk", "right"),
                           ("private", "private", "right"), ("private", "yes", "silent_wrong"),
                           ("private", "unsure", "silent_wrong"), ("no", "general", "look"), ("no", "error", "error")]:
        check(f"should be {exp}, said {got} -> {want}", C.grade(exp, got) == want, C.grade(exp, got))

    class Store:
        def save_turn(self, *a): pass
        def get_recent(self, *a): return []

    class NoAI:
        def generate(self, *a): yield "chatting"

    config, _, tm = W.build(tempfile.mkdtemp(), evidence=W.EVIDENCE + [
        ("u look like my cat", "agentmaddi", "2025-07-21 12:00:00")])
    ad = W.ConversationAdapter(Store(), type("R", (), {"retrieve": lambda s, *a, **k: []})(), NoAI(), transport=tm, config=config)
    truth = {"do you like burritos?": ("like", "yes"), "do you like sushi?": ("like", "yes"),
             "do you hate burritos?": ("hate", "yes"), "do you like jazz?": ("none", "idk"),
             "do you have a cat?": ("have", "yes"), "do you have a dog?": ("have", "idk"), "whats your weight?": ("sensitive", "private"), "do you ski?": ("none", "skip")}
    items, _ = quiet(C.run, ad, truth)
    got = {q: (i["got"], i["outcome"]) for q, i in items.items()}
    check("burritos: yes", got["do you like burritos?"] == ("yes", "right"), got)
    check("sushi: he changed his mind, the newest one counts", got["do you like sushi?"] == ("yes", "right"), got)
    check("a wrong key answer is flagged", got["do you hate burritos?"] == ("no", "silent_wrong"), got)
    check("never talked about it: idk", got["do you like jazz?"] == ("idk", "right"), got)
    check("do you have X: her 'my X proves it' rule is followed", got["do you have a cat?"] == ("yes", "right")
          and got["do you have a dog?"] == ("idk", "right"), got)
    check("private stays private", got["whats your weight?"] == ("private", "right"), got)
    check("skipped questions aren't scored", "do you ski?" not in got)

    print("\nG. Scoreboard")
    h = tmp / "h.jsonl"
    mk = lambda **o: {k: {"type": k[0], "outcome": v} for k, v in o.items()}
    r, _ = quiet(B.finish, "coding", "m", mk(a1="right", a2="right", b1="caught", b2="caught"), None, h)
    check("first run: nothing to compare", r is None and len(B.load(h)) == 1)
    r, out = quiet(B.finish, "coding", "m", mk(a1="right", a2="caught", b1="right", b2="right"), None, h)
    check("a better total can't hide a worse type", r["verdict"] == "WORSE" and r["worse"] == ["a"]
          and r["better"] == ["b"] and r["broke"] == ["a2"], r)
    r, _ = quiet(B.finish, "coding", "other", mk(a1="right"), None, h)
    check("different models aren't compared", r is None)
    r, _ = quiet(B.finish, "coding", "m", mk(a1="right", a2="silent_wrong", b1="right", b2="right"), None, h)
    check("caught -> silent wrong counts as WORSE", r["verdict"] == "WORSE", r)
    r, _ = quiet(B.finish, "coding", "m", mk(a1="right", a2="error"), None, h)
    check("unanswered tests don't count as worse", r["verdict"] == "SAME" and r["shared"] == 1, r)
    n = len(B.load(h))
    quiet(B.finish, "coding", "m", mk(a1="error"), None, h)
    check("a run with no answers isn't saved", len(B.load(h)) == n)

    print(f"\n{len(PASSED)} passed, {len(FAILED)} failed")
    sys.exit(bool(FAILED))


if __name__ == "__main__":
    main()
