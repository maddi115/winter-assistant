"""L1 - the tests. They need no answers from you: your own later notes are the answer key.

  test 1  she sees only the older notes and says which subjects you'll come back to. Code opens the later notes and counts.
          She has to beat "just pick whatever was mentioned most". Your help is off here, or a good score could be your work.
  test 2  she gets real lines of yours that she didn't learn from. Does she pick the right tool, and none when none fits?
  test 3  her action against one from the same writer without your notes. You see both without knowing which is whose (M0_menu.py).
"""
import json
import math
import random
from collections import Counter, defaultdict

import L4_bank
from L2_diamonds import terms
from L7_tools import choose
from W5_writer import answers_in, dicts, num, shape, text

SUBJECTS, LEAST_FILES = 40, 12
# questions that say something about how much a subject matters. She can think of new ones (invent), and they only stay if they help
START = ["Does he say why this matters to him?", "Does he say what he wants to do next about it?", "Is there a detail like a number, a place or a price?",
         "Is it something he does or makes himself?", "Does he sound excited or annoyed about it?", "Is it a problem that isn't solved yet?"]
JUDGE = ("You get lines about one subject from someone's older notes. Answer every question about them.\n1 = yes, 2 = no, 3 = can't tell\n"
         'Reply ONLY as JSON, one number for every question, in order: {"answer": [1, 2, 3]}')
INVENT = ("Someone kept coming back to some subjects in his notes, and forgot others. The questions so far didn't tell them apart.\n"
          "Give 3 new yes or no questions that could. They have to work for ANY subject, so never name one. Ask what IS there, never what's missing.\n"
          'Reply ONLY as JSON: {"questions": ["...?", "...?", "...?"]}')


def split(files, share, seed=5):
    """(older files, later files, how it was cut). Without good dates, a random part is hidden instead."""
    days = Counter(day for _, _, day in files)
    if files and max(days.values()) <= 0.4 * len(files) and len(days) >= 5:
        order = sorted(files, key=lambda f: (f[2], f[0]))
        n = round(share * len(order))
        while 0 < n < len(order) and order[n][2] == order[n - 1][2]:      # one day is never cut in two
            n += 1
        if len(files) * 0.15 <= n <= len(files) * 0.9:
            return {f[0] for f in order[:n]}, {f[0] for f in order[n:]}, f"before {order[n][2]}"
    order = sorted(files)
    random.Random(seed).shuffle(order)
    n = round(share * len(order))
    return {f[0] for f in order[:n]}, {f[0] for f in order[n:]}, "a random part, because your files don't have useful dates"


def subjects(lines, old, new):
    """[{word, lines, count, back}] = what you wrote about in the older files, and if it came back in the later ones."""
    by, later, day = defaultdict(list), defaultdict(set), {}
    for x in lines:
        day[x.file] = x.day
        for w in set(terms(f"{x.head} {x.text}")):
            if x.file in old:
                by[w].append(x)
            elif x.file in new:
                later[w].add(x.file)
    common = 0.4 * len(old)                                   # a word in nearly every file is no subject
    rows = [{"word": w, "lines": v, "files": len({x.file for x in v})} for w, v in by.items()]
    rows = [r for r in rows if 2 <= r["files"] <= max(3, common)]
    rows.sort(key=lambda r: (-r["files"], -len(r["lines"]), r["word"]))
    rows = rows[:SUBJECTS]
    cut = sorted(len(later[r["word"]]) for r in rows)[len(rows) // 2] if rows else 0
    for n, r in enumerate(rows):
        r["back"] = len(later[r["word"]]) >= max(1, cut)      # it came back at least as often as the middle one
        r["rank"] = n
        r["last"] = max(x.day for x in r["lines"])
    recent = sorted((r["last"] for r in rows), reverse=True)[:max(1, len(rows) // 3)]
    for r in rows:
        r["facts"] = [r["rank"] < len(rows) / 3, r["rank"] >= 2 * len(rows) / 3, r["last"] in recent, len(r["lines"]) >= 2 * r["files"]]   # plain facts: counted, no AI
    return rows


MANY = ("You get subjects from someone's older notes, each with some lines about it. Answer every question for every subject.\n1 = yes, 2 = no, 3 = can't tell\n"
        'Reply ONLY as JSON, for every subject one number for each question, in order: {"subjects": [{"subject": 1, "answer": [1, 2, 3]}]}')


def judge(mind, rows, questions, tell, label):
    """MiniMax does 10 subjects at once. Qwen does them one by one, and also the ones MiniMax left out."""
    asked = "\n\nQuestions:\n" + "\n".join(f"{i}. {q}" for i, q in enumerate(questions, 1))
    left = list(rows)
    for s in range(0, len(rows), 10):
        if not mind.online:
            break
        part = rows[s:s + 10]
        tell(f"{label} · subject {s + len(part)} of {len(rows)}")
        d = mind.only_far(MANY, "\n\n".join(f"Subject {n}: {r['word']}\n" + "\n".join("- " + x for x in some(r)) for n, r in enumerate(part, 1)) + asked,
                          shape(subjects=shape(subject="int", answer="ints")), 900, "test 1") or {}
        for x in dicts(d.get("subjects")):
            n = num(x.get("subject"))
            if n and 1 <= n <= len(part) and part[n - 1] in left:
                part[n - 1].setdefault("said", []).extend(answers_in(x, "answer", len(questions), (1, 2, 3)))
                left.remove(part[n - 1])
    for n, r in enumerate(left, 1):
        tell(f"{label} · subject {n} of {len(left)}")
        d = mind.near.json([{"role": "system", "content": JUDGE}, {"role": "user", "content": f"The subject: {r['word']}\n\nLines:\n" + "\n".join("- " + x for x in some(r)) + asked}], shape(answer="ints"), 60)
        r.setdefault("said", []).extend(answers_in(d, "answer", len(questions), (1, 2, 3)))


def some(r):
    """5 lines about a subject, one from every file first."""
    shown, seen = [], set()
    for x in r["lines"]:
        if x.file not in seen or len(r["lines"]) <= 5:
            shown.append(x.text)
            seen.add(x.file)
    return shown[:5]


def weigh(rows):
    """What every answer is worth, learned by counting: how much more often a yes came back than a no."""
    yes_all = sum(r["back"] for r in rows)
    out = []
    for i in range(len(_marks(rows[0])) if rows else 0):
        w = {}
        for value in (True, False):
            hit = sum(r["back"] for r in rows if _marks(r)[i] is value)
            miss = sum(not r["back"] for r in rows if _marks(r)[i] is value)
            w[value] = math.log((hit + 1) / (yes_all + 2)) - math.log((miss + 1) / (len(rows) - yes_all + 2))
        out.append(w)
    return out


def _marks(r):
    return [{1: True, 2: False}.get(a) for a in r.get("said", [])] + list(r["facts"])


def points(r, weights):
    return sum(w[m] for m, w in zip(_marks(r), weights) if m is not None)


def without_itself(rows):
    """How many she gets right in the practice part when each subject is judged by the others only."""
    good = 0
    for r in rows:
        w = weigh([x for x in rows if x is not r])
        good += (points(r, w) > 0) == r["back"]
    return good


def luck(only_her, only_other):
    """The chance of a difference like this when both are equally good."""
    n = only_her + only_other
    return sum(math.comb(n, k) for k in range(only_her, n + 1)) / 2 ** n if n else 1.0


def test_1(bank, mind, files, lines, tell=lambda x: None):
    """Practice on the oldest part, then the real test on a part she never saw the answers of."""
    have = {x.file for x in lines}
    files = [f for f in files if f[0] in have]
    if len(files) < LEAST_FILES:
        return _save(bank, "test 1", {"verdict": "can't", "why": f"it needs at least {LEAST_FILES} files, and there are {len(files)}"})
    old, new, how = split(files, 0.7)
    inside = [f for f in files if f[0] in old]                # the practice part never looks at the files of the real test
    a, b, _ = split(inside, 0.6)
    practice, real = subjects(lines, a, b), subjects(lines, old, new)
    if len(practice) < 10 or len(real) < 10 or len({r["back"] for r in practice}) < 2 or len({r["back"] for r in real}) < 2:
        return _save(bank, "test 1", {"verdict": "can't", "why": "there are too few subjects that come back in more than one file"})
    questions = list(START)
    judge(mind, practice, questions, tell, "practice")
    good = without_itself(practice)
    extra = invent(mind, practice, questions)
    if extra:                                                 # she got some wrong, so she tries better questions
        for r in practice:
            r["kept"] = list(r["said"])
        judge(mind, practice, extra, tell, "practice, new questions")
        if without_itself(practice) > good:
            questions += extra
        else:
            for r in practice:
                r["said"], extra = r["kept"], []
    weights = weigh(practice)
    judge(mind, real, questions, tell, "the real test")
    half = len(real) // 2
    hers = sorted(real, key=lambda r: (-points(r, weights), r["rank"]))[:half]
    most = real[:half]                                        # already sorted by how often it was mentioned
    mine, other = sum(r["back"] for r in hers), sum(r["back"] for r in most)
    chance = luck(sum(r["back"] for r in hers if r not in most), sum(r["back"] for r in most if r not in hers))
    verdict = "wins" if mine > other and chance <= 0.1 else "close" if mine >= other else "loses"
    with bank.db:
        bank.db.execute("DELETE FROM questions")
        for q, w in zip(questions, weights):
            bank.db.execute("INSERT INTO questions VALUES(?,?,?,?)", (q, w[True], w[False], "hers" if q in extra else "start"))
    unknown = sum(x == 3 or x == 0 for r in real for x in r["said"])
    return _save(bank, "test 1", {"verdict": verdict, "hers": mine, "most": other, "of": half, "came_back": sum(r["back"] for r in real), "subjects": len(real), "luck": round(chance, 2), "cut": how,
                                  "older": len(old), "later": len(new), "unknown": unknown, "answers": len(real) * len(questions), "new_questions": extra})


def invent(mind, rows, questions):
    w = weigh(rows)
    wrong = [r for r in rows if (points(r, w) > 0) != r["back"]][:8]
    if not wrong:
        return []
    lines = [(n, f"{'came back to' if r['back'] else 'forgot'}: {r['lines'][0].text}") for n, r in enumerate(wrong, 1)]
    said, _ = mind.write("think of better questions", INVENT, lines, shape(questions="strs"), "The questions so far:\n" + "\n".join(questions) + "\n\nLines she got wrong:", 160)
    names = {r["word"] for r in rows}
    out = [text(q, 140) for q in (said.get("questions") if isinstance(said.get("questions"), list) else [])]
    return [q for q in dict.fromkeys(out) if q.endswith("?") and q not in questions and not set(terms(q)) & names][:3]


def test_2(bank, mind, tell=lambda x: None, most=24):
    """The question is a line of yours that no check came from. For lines she dropped, the right answer is: none."""
    topics, asked = [t for t in bank.topics() if t["title"]], []
    for t in topics:
        used = {c["line"] for c in bank.checks(t["id"])} | {i for x in json.loads(t["learned"]) for i in x["from"]}
        asked += [(r["text"], t["id"]) for r in bank.lines_of(t["id"]) if r["id"] not in used][:3]
    asked = asked[:most]
    loose = [r["text"] for r in bank.all("SELECT text FROM lines WHERE topic IS NULL AND state='dropped' ORDER BY key")]
    words = {w for t in topics for w in json.loads(t["words"])}
    asked += [(x, None) for x in loose if not set(terms(x)) & words][:max(4, len(asked) // 3)]
    if sum(t is not None for _, t in asked) < 4:
        return _save(bank, "test 2", {"verdict": "can't", "why": "she needs more topics first, with lines she didn't use yet"})
    good, wrong_tool, missed = 0, 0, 0
    for n, (said, want) in enumerate(asked, 1):
        tell(f"which tool fits? · {n} of {len(asked)}")
        got = choose(bank, mind, said)
        got = got["id"] if got else None
        good += got == want
        wrong_tool += got is not None and got != want
        missed += got is None and want is not None
    return _save(bank, "test 2", {"verdict": "good" if good >= 0.8 * len(asked) else "weak", "right": good, "of": len(asked), "wrong_tool": wrong_tool, "missed": missed,
                                  "none": sum(t is None for _, t in asked)})


def _save(bank, name, result):
    bank.do("INSERT INTO tests(time, name, result) VALUES(?,?,?)", L4_bank.now(), name, json.dumps(result))
    return result


def last(bank, name):
    r = bank.one("SELECT time, result FROM tests WHERE name=? ORDER BY id DESC LIMIT 1", name)
    return (r["time"], json.loads(r["result"])) if r else None
