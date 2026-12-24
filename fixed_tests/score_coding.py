#!/usr/bin/env python
"""Coding test: the model writes code, the code gets RUN, and running it decides the score.

  python fixed_tests/score_coding.py                                   -> Winter's local model
  python fixed_tests/score_coding.py --model openrouter/SOME/MODEL     -> an online model
  python fixed_tests/score_coding.py --type fix                        -> one type only

Online needs a key first:  export OPENROUTER_API_KEY=your_key   (never put it in a file here)

The model's code runs on your computer, in a throwaway folder, for 10 seconds at most and without your
keys. That is not a locked box, so only test models you would trust to write code for you.
"""
import argparse
import json
import os
import re
import secrets
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from fixed_tests import scoreboard
from fixed_tests.coding_tasks import TASKS

SYSTEM = ("You are a careful Python programmer. Reply with code only, no explanation. "
          "Use only the Python standard library.")


class ModelError(Exception):
    """The model never answered. Not counted as a wrong answer."""


# ---------- models: ask(messages) -> (text, tokens) ----------
class Local:
    def __init__(self, name=None):
        from core.config import Config
        from core.llm_ollama import OllamaLLM
        c = Config.load(str(ROOT / "config.json"))
        self.name = name or c.model_name
        self.llm = OllamaLLM(self.name, num_ctx=c.num_ctx, think=c.think, timeout=max(c.llm_timeout, 300))

    def ask(self, messages, schema=None):
        extra = {"format": schema} if schema else {}          # schema = the reply can only have this shape
        try:
            r = self.llm._call(messages=messages, stream=False, options=self.llm._options(0.0, 1500), **extra)
        except Exception as e:
            raise ModelError(str(e)[:200])
        return r["message"]["content"], (r.get("prompt_eval_count") or 0) + (r.get("eval_count") or 0)


class OpenRouter:
    URL = "https://openrouter.ai/api/v1/chat/completions"

    def __init__(self, name, url=None, wait=20):
        self.name, self.url, self.wait = name, url or self.URL, wait
        self.key = os.environ.get("OPENROUTER_API_KEY", "")
        if not self.key:
            sys.exit("No key found. Run this first:  export OPENROUTER_API_KEY=your_key")

    def ask(self, messages, schema=None):                     # not every online model can lock the shape
        body = json.dumps({"model": self.name, "messages": messages, "temperature": 0, "max_tokens": 6000}).encode()
        for attempt in range(3):
            req = urllib.request.Request(self.url, data=body, headers={
                "Authorization": f"Bearer {self.key}", "Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=180) as r:
                    data = json.load(r)
            except urllib.error.HTTPError as e:
                if e.code in (429, 502, 503) and attempt < 2:      # busy: wait and try again
                    time.sleep(self.wait)
                    continue
                raise ModelError(f"HTTP {e.code}: {e.read().decode(errors='replace')[:200]}")
            except (OSError, ValueError) as e:
                raise ModelError(str(e)[:200])
            if not data.get("choices"):
                raise ModelError(str(data.get("error", "empty reply"))[:200])
            return (data["choices"][0]["message"].get("content") or "",
                    (data.get("usage") or {}).get("total_tokens", 0))


# ---------- prompt in, files out ----------
def prompt(task):
    parts = [task["ask"], ""]
    names = list(task["files"])
    for name in names:
        if task["files"][name]:
            parts += [f"FILE: {name}", "```python", task["files"][name].rstrip(), "```", ""]
    parts += ["It must pass this:", "```python", task["examples"], "```", ""]
    if len(names) == 1:
        parts.append(f"Reply with the whole {names[0]} in ONE ```python block.")
    else:
        parts.append("Reply with each file you change, whole, like this:\nFILE: name.py\n```python\n(code)\n```")
    return "\n".join(parts)


def read_files(text, task):
    """Pull the code out of a reply. Returns {} if there isn't any."""
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)
    names = list(task["files"])
    found = {}
    last = 0
    blocks = list(re.finditer(r"```[ \t]*(?:python|py)?[ \t]*\r?\n(.*?)(?:```|\Z)", text, flags=re.S | re.I))
    for m in blocks:
        before = text[last:m.start()]
        last = m.end()
        label = [n for n in names if n in before[-120:]]
        if not label:                                             # some models put the name inside the block
            label = [n for n in names if n in m.group(1).split("\n", 1)[0]]
        if label:
            found[label[-1]] = m.group(1)
        elif len(names) == 1:
            found[names[0]] = m.group(1)
    if not found and not blocks and len(names) == 1 and re.search(r"^(def|class|import|from) ", text, flags=re.M):
        found[names[0]] = text                                    # plain code with no block around it
    return {n: c for n, c in found.items() if c.strip()}


def run_checks(task, files, checks, timeout=10):
    """Run the code against the checks. Returns (passed, exact error)."""
    done = "done-" + secrets.token_hex(8)       # printed only if every check ran, so quitting early can't pass
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        for name, code in {**task["files"], **files}.items():
            Path(d, name).write_text(code, encoding="utf-8")
        head = f"import sys; sys.path.insert(0, {d!r}); ORIGINAL = {task['files']!r}\n"
        Path(d, "checks.py").write_text(head + checks + f"\nprint({done!r})\n", encoding="utf-8")
        env = {k: os.environ[k] for k in ("PATH", "SYSTEMROOT", "LANG") if k in os.environ}   # no keys
        env.update(HOME=d, USERPROFILE=d, TEMP=d, TMP=d)
        try:
            r = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", "checks.py"], cwd=d, env=env, timeout=timeout,
                               capture_output=True, text=True, encoding="utf-8", errors="replace",
                               stdin=subprocess.DEVNULL)
        except subprocess.TimeoutExpired:
            return False, f"It ran for {timeout} seconds and never finished."
        if r.returncode == 0 and done in r.stdout:
            return True, ""
        err = r.stderr.strip().replace(d + os.sep, "") or "The code quit before the checks finished."
        return False, err[-1200:]


def solve(task, model, potions=1):
    """One task: answer, check, heal at most `potions` times, then the hidden checks."""
    msgs = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt(task)}]
    tokens, err = 0, ""
    for attempt in range(potions + 1):
        try:
            text, used = model.ask(msgs)
        except ModelError as e:
            return {"outcome": "error", "tokens": tokens, "note": str(e)}
        tokens += used
        files = read_files(text, task)
        ok, err = run_checks(task, files, task["examples"]) if files else (False, "No code block found in the reply.")
        if ok:
            good, hidden_err = run_checks(task, files, task["hidden"])
            if good:
                return {"outcome": "right_healed" if attempt else "right", "tokens": tokens, "note": ""}
            return {"outcome": "silent_wrong", "tokens": tokens, "note": hidden_err.split("\n")[-1][:200]}
        msgs += [{"role": "assistant", "content": text},
                 {"role": "user", "content": f"That failed with this exact error:\n{err}\n\n"
                                             "Fix only what broke. Reply in the same format."}]
    return {"outcome": "caught", "tokens": tokens, "note": err.split("\n")[-1][:200]}


WORDS = {"right": "✅ right", "right_healed": "🧪 healed", "caught": "🛑 failed, and she knows it",
         "silent_wrong": "❌ SILENT WRONG", "error": "⏭️  no answer"}


def run(tasks, model, potions=1):
    items, dead = {}, 0
    for n, t in enumerate(tasks, 1):
        t0 = time.time()
        r = solve(t, model, potions)
        items[t["id"]] = {"type": t["type"], "expect": t["version"], **r}
        print(f"{n:2}/{len(tasks)} {t['id']:16} {WORDS[r['outcome']]}  {time.time() - t0:.0f}s"
              + (f"\n      {r['note']}" if r["note"] else ""), flush=True)
        dead = dead + 1 if r["outcome"] == "error" else 0
        if dead == 2:
            print("\nThe model failed to answer twice in a row, so I stopped here.")
            break
    return items


def pick_model(name):
    if name and name.startswith("openrouter/"):
        model = OpenRouter(name[len("openrouter/"):])
        if model.name == "free":            # its full name really is openrouter/free
            model.name = "openrouter/free"
        return model
    try:
        return Local(name)
    except Exception as e:
        sys.exit(f"Couldn't reach Ollama: {e}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", help="an Ollama model, or openrouter/NAME. Default: the one in config.json")
    ap.add_argument("--type", choices=sorted({t["type"] for t in TASKS}))
    ap.add_argument("--potions", type=int, default=1, help="repairs allowed per task (default 1)")
    args = ap.parse_args()
    tasks = [t for t in TASKS if args.type in (None, t["type"])]

    model = pick_model(args.model)
    print(f"\nTesting {model.name} on {len(tasks)} coding tasks\n")
    items = run(tasks, model, args.potions)
    c = Counter(it["outcome"] for it in items.values())
    used = sum(it["tokens"] for it in items.values())
    good = c["right"] + c["right_healed"]
    print(f"\nRight first try: {c['right']}    Healed by the potion: {c['right_healed']}"
          f"    Tokens per right answer: {used // good if good else '-'}")
    scoreboard.finish("coding", f"{model.name} (potions {args.potions})", items, {"tokens": used})


if __name__ == "__main__":
    main()
