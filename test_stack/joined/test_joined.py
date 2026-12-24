#!/usr/bin/env python
"""Does joining them really help? Winter alone, the brain alone, and both joined, on fresh questions.

  python test_stack/joined/test_joined.py

It writes a blind sheet with every line that was found. Send that sheet to Claude, who sends back which lines are right:

  python test_stack/joined/test_joined.py --marks "1a 3c 7b"

The local model doesn't judge anymore: it agreed with your own picks on 12 of 24 lines, the same as flipping a coin.
This only reads Winter's data.
"""
import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from test_stack.brain import DATA
from test_stack.joined.one_answer import OneAnswer
from test_stack.progress import Bar
from test_stack.test_brain import Remembered, heal, questions, with_before

ALONE, BRAIN, BOTH = "Winter alone", "the brain alone", "joined"
HERE = Path(__file__).resolve().parent
SHEET = DATA / "blind_sheet.txt"


class Ready(OneAnswer):
    """The joined answer, using searches that were already done while the reranker had the GPU."""
    always_look = True

    def __init__(self, checked, brain, thoughts):
        super().__init__(checked, brain)
        self.thoughts, self.winters, self.looked = thoughts, {}, {}

    def look(self, question):
        t = self.thoughts[question]
        real, self.brain.think = self.brain.think, lambda *a, **k: t
        try:
            out = super().look(question)
        finally:
            self.brain.think = real
        self.looked[question] = out
        return out

    def _join(self, question, res):
        self.winters[question] = list(res.used_ids)
        return super()._join(question, res)


def run(joined, qs, live=None, wait=3):
    """{setup: {question: [rows shown]}}, who was used, problems"""
    shown, used, skipped = {ALONE: {}, BRAIN: {}, BOTH: {}}, {}, []
    with Bar(["answering"], live=live, note_room=30) as bar:
        for n, q in enumerate(qs, 1):
            bar.stage("answering", f"question {n} of {len(qs)}")

            def one():
                res = joined.answer(q)
                if joined.last is None:
                    raise ValueError("this one isn't about the owner's messages")
                if joined.last.problem:
                    raise RuntimeError(joined.last.problem)
                shown[ALONE][q] = joined.winters[q][:3]
                t, _ = joined.looked[q]
                shown[BRAIN][q] = [joined.brain.h.items[h.item]["row"] for h in t.shown[:3]
                                   if joined.brain.h.items[h.item]["kind"] == "message"]
                shown[BOTH][q], used[q] = list(res.used_ids)[:3], (joined.last.who, joined.last.why)
            problem = heal(one, wait)
            if problem:
                skipped.append((q, problem))
        bar.finish("done", ok=not skipped)
    return shown, used, skipped


def score(shown, qs, right):
    """{setup: (first one right, any right, first one wrong, said idk, right lines, lines shown)}"""
    out = {}
    for name, found in shown.items():
        marks = [[right(q, i) for i in found[q]] for q in qs]
        out[name] = (sum(bool(m and m[0]) for m in marks), sum(any(m) for m in marks), sum(bool(m) and not m[0] for m in marks),
                     sum(not m for m in marks), sum(map(sum, marks)), sum(map(len, marks)))
    return out


def save(brain, done, shown, used, folder=None):
    """The results, and a blind sheet: every line once, in mixed order, without who found it. Never an IP or a name."""
    import random
    from test_stack.brain.motor import said
    folder = folder or DATA
    key, out = {}, ["Which lines answer the question? A line counts if it tells you something real about Maddi that answers it."]
    for n, q in enumerate(done, 1):
        rows = sorted({i for s in shown.values() for i in s[q]})
        random.Random(q).shuffle(rows)
        out.append(f"\n{n}. {q}")
        for k, i in enumerate(rows):
            tag = f"{n}{chr(97 + k)}"
            key[tag] = [q, i]
            text, before = with_before(brain, i)
            out.append(f"   {tag}  {' '.join(said(text).split())[:220]}" + (f"   (before it: {' '.join(said(before).split())[:90]})" if before else ""))
    (folder / "joined_run.json").write_text(json.dumps({"questions": done, "shown": shown, "used": used, "key": key,
                                                        "time": time.strftime("%Y-%m-%d %H:%M")}))
    (folder / SHEET.name).write_text("\n".join(out) + "\n", encoding="utf-8")


def marked(text, folder=None):
    """Score the saved run with the marks: the tags of the right lines, like  1a 3c 7b"""
    import re
    folder = folder or DATA
    if not (folder / "joined_run.json").exists():
        sys.exit("No saved run yet. Run  python test_stack/joined/test_joined.py  first.")
    run_ = json.loads((folder / "joined_run.json").read_text())
    tags = set(re.findall(r"\b\d+[a-z]\b", text.lower()))
    wrong = sorted(t for t in tags if t not in run_["key"])
    if wrong:
        sys.exit(f"These aren't on the sheet: {' '.join(wrong)}. Is it the newest sheet?")
    right = {tuple(run_["key"][t]) for t in tags}
    s = score(run_["shown"], run_["questions"], lambda q, i: (q, i) in right)
    print(f"Run from {run_['time']}, {len(tags)} right lines on the sheet")
    report(s, {q: tuple(u) for q, u in run_["used"].items()}, len(run_["questions"]))
    with open(folder / "joined_scores.jsonl", "a") as f:
        f.write(json.dumps({"time": run_["time"], "questions": run_["questions"], "scores": s, "judge": "sheet"}) + "\n")
    return s


def verdict(s, n):
    need, gain = max(3, round(n * 0.1)), s[BOTH][0] - s[ALONE][0]
    if gain >= need and s[BOTH][2] <= s[ALONE][2]:
        return f"✅ Joining HELPS: {gain} more right answers than Winter alone."
    if gain >= need:
        return f"🟡 Mixed: {gain} more right answers, but also {s[BOTH][2] - s[ALONE][2]} more wrong ones."
    if gain <= -need:
        return f"❌ Joining HURTS: {-gain} fewer right answers than Winter alone. Keep using test_stack/winter.py."
    return "🟡 Can't tell: the difference is small enough to be luck."


def report(s, used, n):
    print(f"\n{'':18}{'FIRST ONE RIGHT':>16}{'ANY RIGHT':>12}{'FIRST ONE WRONG':>18}{'SAID IDK':>11}{'RIGHT LINES':>14}")
    for name, (first, any_, wrong, idk, good, lines) in s.items():
        print(f"{name:18}{f'{first}/{n}':>16}{f'{any_}/{n}':>12}{wrong:>18}{idk:>11}{f'{good} of {lines}':>14}")
    who = [w for w, _ in used.values()]
    print("\nJoined used:  " + " · ".join(f"{w} {who.count(w)}" for w in dict.fromkeys(who)))
    print("\n" + verdict(s, n))


def to_cpu(brain):
    """Make room on the GPU for the chat model, but keep the reranker: it still has to read Winter's quotes."""
    r = getattr(brain.lazy, "real", None)
    if getattr(r, "model", None) is not None:
        r.model.to("cpu").float()
        r.device = "cpu"
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--questions", default=str(HERE / "new_questions.txt"))
    ap.add_argument("--marks", help="the right lines from the blind sheet, like: 1a 3c 7b")
    args = ap.parse_args()
    if args.marks is not None:
        marked(args.marks)
        return
    from retrieval.evidence_search import EvidenceSearch
    from test_stack.answer_checker import CheckedTransport
    from test_stack.ask_brain import load
    from test_stack.test_brain import free_chat_model, local_model
    from transport import TransportModel
    free_chat_model()                                        # so the reranker can use the GPU
    qs, brain = questions(args.questions), load(ai=False)
    print(f"🧠 {brain.status()}\n")
    thoughts = {}
    with Bar(["searching"], note_room=30) as bar:
        for n, q in enumerate(qs, 1):
            bar.stage("searching", f"question {n} of {len(qs)}")
            thoughts[q] = brain.think(q, speak=False)
        bar.finish("done")
    if brain.focus.reranker is None:
        sys.exit("The reranker isn't there, and joining needs it. Run test_stack/setup_brain.py again.")
    vectors, reranker = Remembered(brain.senses.embedder, qs), to_cpu(brain)
    llm = local_model(brain)
    if llm is None:
        sys.exit("The chat model isn't running, so this can't be tested yet.")
    brain.lazy.real = brain.focus.reranker = reranker
    winter = TransportModel(brain.c, EvidenceSearch(brain.h.store, vectors, brain.c.evidence_k), llm=llm)
    joined = Ready(CheckedTransport(winter), brain, thoughts)
    print()
    shown, used, skipped = run(joined, qs)
    for q, why in skipped:
        print(f"   Left out: {q} ({why})")
    done = [q for q in qs if q in used]
    if not done:
        sys.exit("No question finished, so there's no score.")

    save(brain, done, shown, used)
    print(f"\n📄 The blind sheet is ready: {SHEET}\n   Send it to Claude. It doesn't say who found which line.")


if __name__ == "__main__":
    main()
