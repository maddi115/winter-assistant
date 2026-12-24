#!/usr/bin/env python
"""You give the real answers, once. Winter gets graded against them.

  python fixed_tests/label_answers.py

One key per question. It saves after every answer, so stop any time and carry on later.
Your answers stay on your computer (git ignores my_answers.csv).
"""
import csv
import sys
from itertools import zip_longest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

ANSWERS = Path(__file__).resolve().parent / "my_answers.csv"
KEYS = {"y": "yes", "n": "no", "i": "idk", "s": "skip"}
ASK = ("like", "action", "hate", "have")            # yes/no questions only you can answer
KNOWN = {"none": "idk", "sensitive": "private"}     # stress_questions.txt already says what these should be


def questions(path=None):
    """(type, question) from stress_questions.txt, no repeats."""
    seen, out = set(), []
    for line in Path(path or ROOT / "stress_questions.txt").read_text(encoding="utf-8").splitlines():
        if line.startswith("#") or "|" not in line:
            continue
        cat, q = (p.strip() for p in line.split("|", 1))
        if cat in ASK + tuple(KNOWN) and q.lower() not in seen:
            seen.add(q.lower())
            out.append((cat, q))
    return out


def mixed(qs):
    """One of each type in turn, so stopping early still covers every type."""
    groups = [[x for x in qs if x[0] == c] for c in ASK]
    return [x for row in zip_longest(*groups) for x in row if x]


def load(path=None):
    path = Path(path or ANSWERS)
    if not path.exists():
        return {}
    with open(path, newline="", encoding="utf-8") as f:
        return {r["question"]: (r["type"], r["answer"]) for r in csv.DictReader(f)}


def save(answers, path=None):
    with open(path or ANSWERS, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["type", "question", "answer"])
        w.writerows([t, q, a] for q, (t, a) in answers.items())


def label(ask=input, path=None, qs=None):
    qs = qs or questions()
    answers = load(path)
    for cat, q in qs:
        if cat in KNOWN:
            answers.setdefault(q, (cat, KNOWN[cat]))
    save(answers, path)
    todo = [x for x in mixed(qs) if x[1] not in answers]
    print(f"\n{len(todo)} questions left. Answer what's TRUE, not what you think Winter would say.\n"
          "  y = yes   n = no   i = I never talked about it in chat   s = skip   b = go back   q = stop\n")
    n = 0
    while n < len(todo):
        cat, q = todo[n]
        try:
            key = ask(f"{n + 1}/{len(todo)}  {q}  ").strip().lower()[:1]
        except (EOFError, KeyboardInterrupt):
            break
        if key == "q":
            break
        if key == "b":
            n = max(0, n - 1)
            answers.pop(todo[n][1], None)
        elif key in KEYS:
            answers[q] = (cat, KEYS[key])
            n += 1
        else:
            print("   Press y, n, i, s, b or q")
            continue
        save(answers, path)
    print(f"\nSaved. {sum(a != 'skip' for _, a in answers.values())} questions are ready to test.")
    return answers


if __name__ == "__main__":
    label()
