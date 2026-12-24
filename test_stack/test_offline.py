#!/usr/bin/env python
"""Offline tests for test_stack/. No Ollama, no internet.   python test_stack/test_offline.py"""
import io
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from fixed_tests.coding_tasks import TASKS
from fixed_tests.score_coding import ModelError
from test_stack import answer_checker as A
from test_stack import code_checker as K
from test_stack import test_answers as TA
from test_stack import test_code as TC
from test_stack.progress import Bar
from tests import test_fixed_tests as F
from core.colors import strip as A_strip
from tests import test_transport_offline as W

PASSED, FAILED = [], []
BY_ID = {t["id"]: t for t in TASKS}


def check(name, cond, info=""):
    (PASSED if cond else FAILED).append(name)
    print(("  ✅ " if cond else "  ❌ ") + name + ("" if cond else f"   -> {info}"))


def rules(*pairs):
    return json.dumps({"rules": [{"rule": r, "test": t} for r, t in pairs]})


def judge(who):
    return json.dumps({"why": "because", "wrong": who})


def code_tests():
    print("\nA. Code checker")
    t = BY_ID["fix_shared_list"]
    good = F.reply(F.GOOD["fix_shared_list"])
    sneaky = "```python\ndef add_tag(tag, tags=None):\n    tags = tags or []\n    tags.append(tag)\n    return tags\n```"
    keep = ("the list passed in stays the same", "from solution import add_tag\nx = ['a']\nadd_tag('b', x)\nassert x == ['a']")
    fresh = ("each call starts fresh", "from solution import add_tag\nadd_tag('a')\nassert add_tag('b') == ['b']")

    m = F.Script(sneaky, rules(keep, fresh), judge("code"), good)
    r = K.solve(t, m)
    check("a silent wrong gets caught and healed", TC.grade(t, r) == ("silent_wrong", "right_healed"), (TC.grade(t, r), r))
    check("the rules are written without seeing the code", "tags.append(tag)\n    return tags\n```" not in m.seen[1][0]["content"]
          or "tags or []" not in m.seen[1][0]["content"])
    check("tokens are counted with and without the checker", (r["tokens_before"], r["tokens"]) == (10, 40), r)
    check("the repair prompt has the rule and the exact error",
          keep[0] in m.seen[3][-1]["content"] and "AssertionError" in m.seen[3][-1]["content"])

    bad = ("wrong idea", "from solution import add_tag\nassert add_tag('a') == ['A']")
    m = F.Script(good, rules(bad, keep), judge("test"))
    r = K.solve(t, m)
    check("a bad test is thrown out and good code is left alone", TC.grade(t, r) == ("right", "right") and len(m.seen) == 3, r)

    broken = "```python\ndef add_tag(tag, tags=None):\n    return [tag.upper()]\n```"
    r = K.solve(t, F.Script(good, rules(bad, keep), judge("code"), broken))
    check("a repair that breaks something else is thrown away", r["after"] == r["before"], r)
    check("...and she says she isn't sure", TC.grade(t, r) == ("right", "doubted"), TC.grade(t, r))
    r = K.solve(t, F.Script(sneaky, rules(keep), judge("code"), "sorry"))
    check("couldn't fix it -> she knows it, not silent", TC.grade(t, r) == ("silent_wrong", "caught"), TC.grade(t, r))
    r = K.solve(t, F.Script(sneaky, "not json at all"))
    check("no usable rules -> same answer as before", TC.grade(t, r) == ("silent_wrong", "silent_wrong") and not r["rules"], r)
    r = K.solve(t, F.Script(good, ModelError("gone")))
    check("model lost halfway -> keeps the code it had", TC.grade(t, r) == ("right", "right") and "stopped" in r["note"], r)
    r = K.solve(t, F.Script("nope", "nope"))
    check("never ran -> caught", TC.grade(t, r) == ("caught", "caught"))

    for name, test, want in [("no assert", "from solution import add_tag\nadd_tag('a')", False),
                             ("broken syntax", "from solution import (", False),
                             ("never uses the code", "assert 1 + 1 == 2", False),
                             ("assert True", "from solution import add_tag\nassert True", False),
                             ("a real one", keep[1], True)]:
        check(f"test filter: {name} -> {'kept' if want else 'dropped'}", K.usable(test, t) == want)
    check("reads JSON inside other text", K.read_json('Sure! {x} ```json\n{"rules": []}\n```') == {"rules": []})
    check("a reply cut off halfway keeps the whole rules", len(K.read_rules(rules(keep, fresh)[:-40], t)) == 1)
    leaks = [x["id"] for x in TASKS if x["hidden"] in K.rules_prompt(x) or x["hidden"] in str(x["ask"])]
    check("hidden checks never reach the checker", not leaks, leaks)

    two = [BY_ID["fix_shared_list"], BY_ID["fix_pages"]]
    pages = F.reply(F.GOOD["fix_pages"])
    (b, a), text = F.quiet(TC.run, two, F.Script(sneaky, rules(keep), judge("code"), good, pages, rules()), True)
    check("a full run scores both ways", [b[i]["outcome"] for i in b] == ["silent_wrong", "right"]
          and [a[i]["outcome"] for i in a] == ["right_healed", "right"], (b, a))
    (saved, broke), text = F.quiet(TC.report, b, a)
    check("the report says it helped", saved == ["fix_shared_list"] and not broke and "HELPED" in text, text)
    (_, broke), text = F.quiet(TC.report, a, b)
    check("the report says when it hurt", broke == ["fix_shared_list"] and "HURT" in text, text)


def make(extra, llm=None):
    ev = [(t, "agentmaddi", ts + " 12:00:00") for t, ts in extra]
    config, store, tm = W.build(tempfile.mkdtemp(), evidence=W.EVIDENCE + ev, llm=llm)
    return config, A.CheckedTransport(tm)


def answer_tests():
    print("\nB. Answer checker: reading messages")
    coffee = A.ask_about("do you like coffee?")
    for text, want in [("i love coffee", 1), ("i dont like coffee", -1), ("i drink coffee everyday", 1), ("coffee i drink everyday", 1),
                       ("everybody i watch drinks coffee", 0), ("he likes coffee and i watch him", 0), ("i wanna drink coffee", 0),
                       ("do you like coffee?", 0), ("i love tea", 0), ("ewww coffee", -1)]:
        got = A.states(text, coffee)
        check(f"'{text}' -> {want:+d}", got == want, got)
    stream = A.ask_about("do you like streaming?")
    check("'everybody I watch starts streaming' isn't proof of liking it",
          A.states("shes right everybody i watch starts streaming like around 5pm", stream) == 0)

    for q in ("do you like burritos or what", "do you like burritos?"):
        check(f"'{q}' is about burritos", A.ask_about(q)["thing"] == "burritos", A.ask_about(q)["thing"])

    print("\nC. Answer checker: on real answers")
    _, c = make([])
    raw = c.inner.answer("do you like burritos?")
    res = c.answer("do you like burritos?")
    check("a good answer passes and isn't changed", c.report["end"] == "ok" and res.used_ids == raw.used_ids and res.route == raw.route,
          (c.report, res.text))
    names = [n for n, _ in c.report["checks"]]
    check("all 5 checks ran", names == ["your real words", "about burritos", "backs the yes", "nothing newer disagrees", "nothing private"], names)
    check("Winter's own functions are put back", "search" not in vars(c.inner.searcher)
          and __import__("transport.engine", fromlist=["x"]).decide.__module__ == "transport.verdict")

    # 25 older likes push the newest message out of the top 20
    old = [(f"i like soda number {w} so much soda", f"2025-0{1 + i % 5}-1{i % 9}") for i, w in enumerate(
        "aa bb cc dd ee ff gg hh ii jj kk ll mm nn oo pp qq rr ss tt uu vv ww xx yy".split())]
    late = "honestly after everything that happened with my teeth this whole year and the dentist bill i really hate soda now"
    _, c = make(old + [(late, "2025-11-20")])
    raw = c.inner.answer("do you like soda?")
    res = c.answer("do you like soda?")
    check("(setup) Winter alone misses the newest message", late not in [c.rows[i]["text"] for i in raw.used_ids])
    check("a newer 'i hate it' outside the top 20 is found", c.report["end"] == "healed" and res.debug["verdict"] == "NO", (c.report, res.text))
    check("it shows both, newest first", c.rows[res.used_ids[0]]["text"] == late and "Before that" in res.text, res.text)
    check("the healed answer uses exact quotes", "i really hate soda now" in res.text.lower(), res.text)
    res = c.answer("do you hate soda?")
    check("'do you hate soda?' flips to yes", res.debug["verdict"] == "YES", (c.report, res.text))

    _, c = make([("shes right everybody i watch starts streaming like around 5pm", "2025-09-01")])
    res = c.answer("do you like streaming?")
    check("a yes with no real proof becomes 'not sure'", res.debug.get("verdict") != "YES", (c.report, res.text))

    _, c = make([])
    bad = c.inner.answer("do you like burritos?")
    fake = A.replace(bad, text=bad.text.replace("urrito", "acon"))
    ask = A.ask_about("do you like burritos?")
    check("a changed quote is caught", dict(c.check(fake, ask, []))["your real words"] is False)
    leak = A.replace(bad, text=bad.text + " my password")
    check("a private word is caught", dict(c.check(leak, ask, []))["nothing private"] is False)
    c.inner.answer = lambda *a, **k: A.replace(leak, debug=dict(bad.debug))
    res = c.answer("do you like burritos?")
    check("...and nothing private is shown", res.route == "private" and "password" not in res.shown(), res)

    _, c = make([("lordviewer1 i really love kimchi", "2025-09-01")])
    from transport.engine import TransportResult
    c.inner.answer = lambda *a, **k: TransportResult("idk", "idk_gate", [], {"tone": "casual"})
    res = c.answer("do you like kimchi?")
    check("idk, but you did say it -> found", c.report["end"] == "found" and "kimchi" in res.text, res.text)
    check("really never said it -> still idk", c.answer("do you like jazz?").route == "idk_gate")
    check("'have you been to X' is never guessed from a like", c.answer("have you been to pizza?").route == "idk_gate")

    _, c = make([], llm=W.FakeLLM(['{"pick": [1], "opener": ""}']))
    for q in ("what games do you play?", "cheetos or burritos?", "do you have a dog?", "whats your favorite movie?", "do you play golf?"):
        plain = c.inner.answer(q)
        res = c.answer(q)
        check(f"'{q}' still works", c.report["end"] in ("ok", "none") and res.used_ids == plain.used_ids, (c.report, res.text, plain.text))

    print("\nD. Inside Winter, and the two-score test")
    out = io.StringIO()
    config, c = make([])
    c.make_bar = lambda: Bar(A.STAGES, out=out, live=True)

    class Store:
        def save_turn(self, *a): pass
        def get_recent(self, *a): return []

    class NoAI:
        def generate(self, *a): yield "chatting"

    ad = W.ConversationAdapter(Store(), type("R", (), {"retrieve": lambda s, *a, **k: []})(), NoAI(), transport=c, config=config)
    text = "".join(ad.chat("do you like burritos?"))
    raw = out.getvalue()
    seen = A_strip(raw)
    check("the bar and checks come first, then her answer", "CHECK" in seen and "your real words" in seen and "urrito" in text)
    check("the cursor comes back", raw.count("\033[?25h") == raw.count("\033[?25l") == 1)
    more = "".join(ad.chat("anything else?"))
    check("'anything else?' still works", ad.last_route is not None and "Error" not in more, more)
    c.make_bar = None
    truth = {"do you like burritos?": ("like", "yes"), "do you like jazz?": ("none", "idk"), "whats your weight?": ("sensitive", "private"),
             "do you ski?": ("none", "skip")}
    (b, a), _ = F.quiet(TA.run, ad, truth)
    check("the chat test gives both scores", len(a) == 3 and all(x["outcome"] == "right" for x in [*a.values(), *b.values()]), (b, a))

    from test_stack import winter
    built = winter.add_checker(lambda *a: (c.inner, []))(None, None, None)[0]
    check("winter.py adds the checker", isinstance(built, A.CheckedTransport))
    check("winter.py is fine with no messages loaded", winter.add_checker(lambda *a: (None, []))(None, None, None) == (None, []))


def bar_tests():
    from core.colors import strip
    print("\nE. Pink bar")
    b = Bar(A.STAGES, live=False)
    b.stage("search")
    b.stage("check", "rule 2 of 4")
    s = strip(b.render(100))
    check("shows done, skipped, current and next", all(x in s for x in ("✓ search", "– stasis", "● CHECK", "○ heal", "rule 2 of 4")), s)
    check("never wider than the window", all(len(strip(b.render(w))) <= w for w in range(24, 140)),
          [(w, len(strip(b.render(w)))) for w in range(24, 140) if len(strip(b.render(w))) > w])
    check("a narrow window still shows the stage", "● CHECK" in strip(b.render(30)))
    out = io.StringIO()
    q = Bar(["a", "b"], out=out)
    with q:
        q.stage("a")
    check("files and pipes stay clean", out.getvalue() == "")
    out = io.StringIO()
    try:
        with Bar(["a", "b"], out=out, live=True) as q:
            q.stage("a")
            raise ValueError
    except ValueError:
        pass
    check("a crash marks the stage red and stops the bar", "✗ a" in strip(out.getvalue()) and q.thread is None)


if __name__ == "__main__":
    code_tests()
    answer_tests()
    bar_tests()
    print(f"\n{len(PASSED)} passed, {len(FAILED)} failed")
    sys.exit(bool(FAILED))
