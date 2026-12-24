#!/usr/bin/env python
"""The switch-off test: turn off one brain part at a time and see what gets worse.

  python test_stack/test_brain.py            Winter's local model picks, corrects itself, and shows its answers
  python test_stack/test_brain.py --check    the same, then you check 20 lines blind, to see if the winner is real
  python test_stack/test_brain.py --me       you do all the picking yourself

Nobody is told which part found what, so nobody can pick a favourite.
Everything is saved, so nothing is judged twice. Stop any time and carry on later.
"""
import argparse
import json
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from test_stack.ai_judge import Corrections, Opinions, settle
from test_stack.brain import DATA
from test_stack.brain.thought import EXTRAS, SWITCHES
from test_stack.progress import Bar

TOP = 3
ALL = "everything on"
FULL = "Winter's full answer today"
MINE = "your whole design together"


def questions(path):
    return [x.strip() for x in Path(path).read_text(encoding="utf-8").splitlines() if x.strip() and not x.startswith("#")]


def usable(brain):
    """Only the switches that can change anything right now."""
    out = [s for s in SWITCHES if s != "conflict alarm"]       # it only decides if the LLM may speak
    if not brain.h.has_keys:
        out.remove("context keys")
    if not brain.book.links():
        out.remove("note links")
    if not brain.graph.ready:
        out = [s for s in out if not s.startswith("graph")]
    if (brain.lazy.get() if hasattr(brain.lazy, "get") else brain.lazy) is None:
        out.remove("reranker")
    return out


def winter_today(brain, question):
    """What Winter's own search finds now, with her own filters."""
    from retrieval.evidence_search import EvidenceSearch
    if not hasattr(brain, "_winter"):
        brain._winter = EvidenceSearch(brain.h.store, brain.senses.embedder, brain.c.evidence_k)
    got = [x for x in brain._winter.search(question) if x["first_person"] and not x["is_question"]]
    return [x["idx"] for x in got[:TOP]]


def results(brain, qs, live=None, kept=None):
    """{setup: {question: [top 3 memories]}}, how many took the easy path, seconds per question.
    kept collects the thoughts that still need the LLM's votes."""
    setups, easy, secs = {ALL: {}}, 0, 0.0
    kept = {} if kept is None else kept
    extras = [e for e in EXTRAS if e != "3 votes" and (e != "cabinet" or brain.cabinet.ready)]
    parts = usable(brain)
    with Bar(["thinking"], live=live, note_room=30) as bar:
        for n, q in enumerate(qs, 1):
            bar.stage("thinking", f"question {n} of {len(qs)}")
            t0 = time.time()
            t = brain.think(q, speak=False, add=())
            secs += time.time() - t0
            easy += t.path == "easy"
            setups[ALL][q] = [h.item for h in t.order[:TOP]]
            for p in parts:
                setups.setdefault(f"without {p}", {})[q] = [h.item for h in brain.think(q, {p}, speak=False, add=()).order[:TOP]]
            for e in extras:
                setups.setdefault(f"with {e}", {})[q] = [h.item for h in brain.think(q, speak=False, add={e}).order[:TOP]]
            kept.setdefault("with 3 votes", {})[q] = t
            kept.setdefault(MINE, {})[q] = brain.think(q, speak=False, add=set(extras))
            setups.setdefault("vector database alone", {})[q] = t.by_meaning[:TOP]
            if brain.graph.ready:
                setups.setdefault("graph database alone", {})[q] = t.by_graph[:TOP]
            setups.setdefault(WINTER, {})[q] = winter_today(brain, q)
        bar.finish("done")
    return setups, easy, secs / max(1, len(qs))


class Remembered:
    """The questions' vectors, made while the embedding model was still on the GPU."""
    def __init__(self, embedder, qs):
        from transport.classify import unslang
        self.real, self.seen = embedder, {}
        for q in qs:
            for x in {q, unslang(q)}:
                self.seen[x] = embedder.encode_query(x)

    def encode_query(self, text):
        if text not in self.seen:
            self.seen[text] = self.real.encode_query(text)
        return self.seen[text]


def with_votes(brain, setups, qs, kept, llm, vectors, live=None, wait=3):
    """The setups that need the LLM: the 3-vote picker, and Winter's own answer from start to finish."""
    from retrieval.evidence_search import EvidenceSearch
    from test_stack.brain import votes
    from transport import TransportModel
    winter = TransportModel(brain.c, EvidenceSearch(brain.h.store, vectors, brain.c.evidence_k), llm=llm)
    failed = 0
    with Bar(["voting"], live=live, note_room=30) as bar:
        for n, q in enumerate(qs, 1):
            bar.stage("voting", f"question {n} of {len(qs)}")

            def full():
                res = winter.answer(q)
                if res.route == "algo_fallback":
                    raise TimeoutError("the model didn't vote")
                setups.setdefault(FULL, {})[q] = list(res.used_ids)[:TOP]
            for name, thoughts in kept.items():
                def one(t=thoughts[q], name=name):
                    t.flags = [f for f in t.flags if f != votes.SILENT]
                    votes.decide(t, brain.h, llm, brain.c)
                    if votes.SILENT in t.flags:
                        raise TimeoutError("the model didn't vote")
                    setups.setdefault(name, {})[q] = [h.item for h in t.order[:TOP]]
                failed += bool(heal(one, wait))
            failed += bool(heal(full, wait))
        bar.finish("done", ok=not failed)
    for name in [*kept, FULL]:                              # don't score a setup that missed questions
        if len(setups.get(name, {})) < len(qs):
            print(f"   '{name}' couldn't finish, so it's left out.")
            setups.pop(name, None)


def judge(brain, setups, qs, judged, ask=input):
    """Ask about anything not judged yet. Returns the questions that are fully judged."""
    from test_stack.brain.hippocampus import moment
    done = []
    for n, q in enumerate(qs, 1):
        text = lambda i: brain.h.items[i]["text"]
        new = [i for i in pool(setups, q) if judged.get(q, text(i)) is None]
        if new:
            random.Random(q).shuffle(new)
            print(f"\n{n}/{len(qs)}  {q}\n")
            for k, i in enumerate(new, 1):
                x = brain.h.items[i]
                before = moment(brain.h.store, x["row"], 1, 0)[0] if x["kind"] == "message" else []
                print(f"  {k}. {' '.join(text(i).split())[:150]}"
                      + (f"\n        (before it: {' '.join(before[0].split())[:80]})" if before else ""))
            while True:
                try:
                    said = ask("\n  Which ones answer it?  ").strip().lower()
                except (EOFError, KeyboardInterrupt):
                    said = "q"
                if said.startswith("q"):
                    return done
                if said in ("n", "no", "none", "0"):
                    said = ""
                nums = said.replace(",", " ").split()
                if all(x.isdigit() and 1 <= int(x) <= len(new) for x in nums):
                    break
                print("  Just the numbers, like: 1 4    Enter = none    q = stop")
            judged.put(q, [text(i) for i in new], {int(x) for x in nums})
        done.append(q)
    return done


def pool(setups, q):
    return sorted({i for s in setups.values() for i in s.get(q, [])})


def heal(job, wait=3):
    """Try a job up to 3 times. Returns the problem, or None if it worked."""
    for attempt in range(3):
        try:
            job()
            return None
        except Exception as e:
            problem = str(e)[:100] or type(e).__name__
            if attempt < 2:
                time.sleep(wait * attempt)
    return problem


def with_before(brain, i):
    from test_stack.brain.hippocampus import moment
    x = brain.h.items[i]
    before = moment(brain.h.store, x["row"], 1, 0)[0] if x["kind"] == "message" else []
    return x["text"], before[0] if before else ""


def ai_judge(brain, setups, qs, llm, ai, fixed=None, mine=None, live=None, wait=3):
    """The local model picks, then proves its picks. A question that keeps failing is skipped, not fatal.
    Returns False only if the model stopped answering completely (3 questions in a row)."""
    failed, row = [], 0
    with Bar(["pick", "self-correct"] if fixed else ["pick"], live=live, note_room=30) as bar:
        for step in bar.stages:
            for n, q in enumerate(qs, 1):
                bar.stage(step, f"question {n} of {len(qs)}")
                items = [with_before(brain, i) for i in pool(setups, q)]
                if step == "pick":
                    problem = heal(lambda: ai.judge(llm, brain.c.persona_name, q, items), wait)
                else:
                    doubt = [x for x in items if ai.get(q, x[0]) in ("yes", "split")]
                    problem = heal(lambda: fixed.check(llm, brain.c.persona_name, q, doubt, examples(brain, setups, qs, mine, q)), wait)
                row = row + 1 if problem else 0
                if problem:
                    failed.append(q)
                if row == 3:
                    bar.finish("the model stopped answering", ok=False)
                    print(f"   {problem}\n   What it did is saved. Run this again to carry on.")
                    return False
        bar.finish("done")
    if failed:
        print(f"   Skipped after 3 tries: {', '.join(dict.fromkeys(failed))}")
    return True


def sure_lines(brain, setups, qs, mine):
    """[(question, message, True / False)] that you clearly decided: your picks, and lines you answered one by one."""
    out = []
    for q in qs:
        for i in pool(setups, q):
            text = brain.h.items[i]["text"]
            if mine.get(q, text) or mine.final(q, text):
                out.append((q, text, mine.get(q, text)))
    return out


def examples(brain, setups, qs, mine, question, each=4):
    """A few of your decisions from OTHER questions, so the AI learns how strict you are without seeing the answers."""
    if mine is None:
        return []
    other = [x for x in sure_lines(brain, setups, qs, mine) if x[0] != question]
    random.Random(question).shuffle(other)
    yes, no = [x for x in other if x[2]][:each], [x for x in other if not x[2]][:each]
    return [x for pair in zip(yes, no) for x in pair]


def self_check(brain, setups, qs, mine, ai, fixed):
    """How often the AI agrees with you, before and after correcting itself. Keeps whichever is closer to you."""
    lines = [x for x in sure_lines(brain, setups, qs, mine) if ai.get(x[0], x[1]) is not None]
    first = sum((ai.get(q, t) == "yes") == ok for q, t, ok in lines)
    then = sum((ai.get(q, t) == "yes" if fixed.get(q, t) is None else fixed.get(q, t)) == ok for q, t, ok in lines)
    fixed.keep = then >= first
    return first, then, len(lines)


def show_answers(brain, setups, qs, decide, fixed, most=4):
    """Under every question: the right memories, their addresses, and the answer in a few words."""
    for n, q in enumerate(qs, 1):
        best = setups[ALL].get(q, [])
        right = [i for i in best + [i for i in pool(setups, q) if i not in best] if decide(q, brain.h.items[i]["text"])]
        print(f"\n{n}. {q}")
        for i in right[:most]:
            x = brain.h.items[i]
            said = fixed.words(q, x["text"]) if fixed else ""
            print(f"   {'✓' if i in best else '·'} {x['addr'] or 'no address'}  {' '.join(x['text'].split())[:95]}" + (f"\n       = {said}" if said else ""))
        if not right:
            print("   – nothing found that answers it")
    print("\n✓ = the brain had it in its top 3    · = only another search had it")


WINTER = "Winter's search today"


def only_one(setups, q):
    """(lines only the brain has in its top 3, lines only Winter's search has)"""
    a, b = set(setups[ALL].get(q, [])), set(setups[WINTER].get(q, []))
    return a - b, b - a


def ask_unsure(brain, setups, qs, mine, ai, ask=input, most=20):
    """A blind check. Asks about lines that only the brain OR only Winter's search found, and that the AI liked or
    wasn't sure about, in random order. Those lines decide which search is better. Returns how many are left."""
    todo = []
    for q in qs:
        brain_only, winter_only = only_one(setups, q)
        for i in sorted(brain_only | winter_only):
            text = brain.h.items[i]["text"]
            if not mine.final(q, text) and mine.get(q, text) is not True and ai.get(q, text) in ("yes", "split"):
                todo.append((q, text))
    if not todo:
        return 0
    random.Random(len(qs)).shuffle(todo)
    print(f"\nNow a blind check from you: {min(most, len(todo))} lines.   y = answers it   Enter = no   q = stop\n")
    for n, (q, text) in enumerate(todo[:most], 1):
        print(f"{n}/{min(most, len(todo))}  {q}\n      {' '.join(text.split())[:150]}")
        try:
            said = ask("      Does it answer it?  ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            said = "q"
        if said.startswith("q"):
            return len(todo) - n + 1
        mine.put_one(q, text, said.startswith("y"))
        print()
    return max(0, len(todo) - most)


def blind_check(brain, setups, qs, mine):
    """What you said, line by line: {"brain": (yes, asked), "winter": (yes, asked)}"""
    out = {"brain": [0, 0], "winter": [0, 0]}
    for q in qs:
        for who, items in zip(("brain", "winter"), only_one(setups, q)):
            for i in items:
                text = brain.h.items[i]["text"]
                if mine.final(q, text):
                    out[who][0] += mine.get(q, text)
                    out[who][1] += 1
    return out


def score(brain, setups, qs, judged):
    """{setup: (right memories in the top 3, questions with at least one, questions where the FIRST one is right)}
    judged(question, text) -> True / False / None"""
    out = {}
    for name, found in setups.items():
        hits = [[bool(judged(q, brain.h.items[i]["text"])) for i in found.get(q, [])] for q in qs]
        out[name] = (sum(map(sum, hits)), sum(any(h) for h in hits), sum(bool(h and h[0]) for h in hits))
    return out


def report(s, n, easy, secs):
    full = s[ALL][0]
    print(f"\n{'':30} {'RIGHT MEMORIES':>15} {'QUESTIONS ANSWERED':>20} {'FIRST ONE RIGHT':>17}")
    for name in (ALL, MINE, "vector database alone", "graph database alone", WINTER, FULL):
        if name in s:
            print(f"{'the brain today' if name == ALL else name:30} {s[name][0]:>11}/{n * TOP:<3} {s[name][1]:>17}/{n:<2} {s[name][2]:>14}/{n}")
    out, enough = {}, max(2, round(n * TOP * 0.04))            # smaller differences than this are probably luck
    added = [x for x in s if x.startswith("with ")]
    if added:
        print(f"\n{'Add one part of your design':30} {'RIGHT MEMORIES':>15}")
        for name in added:
            d = s[name][0] - full
            word = "it HELPS, turned on" if d >= enough else "it HURTS, left off" if d <= -enough else "can't tell, left off"
            print(f"{name:30} {s[name][0]:>11}/{n * TOP:<3} {d:>+4}   {word}")
    print(f"\n{'Switch one part off':30} {'RIGHT MEMORIES':>15}")
    for name, (right, *_) in s.items():
        if not name.startswith("without "):
            continue
        d = full - right
        out[name[8:]] = d
        word = "it HELPS, keep it" if d >= enough else "it HURTS, drop it" if d <= -enough else "can't tell yet"
        print(f"{name:30} {right:>11}/{n * TOP:<3} {-d:>+4}   {word}")
    print(f"\nEasy path (both databases agreed): {easy} questions    Average: {secs:.1f}s a question")
    if n < 20:
        print("This is a small test, so small differences can be luck. More questions = a clearer answer.")
    return out


def free_chat_model():
    """Ask Ollama to let go of the GPU for now. It loads again when it's needed."""
    try:
        import ollama
        from core.config import Config
        ollama.Client(timeout=10).generate(model=Config.load(str(ROOT / "config.json")).model_name, prompt="", keep_alive=0)
    except Exception:
        pass


def local_model(brain):
    """Winter's chat model, after the search models have left the GPU."""
    import gc
    if hasattr(brain.lazy, "real"):
        brain.lazy.real = brain.focus.reranker = None
    try:
        import torch
        model = getattr(brain.senses.embedder, "model", None)
        if model is not None:
            model.to("cpu").float()
        gc.collect()
        torch.cuda.empty_cache()
    except Exception:
        pass
    from core.llm_ollama import OllamaLLM
    c = brain.c
    try:
        return OllamaLLM(c.model_name, num_ctx=c.num_ctx, think=False, timeout=max(c.llm_timeout, 240))
    except Exception:
        print("   So you'll do the picking this time.")
        return None


def winners(s, n):
    """The added parts that clearly helped."""
    enough = max(2, round(n * TOP * 0.04))
    return sorted(x[5:] for x in s if x.startswith("with ") and s[x][0] - s[ALL][0] >= enough)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--questions", default=str(ROOT / "test_stack" / "brain_questions.txt"))
    ap.add_argument("--me", action="store_true", help="you do all the picking")
    ap.add_argument("--check", action="store_true", help="you check 20 lines blind at the end")
    args = ap.parse_args()
    free_chat_model()                                   # so the reranker can use the GPU
    from test_stack.ask_brain import load
    from test_stack.brain.cerebellum import Judgements
    qs = questions(args.questions)
    brain = load(ai=False)
    print(f"🧠 {brain.status()}")
    if hasattr(brain.lazy, "get") and brain.lazy.get() is None:
        print(f"⚠️  No reranker ({brain.lazy.problem}). Testing without it.")
    print()
    kept = {}
    setups, easy, secs = results(brain, qs, kept=kept)
    vectors = Remembered(brain.senses.embedder, qs)
    judged, ai, fixed, done = Judgements(DATA / "judged.json"), None, None, qs
    llm = None if args.me else local_model(brain)
    if llm is None:
        done = judge(brain, setups, qs, judged)
    else:
        print("\n🗳️  3 votes on every question\n")
        with_votes(brain, setups, qs, kept, llm, vectors)
        print(f"\n🤖 {brain.c.model_name} is judging. It only reads memories it hasn't judged before.\n")
        ai, fixed = Opinions(DATA / "ai_judged.json"), Corrections(DATA / "ai_corrected.json")
        if not ai_judge(brain, setups, qs, llm, ai, fixed, judged):
            return
        first, then, n = self_check(brain, setups, qs, judged, ai, fixed)
        show_answers(brain, setups, qs, lambda q, text: settle(judged, ai, q, text, fixed), fixed)
        if n:
            print(f"\n🧪 Self-correcting: it agreed with you on {first} of {n} lines before, and {then} of {n} after"
                  + ("." if fixed.keep else ". That's worse, so I kept its first answers.")
                  + ("" if max(first, then) >= 0.7 * n or n < 8 else "  That's low, so don't trust this table much."))
        left = ask_unsure(brain, setups, qs, judged, ai) if args.check else 0
        c = blind_check(brain, setups, qs, judged)
        if c["brain"][1] and c["winter"][1]:
            print(f"🙈 Your blind check: lines only the brain found, you said yes to {c['brain'][0]} of {c['brain'][1]}.  "
                  f"Only Winter's search: {c['winter'][0]} of {c['winter'][1]}.")
        if left:
            print(f"   {left} more lines to check. Run this again if you want a stronger answer.")
    if not done:
        print("\nNothing judged yet, so there's no score.")
        return
    easy_done = easy if len(done) == len(qs) else round(easy * len(done) / len(qs))
    s = score(brain, setups, done, lambda q, text: settle(judged, ai, q, text, fixed))
    report(s, len(done), easy_done, secs)
    if len(done) == len(qs) and "with 3 votes" in s:
        won = winners(s, len(done))
        (DATA / "keep.json").write_text(json.dumps(won))
        print(f"\n🧠 Winter now uses: {', '.join(won)}" if won else "\n🧠 Nothing new was clearly better, so the brain stays as it is.")
    log = DATA / "brain_scores.jsonl"
    old = [json.loads(x) for x in log.read_text().splitlines()] if log.exists() else []
    old = [x for x in old if x["questions"] == done]
    if old:
        print(f"Last time ({old[-1]['time']}): {old[-1]['scores'][ALL][0]} right memories. Now: {s[ALL][0]}.")
    with open(log, "a") as f:
        f.write(json.dumps({"time": time.strftime("%Y-%m-%d %H:%M"), "questions": done, "scores": s}) + "\n")


if __name__ == "__main__":
    main()
