"""Language areas: the LLM. The only part that uses it, and only on the hard path.

It must FIRST pick the line numbers that answer, THEN write one short sentence from only those lines.
Code checks every real word against the lines. If anything was added, the sentence is thrown away.
"""
import json

from test_stack.brain.prefrontal import NOTEPAD
from transport import synth

SHAPE = {"type": "object", "properties": {"lines": {"type": "array", "items": {"type": "integer"}, "maxItems": 3},
                                          "answer": {"type": "string"}}, "required": ["lines", "answer"]}


def ask(question, notepad, persona):
    listing = "\n".join(f"[{n}] {text}" for n, text in enumerate(notepad, 1))
    return [{"role": "system", "content":
             f"You are {persona}'s memory. Below are numbered lines {persona} really wrote.\n"
             "1. lines: the numbers of the lines that answer the question. If none do, use [].\n"
             f"2. answer: ONE short sentence as {persona} (I, my), using ONLY words from those lines, "
             "with each line's number after it, like [1].\n"
             'Reply ONLY as JSON: {"lines": [1], "answer": "..."}'},
            {"role": "user", "content": f"{listing}\n\nQuestion: {question}"}]


def speak(t, llm, hippocampus, budget, persona="me"):
    if llm is None or t.path != "hard" or t.yes_no or not t.shown:
        return t
    pad = t.shown + [h for h in t.order if h not in t.shown]
    pad = [h for h in pad if h.judged is None or h.judged >= 0.2][:NOTEPAD]
    if not pad:
        return t
    texts = [" ".join(hippocampus.items[h.item]["text"].split()) for h in pad]
    messages = ask(t.question, texts, persona)
    if not budget.can_spend(messages):
        t.flag("over the token budget, so no summary")
        return t
    try:
        raw = llm.chat_json(messages, SHAPE, max_tokens=120, temperature=0.0)
    except Exception as e:
        t.flag(f"the LLM didn't answer ({str(e)[:40]})")
        return t
    t.tokens = budget.spend(messages, raw)
    try:
        data = json.loads(raw)
        lines = [n for n in data.get("lines", []) if isinstance(n, int) and 1 <= n <= len(pad)]
        answer = str(data.get("answer", ""))
    except (ValueError, AttributeError):
        return t
    if not lines:
        return t
    lines = list(dict.fromkeys(lines))
    # only the lines it picked count as proof, so renumber the sentence to match what's shown
    chosen = [pad[n - 1] for n in lines]
    for new, old in enumerate(lines, 1):
        answer = answer.replace(f"[{old}]", f"<{new}>")
    import re
    answer = re.sub(r"<(\d+)>", r"[\1]", re.sub(r"\s*\[\d+\]", "", answer))
    proof = [{"num": n, "display": texts[old - 1], "raw": texts[old - 1]} for n, old in enumerate(lines, 1)]
    good = synth.check(answer, proof, t.question, persona, 25)
    if good:
        t.summary = good
        t.shown = (chosen + [h for h in t.shown if h not in chosen])[:4]
    return t
