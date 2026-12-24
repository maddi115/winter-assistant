"""Code checker: turns each rule in a request into a small test, runs it, and heals once.

  write -> run -> rules -> check -> heal

1. The model writes the code.
2. The code runs against the examples. An error goes back to the model, once (the potion).
3. In a NEW chat that never sees the code, the model writes one test per rule in the request.
4. Every rule test runs. If one fails, the model must say which is wrong: the code or the test.
5. Code wrong -> one repair. It's kept only if the examples and every rule that passed before still pass.

It never sees the hidden checks. Those are only used afterwards, to grade it.
"""
import ast
import json
import re

from fixed_tests.score_coding import SYSTEM, ModelError, prompt, read_files, run_checks

STAGES = ["write", "run", "rules", "check", "heal"]
MAX_RULES = 6

RULES_SHAPE = {"type": "object", "required": ["rules"], "properties": {"rules": {
    "type": "array", "maxItems": MAX_RULES, "items": {
        "type": "object", "required": ["rule", "test"],
        "properties": {"rule": {"type": "string"}, "test": {"type": "string"}}}}}}
JUDGE_SHAPE = {"type": "object", "required": ["why", "wrong"], "properties": {
    "why": {"type": "string"}, "wrong": {"type": "string", "enum": ["code", "test"]}}}


def files_text(files):
    return "\n".join(f"FILE: {n}\n```python\n{c.rstrip()}\n```" for n, c in files.items() if c.strip())


def rules_prompt(task):
    start = files_text(task["files"])
    return (f"A programmer was asked to do this:\n{task['ask']}\n\n"
            + (f"The code before the change:\n{start}\n\n" if start else "")
            + f"This example shows how to import and call it:\n```python\n{task['examples']}\n```\n\n"
            f"List every rule in the request, at most {MAX_RULES}. For each rule write a short Python test that "
            "fails if the rule is broken.\n"
            "- Test the edge of the rule, not the example again.\n"
            "- If something must stay unchanged, test that it is unchanged afterwards.\n"
            "- Only test what the request says. Never guess.\n"
            "- Each test must work alone: do its own imports, then use assert.\n"
            'Reply with JSON only: {"rules": [{"rule": "...", "test": "..."}]}')


def read_json(text):
    """The first JSON object in a reply, or {}."""
    text = re.sub(r"<think>.*?</think>", "", text or "", flags=re.S)
    for m in re.finditer(r"\{", text):
        try:
            data, _ = json.JSONDecoder().raw_decode(text[m.start():])
            if isinstance(data, dict):
                return data
        except ValueError:
            continue
    return {}


def usable(test, task):
    """Throw out tests that can't prove anything: broken syntax, no assert, or never touching the code."""
    try:
        tree = ast.parse(test)
    except (SyntaxError, ValueError):
        return False
    names = {f[:-3] for f in task["files"]}
    imports = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    imports |= {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    asserts = [n for n in ast.walk(tree) if isinstance(n, ast.Assert) and not isinstance(n.test, ast.Constant)]
    raises = any(isinstance(n, ast.Raise) for n in ast.walk(tree))
    return bool(imports & names) and bool(asserts or raises)


def read_rules(text, task):
    out, seen = [], set()
    rules = read_json(text).get("rules")
    if not isinstance(rules, list):        # reply cut off halfway: keep the rules that are whole
        rules = [read_json(m) for m in re.findall(r'\{\s*"rule".*?\}(?=\s*[,\]])', text or "", flags=re.S)]
    for r in rules if isinstance(rules, list) else []:
        if not isinstance(r, dict):
            continue
        rule, test = str(r.get("rule", "")).strip(), str(r.get("test", ""))
        test = re.sub(r"^```\w*\n|\n?```\s*$", "", test.strip())
        if rule and test not in seen and usable(test, task):
            seen.add(test)
            out.append({"rule": rule, "test": test})
    return out[:MAX_RULES]


class Quiet:
    """Stands in for the progress bar when nobody is watching."""
    def stage(self, *a, **k):
        pass


def _heal(task, model, files, broken, passing, spend):
    """One repair. Returns better files, or None if the repair isn't clearly better."""
    problems = "\n\n".join(f"RULE: {b['rule']}\nTEST:\n{b['test']}\nERROR:\n{b['error']}" for b in broken)
    now = {**task["files"], **files}
    whole = "Reply with the whole file in ONE ```python block." if len(now) == 1 else \
        "Reply with each file you change, whole, like this:\nFILE: name.py\n```python\n(code)\n```"
    text = spend(model.ask([
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": f"The request:\n{task['ask']}\n\nThe code now:\n{files_text(now)}\n\n"
                                    f"It breaks this:\n{problems}\n\nFix only that. Keep everything else the same. {whole}"}]))
    fixed = read_files(text, task)
    if not fixed:
        return None
    fixed = {**files, **fixed}
    if not run_checks(task, fixed, task["examples"])[0]:
        return None
    if not all(run_checks(task, fixed, r["test"])[0] for r in passing):
        return None
    return fixed if any(run_checks(task, fixed, b["test"])[0] for b in broken) else None


def solve(task, model, bar=None):
    """Returns {before, after, failed, tokens_before, tokens, healed_run, healed_rule, rules, note}.
    before / after = the files without and with the rule checker (None if she never got it running)."""
    bar = bar or Quiet()
    used = [0]

    def spend(reply):
        used[0] += reply[1]
        return reply[0]

    # 1-2. write, run, and heal real errors once
    bar.stage("write", "writing the code")
    msgs = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt(task)}]
    files, err, healed_run = {}, "", False
    for attempt in range(2):
        text = spend(model.ask(msgs))
        bar.stage("run", "running it" if not attempt else "running the repair")
        files = read_files(text, task)
        ok, err = run_checks(task, files, task["examples"]) if files else (False, "No code block found in the reply.")
        if ok:
            healed_run = attempt > 0
            break
        if attempt == 0:
            bar.stage("run", "it broke, using the potion")
            msgs += [{"role": "assistant", "content": text},
                     {"role": "user", "content": f"That failed with this exact error:\n{err}\n\n"
                                                 "Fix only what broke. Reply in the same format."}]
    else:
        return {"before": None, "after": None, "failed": [], "tokens_before": used[0], "tokens": used[0],
                "healed_run": False, "healed_rule": False, "rules": [], "note": err.split("\n")[-1][:200]}
    out = {"before": files, "after": files, "failed": [], "tokens_before": used[0], "healed_run": healed_run,
           "healed_rule": False, "rules": [], "note": ""}

    try:
        # 3. one test per rule, written without seeing the code
        bar.stage("rules", "one test per rule")
        rules = read_rules(spend(model.ask([{"role": "user", "content": rules_prompt(task)}], schema=RULES_SHAPE)), task)
        out["rules"] = rules

        # 4. run them
        passing, broken = [], []
        for n, r in enumerate(rules, 1):
            bar.stage("check", f"rule {n} of {len(rules)}")
            ok, r["error"] = run_checks(task, files, r["test"], timeout=5)
            r["ok"] = ok
            (passing if ok else broken).append(r)
        real = []
        for r in broken:                       # is the code wrong, or is the test wrong?
            bar.stage("check", "is the test itself right?")
            verdict = read_json(spend(model.ask([{"role": "user", "content":
                f"The request:\n{task['ask']}\n\nThe code:\n{files_text({**task['files'], **files})}\n\n"
                f"This test failed:\n```python\n{r['test']}\n```\nError:\n{r['error']}\n\n"
                "Go by the request only. Is the code wrong, or does the test ask for something the request never said? "
                'Reply with JSON only: {"why": "one short sentence", "wrong": "code" or "test"}'}], schema=JUDGE_SHAPE)))
            r["judged"] = "code" if verdict.get("wrong") == "code" else "test"
            if r["judged"] == "code":
                real.append(r)

        # 5. one repair, kept only if nothing else breaks
        if real:
            bar.stage("heal", "fixing: " + real[0]["rule"][:40])
            fixed = _heal(task, model, files, real, passing, spend)
            if fixed:
                out["after"], out["healed_rule"] = fixed, True
            out["failed"] = [r["rule"] for r in real if not run_checks(task, out["after"], r["test"], timeout=5)[0]]
    except ModelError as e:                    # the checker lost the model: keep the code we already had
        out["note"] = f"checker stopped: {e}"
    out["tokens"] = used[0]
    return out
