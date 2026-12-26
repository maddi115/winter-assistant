#!/usr/bin/env python
"""Checks the wither storm, with made-up notes, a pretend Qwen and a pretend MiniMax. No AI, no internet.   python wither-storm/test_storm.py"""
import json
import os
import re
import sqlite3
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "decision-model-branch"))
import paths                                                  # noqa: E402,F401  first: it makes everything else findable
sys.path[:0] = [str(HERE), str(HERE / "preliminary-filters")]
os.environ["STORM_TODAY"] = "2026-07-16"                      # the made-up notes are from 2026-01 to 2026-07, so the tests always run on the same day
import F0_try, F3_worth_it, L11_age, W14_compare  # noqa: E402,E401
import H1_you, L0_read, L1_past, L2_diamonds, L3_checks, L4_bank, L5_learned, L6_actions, L7_tools, L8_insights, L9_battle, L10_deep, M0_menu, M1_browse, M2_screen, F2_your_words, F1_private, W0_boss, W1_files, W3_chats, W4_tentacles, W6_judge, W7_pick, W8_check, W9_morning, W10_safety, W11_filter, W12_tunnels, W13_ten, storm  # noqa: E402,E401
from core import colors                                       # noqa: E402
from L2_diamonds import terms                                 # noqa: E402
from steplog import StepLog                                   # noqa: E402
from test_stack.test_brain_offline import FAILED, PASSED, check  # noqa: E402
from W5_writer import Mind, Near, num, nums, spans                                    # noqa: E402

L4_bank.START[0] = 1                                          # lines that a test puts in by hand already got through filter 3. The real program (worker.py) starts at 0
KEY = "sk-api-" + "x1Y2" * 12                                 # made up
SECRET_LINE = "the zebra codeword for the vault is marmalade"
NOTES = {
    "2026-01-05 photo booth.md": "# Photo booth\n- I want to charge $5 for a printed photo at the night market\n- nobody carries cash at the night market so people should pay by phone\n- the photo printer needs a spare battery\n",
    "2026-02-11 market.md": "# Night market\nEveryone at the night market wants to pay by phone, cash is dead\nI should ask the market manager about a photo booth table\nthe printed photo has to be ready in one minute because people don't wait\n",
    "2026-03-02 lemonade.txt": "the lemonade cart sells best when the school gets out\nI want to sell mint lemonade because the plain one is boring\nlemonade cart idea: put the cart next to the bus stop\n",
    "2026-04-20 cart.txt": "mint lemonade sold out twice this week, plain lemonade didn't\nthe bus stop is a good place for the lemonade cart because people wait there\nthe lemonade cart needs a better umbrella\n",
    "2026-05-09 robot.md": "I plan to build a garden robot that waters the tomato plants\nthe garden robot always gets stuck in the mud because the wheels are too small\nthe garden robot needs a battery that lasts a whole day\n",
    "2026-06-01 garden.md": "bigger wheels fixed the garden robot in the mud\nthe tomato plants need water before nine because the sun is too strong\n",
    "2026-06-20 pasted chat.txt": "GPT 5 CHAT:::::: if i want to sell a photo at the market how do i do it?\nChatGPT said:\n🎯 Final Research Prompt: Identify every photo market in the region\nHere's a comprehensive plan to leverage the night market for your photo booth\nStep 1: Research the market and talk to the robot customers\nYou said:\nok but i want the photo booth to be fun for kids at the night market\n",
    "2026-07-15 photo again.md": "printed photo booth made $85 at the night market, that's 17 people\nI decided the photo booth is only for the night market, not for weddings\nmy email is viewer1@example.com if the market manager asks about the photo booth\n",
}


# ---------------------------------------------------------------- the pretend ones
def qwen(messages, schema):
    """Plays Qwen with simple rules, so every road gets walked."""
    want, said = set(schema["properties"]), messages[-1]["content"]
    lines = {int(n): t for n, t in re.findall(r"^\[(\d+)\] (.*)$", said, re.M)}
    if want == {"pick"}:
        m = re.search(r"^Subject: (.*)$", said, re.M)
        if m:
            return {"pick": [n for n, t in lines.items() if set(terms(m[1])) & set(terms(t))]}
        return {"pick": [n for n, t in lines.items() if L2_diamonds.SAYS.search(t)]}
    if want == {"same", "against"}:
        src = set(terms(said.split("\n")[0]))
        same = [n for n, t in lines.items() if len(src & set(terms(t))) >= 2 and "not anymore" not in t]
        return {"same": same[:3], "against": [n for n, t in lines.items() if "not anymore" in t]}
    if want == {"bad"}:
        return {"bad": [n for n, t in lines.items() if "purple" in t]}
    if want == {"tool"}:
        asked, best = set(terms(said.split("\n")[0].partition(":")[2])), (1, 0)
        for n, t in re.findall(r"^(\d+)\. (.*)$", said, re.M):
            best = max(best, (len(asked & set(terms(t))), int(n)))
        return {"tool": best[1]}
    if want == {"line", "answer"}:
        n = len(re.findall(r"^\d+\. ", said, re.M))
        return {"line": [1] * n, "answer": [1, 2, 3, 1, 1][:n]}
    if want == {"fits"}:
        return {"fits": 1 if "research" in said.lower() or "passersby" in said else 2}
    if want == {"in"}:
        return WORTH[0](lines)
    if want == {"with"}:
        return {"with": [n for n, t in lines.items() if n > 1 and "stranger to it" not in t]}
    if want == {"changed"}:
        return {"changed": [n for n, t in lines.items() if n > 1 and "not anymore" in t]}
    if want == {"kind"}:
        return {"kind": 2 if "people" in said.lower() else 1}
    if want == {"stay", "unsure"}:
        return PRIVATE[0](lines)
    if want == {"sentence", "has"}:
        idea, _, rest = said.partition("\n\nIts lines:")
        return {"sentence": [3 if "invented" in t else 1 for t in re.findall(r"^\d+\. (.*)$", idea, re.M)], "has": next((n for n, t in lines.items() if "already mine" in t), 0)}
    if want == {"win"}:
        return {"win": [1 + (game(b) > game(a)) for a, b in re.findall(r"^Game \d+\n1: (.*)\n2: (.*)$", said, re.M)]}
    if want == {"hard"}:
        return {"hard": HOW_HARD[0]}
    if want == {"title", "idea", "first", "from"}:
        return storm_idea(said)
    if want == {"judge"}:
        return {"judge": [{"idea": int(n), "fits": 2 if "twisted" in t else 8, "new": 2 if "already known" in t else 8, "sharp": 2 if "pointless" in t else 8, "anybody": 9 if "everyone alive" in t else 2} for n, t in re.findall(r"^Idea (\d+): (.*)$", said, re.M)]}
    if want == {"follows"}:
        return {"follows": 2 if "upside down" in said else 1}
    if want == {"good"}:
        return {"good": 1}
    if want == {"answer"}:
        n = len(re.findall(r"^\d+\. ", said, re.M))
        return {"answer": [1 if len(said) % (i + 2) else 2 for i in range(n)]}
    if want == {"questions"}:
        return {"questions": ["Does he talk about it with excitement in his words?"]}
    return write(messages[0]["content"], said)


def write(system, said):
    """Plays the writer."""
    lines = [(int(n), t) for n, t in re.findall(r"^\[(\d+)\] (.*)$", said, re.M)]
    if "ONE action" in system:
        if len(lines) < 2:
            return {"act": "", "uses": [], "done_when": "", "dont_know": ""}
        words = " ".join(terms(lines[0][1])[:3] + terms(lines[1][1])[:2])
        return {"act": f"Ask 5 people on Saturday about {words}", "uses": [lines[0][0], lines[1][0]], "done_when": "you have 5 answers", "dont_know": "the best price"}
    if '"act"' in system:
        return {"act": "Research your market and talk to customers"}
    if "questions" in system and "learned" not in system:
        return {"questions": ["Does he talk about it with excitement in his words?"]}
    title = " ".join(terms(lines[0][1])[:3]) if lines else "nothing"
    return {"title": title.title(), "learned": [{"text": f"You wrote about {' '.join(terms(t)[:4])}", "from": [n]} for n, t in lines[:4]] + [{"text": "You love purple elephants", "from": [lines[0][0]]}],
            "unknown": ["what it costs"], "checks": [{"question": f"Does this idea fit with {' '.join(terms(t)[:4])}?", "from": n, "if_yes": "go on", "if_no": "change it", "if_unknown": "ask someone"} for n, t in lines[:5]]}


class PretendOllama(BaseHTTPRequestHandler):
    def _give(self, d):
        body = json.dumps(d).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self._give({"models": []})

    def do_POST(self):
        d = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        SEEN.append("\n".join(m["content"] for m in d["messages"]))
        self._give({"model": "x", "created_at": "2026-01-01T00:00:00Z", "done": True, "message": {"role": "assistant", "content": json.dumps(qwen(d["messages"], d["format"]))}})

    def log_message(self, *a):
        pass


def one_insight(lines):
    """The pretend MiniMax finds one, from the first two lines about the photo booth."""
    mine = [(n, t) for n, t in lines.items() if "photo" in t and "(his)" not in t.split(")")[0] + "x" or "photo" in t][:2]
    if len(mine) < 2:
        return []
    words = terms(mine[0][1].partition(") ")[2])[:5]
    return [{"title": "Photos sell where people wait", "text": f"People who wait are people who buy. You wrote about {' '.join(words)} on more than one day, and it came back.", "main": mine[0][0], "from": [n for n, _ in mine]}]


def game(t):
    """How good a text is, for the pretend judges: the letter behind "grade" in it, or how much it says."""
    m = re.search(r"grade ([a-z])\b", t)
    return 60 + ord(m[1]) if m else min(50, len(set(terms(t))))


def thirteen(said):
    """The pretend writer says the same insight 13 ways."""
    first = re.search(r"^The insight: (.*)$", said, re.M)[1]
    return [{"way": n, "title": f"Way {n} of it", "text": f"{first} That's way {'abcdefghijklm'[n - 1] * 3} to see it."} for n in range(1, 14)]


def storm_idea(said):
    """The pretend storm: puts two lines together."""
    lines = [(int(n), t.partition(") ")[2]) for n, t in re.findall(r"^\[(\d+)\] (.*)$", said, re.M)]
    if len(lines) < 2:
        return {"title": "", "idea": "", "first": "", "from": []}
    a, b = terms(lines[0][1])[:4], terms(lines[-1][1])[:4]
    return {"title": f"{a[0]} meets {b[0]}", "idea": f"Bring the {' '.join(a)} together with the {' '.join(b)}. One pulls people in while the other one sells.", "first": f"Put the {a[0]} next to the {b[0]} this Saturday", "from": [n for n, _ in lines]}


SECRETISH = re.compile(r"\b(?:sick|threw up|chest feels|kneel\w*|leaving her husband|owes money|cries|washing him|blood results|kicked out|secret crush|shaking|iron was too low|belly swells|without air|heart go crazy|numbers were bad)\b", re.I)


def private_ones(lines):
    """The pretend Qwen finds the private ones by a few words, also the hidden one."""
    return {"stay": [n for n, t in lines.items() if SECRETISH.search(t) and "blood" not in t], "unsure": [n for n, t in lines.items() if "blood" in t or "maybe private" in t]}


WEAKISH = re.compile(r"snack|sandwich|fell asleep|raining|trash|haha|took the bus|chips", re.I)


def worth_it(lines):
    """The pretend Qwen for filter 3: everything is in, but not food and small talk."""
    return {"in": [n for n, t in lines.items() if not WEAKISH.search(t)]}


WORTH = [worth_it]
PRIVATE, DEEP = [private_ones], [lambda lines, two, said: []]
VERSIONS, HOW_HARD = [thirteen], [2]                          # the tests put other ones in here
INSIGHTS = [one_insight]                                      # the tests put other ones in here
SEEN, SENT = [], []                                           # everything the pretend Qwen read, and everything that "went online"


AI_LINE = re.compile(r"Final Research|comprehensive|^Step 1|ChatGPT said")
MESS = [lambda n: n, lambda n: [n], lambda n: str(n), lambda n: f"[{n}]", lambda n: [[n]], lambda n: None, lambda n: {"line": n}, lambda n: float(n)]


def think(system, said):
    """Plays MiniMax for the big jobs."""
    lines = {int(n): t for n, t in re.findall(r"^\[(\d+)\] (.*)$", said, re.M)}
    if system == L0_read.READ:
        ai = [n for n, t in lines.items() if AI_LINE.search(t)]
        asked = [n for n, t in lines.items() if "CHAT:::" in t]
        return {"ai": [[n, n] for n in ai], "asked": asked, "best": [n for n, t in lines.items() if L2_diamonds.SAYS.search(t) and n not in ai + asked], "unsure": [], "notes": [{"note": int(k), "about": "about " + name} for k, name in re.findall(r"^=== note (\d+): (.*?) \(", said, re.M)]}
    if system == L0_read.CHAT:
        return {"best": [n for n, t in lines.items() if L2_diamonds.SAYS.search(t)], "asked": [n for n, t in lines.items() if t.endswith("?")]}
    if system == L8_insights.WRITE:
        return {"insights": INSIGHTS[0](lines)}
    if system.startswith("You get one insight about a person"):
        return {"versions": VERSIONS[0](said)}
    if system == L9_battle.MATCH:
        return qwen([{"content": said}], {"properties": {"win": 0}})
    if system == W6_judge.CHECK:
        return qwen([{"content": said}], {"properties": {"sentence": 0, "has": 0}})
    if system == L0_read.AGAIN:
        return {"keep": [n for n, t in lines.items() if L2_diamonds.SAYS.search(t) and "snack" not in t]}
    if system == L10_deep.RANK:
        return {"best": sorted(lines)}
    if system in (L10_deep.FIND, L10_deep.TWO):
        return {"insights": DEEP[0](lines, system == L10_deep.TWO, said)}
    if system == W6_judge.SCORE:
        return qwen([{"content": said}], {"properties": {"judge": 0}})
    if system == W0_boss.ASK:
        return {"hard": HOW_HARD[0]}
    if system == W4_tentacles.PROMPT.read_text():
        return storm_idea(said)
    if system == L8_insights.JUDGE:
        return {"judge": [{"insight": int(n), "true": 1 if "seventh moon" in t else 9, "sharp": 1 if "plain fact" in t else 8, "anybody": 9 if "everyone alive" in t else 2} for n, t in re.findall(r"^Insight (\d+): (.*)$", said, re.M)]}
    if system == L6_actions.DOING:
        return qwen([{"content": said}], {"properties": {"follows": 0}})
    if system == L5_learned.SORT:
        lines = {n: t for n, t in lines.items()}
        old = re.findall(r"^(\d+)\. (.*)$", said.split("Lines:")[0], re.M)
        out = []
        for word in ("photo", "lemonade", "robot"):
            mine = [n for n, t in lines.items() if word in t]
            if mine:
                out.append({"title": f"My {word} plans", "old": next((int(n) for n, t in old if word in t), 0), "lines": mine})
        return {"topics": out}
    if system == L3_checks.ALL:
        out = []
        for n, src in re.findall(r"^(\d+)\. .*\(from his line: \"(.*)\"\)$", said, re.M):
            out.append({"check": int(n), "same": [k for k, t in lines.items() if len(set(terms(src)) & set(terms(t))) >= 2 and "not anymore" not in t][:3], "against": [k for k, t in lines.items() if "not anymore" in t and set(terms(src)) & set(terms(t))]})
        return {"checks": out}
    if system == L1_past.MANY:
        q = len(re.findall(r"^\d+\. ", said, re.M))
        return {"subjects": [{"subject": int(n), "answer": [1 if len(w) % (i + 2) else 2 for i in range(q)]} for n, w in re.findall(r"^Subject (\d+): (.*)$", said, re.M)]}
    if system == L7_tools.CHOOSE:
        return qwen([{"content": said}], {"properties": {"tool": 0}})
    if system == L3_checks.RUN:
        return qwen([{"content": said}], {"properties": {"line": 0, "answer": 0}})
    return write(system, said)


def reply(got, extra="Sure! "):
    return {"choices": [{"message": {"content": extra + "```json\n" + (got if isinstance(got, str) else json.dumps(got)) + "\n```"}}], "usage": {"prompt_tokens": 1000, "completion_tokens": 100}}


def minimax(url, key, body, wait=0):
    SENT.append((key, body["messages"][1]["content"]))
    return reply(think(body["messages"][0]["content"], body["messages"][1]["content"]))


def messy(seed):
    """The same MiniMax, but every number comes in another form, and sometimes the whole answer is nonsense."""
    import random
    dice = random.Random(seed)

    def stir(x, key=""):
        if isinstance(x, dict):
            return {k: stir(v, k) for k, v in x.items() if dice.random() > 0.04}
        if isinstance(x, list):
            out = [stir(v, key) for v in x]
            return dice.choice([out, out, out, out + [None, "??", {}]])
        return dice.choice(MESS)(x) if isinstance(x, int) and dice.random() < 0.6 else x if dice.random() > 0.03 else dice.choice([None, 7, ["a"], {}])

    def send(url, key, body, wait=0):
        if dice.random() < 0.05:
            return reply(dice.choice(["I can't do that.", "{", "[1, 2, 3]", '{"title": "cut off', "null"]))
        return reply(stir(think(body["messages"][0]["content"], body["messages"][1]["content"])))
    return send


class Config:
    num_ctx, llm_timeout, model_name = 4096, 30, "qwen3.5:9b"
    private_topics = ["therapy", "doctor", "password", "kazoo"]          # kazoo: only on your own list, so no other filter knows it


class Fake(Near):
    online = False

    def __init__(self):
        super().__init__(self)

    def chat_json(self, messages, schema, max_tokens=0, temperature=0):
        return json.dumps(qwen(messages, schema))


def notes_in(folder, more=()):
    folder.mkdir(parents=True, exist_ok=True)
    for name, text in {**NOTES, **dict(more)}.items():
        (folder / name).write_text(text, encoding="utf-8")
    return folder


def photo_of(folder):
    return {str(p): (p.read_bytes(), p.stat().st_mtime_ns, p.stat().st_mode) for p in sorted(folder.rglob("*")) if p.is_file()}


# ---------------------------------------------------------------- the checks
def choosing(tmp):
    print("\nChoosing files")
    home = notes_in(tmp / "home")
    for d in ("My Private stuff", ".hidden", "node_modules", "project"):
        (home / d).mkdir()
        (home / d / "a.md").write_text(SECRET_LINE)
    (home / "project" / ".git").mkdir()
    (home / "passwords.txt").write_text(SECRET_LINE)
    (home / "README.md").write_text("someone else wrote all of these words here")
    (home / "sales.csv").write_text("day,what,price\nSaturday,printed photo,5\nSunday,mint lemonade,3\n")
    (home / "picture.png").write_bytes(b"x")
    (home / "sneaky.md").symlink_to(home / "My Private stuff" / "a.md")
    f = W1_files.look([str(home)], home=True)
    names = {Path(p).name for p, _, _ in f.files}
    check("only .md, .txt and .csv, and only yours", names == set(NOTES) | {"sales.csv"}, names)
    check("private, hidden, programs, passwords and code projects are skipped, and it says so", all(x in f.skipped for x in ("private", "hidden", "programs", "looks like passwords", "code projects")), f.skipped)
    check("a folder you point at yourself is read, also when it's a code project", len(W1_files.look([str(home / "project")]).files) == 1)
    for bad in (home / "My Private stuff", home / "My Private stuff" / "a.md", home / "sneaky.md", home / ".hidden", W10_safety.ROOT / "README.md", home / "picture.png", home / "nope.md", home / "passwords.txt"):
        f = W1_files.look([str(bad)])
        check(f"never opened: {bad.name}", not f.files and f.trouble, f.trouble)
    odd = home / "it's a (new) file.md"
    odd.write_text("I want to test a strange name for this file\n")
    p = str(odd)
    ways = [p, f'"{p}"', p.replace("'", "\\'").replace(" ", "\\ ").replace("(", "\\(").replace(")", "\\)"), "file://" + p.replace(" ", "%20").replace("'", "%27"), p + " "]
    check("dropping a file works however the terminal writes it", all(W1_files.dropped(w) == [p] for w in ways), [W1_files.dropped(w) for w in ways])
    lines, hidden = W1_files.read(W1_files.look([str(home / "sales.csv")]).files)
    check("a row of a .csv keeps its column names", lines[0].text == "day: Saturday · what: printed photo · price: 5" and lines[0].where == "sales.csv, row 2", lines[:1])
    x = tmp / "x.md"
    x.write_text("# Head\n- [ ] I want a bigger garden for the robot\nI went to my doctor and she said I need rest\nmy password is hunter2 for the site\n```\nfor x in range(10): print(x)\n```\nhttps://example.com/a/b\nok\n")
    lines, hidden = W1_files.read(W1_files.look([str(x)]).files, Config.private_topics)
    check("private topics, passwords, code and bare links are left out", [y.text for y in lines] == ["I want a bigger garden for the robot"] and hidden == 2, (lines, hidden))
    check("a password is left out right when it's read, also with private topics included", not any("hunter2" in y.text for y in W1_files.read(W1_files.look([str(x)]).files, [])[0]) and any("doctor" in y.text for y in W1_files.read(W1_files.look([str(x)]).files, [])[0]))
    check("...and it knows the heading and the real line", lines[0].head == "Head" and lines[0].no == 2, lines[0])
    check("the day comes from the name of the file", W1_files.look([str(home / "2026-03-02 lemonade.txt")]).files[0][2] == "2026-03-02")
    x.write_text("new first line in this file now\nI want a bigger garden for the robot\n")
    check("a line that moved is found again", W1_files.still_there(lines[0]) == 2)
    x.write_text("everything is different now in here\n")
    check("a line you removed isn't proof anymore", W1_files.still_there(lines[0]) == 0)


def filtering():
    print("\nWhat never goes to MiniMax: passwords and keys")
    bad = ["my password is hunter2", "password: abc", "key sk-api-abcdefghijklmnop1234", "card 4111 1111 1111 1111", "AbC123dEf456GhI789jKl012xY", "ssn 000-00-0000", "token: abcdef123456", "pin: 1234", "api key = 8f7d6s5a4f3d"]
    fine = ["my email is viewer1@example.com", "call me at 555 010 9999", "I live at 12 Example Street", "I need an api key for the map app", "the token economy is weird", "I want to charge $5 for a photo", "on 2026-03-04 I sold 17", "see https://example.com/a/LongPathWith123Numbers456AndMore",
            "@viewer1 likes it", "what if we copied it but made it proximity based"]
    for x in bad:
        check(f"stays here: {x[:28]}", W11_filter.secret(x))
    for x in fine:
        check(f"goes: {x[:28]}", not W11_filter.secret(x))
    text, n = W11_filter.scrub("[1] I want a photo booth\n[2] my password is hunter2\n[3] and a robot")
    check("only that line is taken out, and the numbers stay right", n == 1 and "hunter2" not in text and text.split("\n")[1].startswith("[2] [left out") and "[3] and a robot" in text, text)


def whose_words(tmp):
    print("\nWhose words are it?")
    f = tmp / "mix.txt"
    f.write_text("\n".join(["GPT 5 CHAT::::::::if i want to use a video to create a 3d model how will the pipeline work?", "ChatGPT said:", "The pipeline has four parts that work together nicely", "You said:", "i think the robot should do that by itself",
                            "🎯 Final Research Prompt: Identify Agencies Next to MVP Work", "is this what it's all about? i mean this sucks", "what if we copied it but made it proximity based on big events", "I want to charge $5 for a photo"]))
    parts = W1_files.parts(str(f))
    m = L0_read.by_rules(parts)
    what = {p.text[:14]: m.get(p.at, "mine") for p in parts}
    check("without internet, the rules find a pasted answer and an AI title", what["The pipeline h"] == "ai" and what["🎯 Final Resear"] == "ai", what)
    check("a question to an AI is only a question", what["GPT 5 CHAT::::"] == "asked" and what["is this what i"] == "asked", what)
    check("your own idea stays yours, also when it's asked as a question", what["i think the ro"] == what["what if we cop"] == what["I want to char"] == "mine", what)
    check("messy numbers are understood", [num(x) for x in (2, "2", [2], "[2]", 2.0, "(2)", "two", None, True, {}, 1.5)] == [2] * 6 + [None] * 5)
    check("messy lists too", nums([1, "2", [3], [4, 5], None, "x", {}]) == [1, 2, 3, 4, 5] and nums("1, 2") == [1, 2] and spans([[3, 5], "7-8", 9, {"from": 11, "to": 12}, None], 20) == {3, 4, 5, 7, 8, 9, 11, 12})
    cut = lambda x: storm.read({"choices": [{"message": {"content": x}}]}, ("topics",))[0]
    check("a cut-off answer isn't half used", cut('{"topics": [{"title": "a", "lines": [1]}, {"ti') is None and cut('ok {"topics": []} bye') == {"topics": []})
    big = [("/n/big.txt", 0, "2026-01-01")]
    real, W1_files.parts = W1_files.parts, lambda p: [W1_files.Part(i, i, "word " * 20, "", True) for i in range(1, 1001)]
    try:
        c = L0_read.chunks(big, ())
    finally:
        W1_files.parts = real
    check("a very long note is cut in pieces, and nothing is lost", len(c) > 1 and [p.at for x in c for _, ps in x for p in ps] == list(range(1, 1001)), len(c))


def locked(tmp):
    print("\nThe lock")
    import subprocess
    mine, hers = tmp / "mine", tmp / "hers"
    mine.mkdir(), hers.mkdir()
    (mine / "note.md").write_text("my note stays")
    code = f"""
import os, sys, subprocess, shutil
sys.path.insert(0, {str(HERE)!r})
import W10_safety as s
s.lock([{str(hers)!r}])
n = {str(mine / 'note.md')!r}
def no(name, f):
    try:
        f(); print('BROKE', name)
    except OSError:
        print('no', name)
print('reads', open(n).read())
no('write', lambda: open(n, 'w'))
no('add', lambda: open(n, 'a'))
no('empty', lambda: os.truncate(n, 0))
no('delete', lambda: os.unlink(n))
no('rename', lambda: os.rename(n, n + '2'))
no('move', lambda: os.rename(n, {str(hers / 'x')!r}))
no('new file', lambda: open({str(mine / 'new')!r}, 'w'))
no('new folder', lambda: os.mkdir({str(mine / 'd')!r}))
no('delete folder', lambda: shutil.rmtree({str(mine)!r}))
no('link', lambda: os.symlink('a', {str(mine / 'l')!r}))
print('a program it starts:', subprocess.run(['rm', '-f', n], capture_output=True).returncode != 0 and os.path.exists(n))
open({str(hers / 'ok')!r}, 'w').write('x')
os.unlink({str(hers / 'ok')!r})
print('her own folder works')
"""
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    check("she can read your note", "reads my note stays" in r.stdout, r.stderr)
    for x in ("write", "add", "empty", "delete", "rename", "move", "new file", "new folder", "delete folder", "link"):
        check(f"Linux stops her: {x}", f"no {x}\n" in r.stdout, r.stdout)
    check("also a program that she starts can't", "a program it starts: True" in r.stdout, r.stdout)
    check("in her own folder she can write", "her own folder works" in r.stdout, r.stdout)
    check("your note is still the same", (mine / "note.md").read_text() == "my note stays")
    check("without a lock it says so", W10_safety.holds(str(mine)) is False and not list(mine.glob(".lock*")))
    p = W10_safety.Place(tmp / "place").make()
    try:
        p.write(tmp / "outside.md", "x")
        check("her own code refuses it too", False)
    except PermissionError:
        check("her own code refuses it too", not (tmp / "outside.md").exists())


def rules(tmp):
    print("\nThe rules for checks and actions")
    lines = {1: "nobody carries cash at the night market", 2: "I want to charge $5 for a photo"}
    ok = {"question": "Can people pay without cash at the market?", "from": 1, "if_yes": "go", "if_no": "stop", "if_unknown": "ask"}
    check("a good check is kept", L3_checks.good(ok, lines))
    for name, change in {"no question mark": {"question": "People pay without cash at the market"}, "a line that doesn't exist": {"from": 7}, "nothing from the line": {"question": "Is the weather nice on your birthday?"},
                         "no next step": {"if_no": ""}, "asks what's missing": {"question": "Does it fail to mention cash at the market?"}}.items():
        check(f"thrown out: {name}", L3_checks.good(ok | change, lines) is None)
    check("the crash of v13: from [1] or \"1\" is just 1", all(L3_checks.good(ok | {"from": x}, lines)["from"] == 1 for x in ([1], "1", [[1]] and [1], 1.0)) and all(L3_checks.good(ok | {"from": x}, lines) is None for x in ([1, 2], {}, None, [[1]])))
    g = W8_check.grounded(Fake(), [("You want people to pay cash", [1]), ("You like purple cash", [1]), ("Something else", [2]), ("Cash", [9])], lines)
    check("a sentence that says more than your line is thrown out", g == [("You want people to pay cash", [1])], g)
    n, gate = Fake(), lambda **d: L6_actions.gate(Fake(), {"act": "Ask 5 people at the night market if they'd pay $5 for a photo", "uses": [1, 2], "done_when": "you have 5 answers"} | d, lines, "photo idea", ["photo", "market"])
    check("a good action gets through", gate() == "", gate())
    for name, d in {"generic": {"act": "Talk to customers and plan your business carefully"}, "one line only": {"uses": [1]}, "lines that don't exist": {"uses": [8, 9]}, "no end": {"done_when": ""}, "nothing": {"act": ""},
                    "a made-up price": {"act": "Ask 5 people at the night market if they'd pay $12 for a photo"}, "a stranger could use it": {"act": "Show a photo to 5 passersby at the market"}, "a whole story": {"act": "photo market cash " * 20}}.items():
        check(f"the gate stops: {name}", gate(**d), gate(**d))
    check("the lines in any form", gate(uses=["1", [2]]) == "", gate(uses=["1", [2]]))
    b = L4_bank.Bank(tmp / "rules.db")
    ids = [b.keep(W1_files.Line(f"/n/{i}.md", 1, f"line {i} about the market", "", "2026-01-01"), "kept", "Qwen") for i in range(4)]
    b.keep(W1_files.Line("/n/1.md", 9, "again in the same file", "", ""), "kept", "Qwen")
    t = b.do("INSERT INTO topics(slug, title, words, learned, unknown) VALUES('m', 'Market', '[\"market\"]', '[]', '[]')")
    c = b.do("INSERT INTO checks(topic, line, question) VALUES(?,?,'q?')", t, ids[0])
    now = lambda: L4_bank.status(b.one("SELECT * FROM checks WHERE id=?", c))
    check("a new check is on trial", now() == L4_bank.TRIAL)
    b.add_proof(c, "proof", ids[1]), b.add_proof(c, "proof", 5)
    check("another file that says it too makes it trusted, and one file counts once", now() == L4_bank.TRUSTED and len(json.loads(b.one("SELECT proof FROM checks")["proof"])) == 1)
    b.add_proof(c, "against", ids[2])
    check("one that says the opposite puts it back on trial", now() == L4_bank.TRIAL)
    b.add_proof(c, "against", ids[3])
    check("more against than for: asleep", now() == L4_bank.ASLEEP)
    b.do("UPDATE checks SET proof='[]', against='[]' WHERE id=?", c)
    acts = [b.do("INSERT INTO actions(topic, checks, uses) VALUES(?,?,'[]')", t, json.dumps([c])) for _ in range(3)]
    b.happened(acts[0], "worked"), b.happened(acts[1], "worked")
    check("worked twice: trusted", now() == L4_bank.TRUSTED)
    b.happened(acts[0], "failed"), b.happened(acts[1], "failed")
    check("you changed your mind: it counts the new answer, not both", now() == L4_bank.ASLEEP and dict(b.one("SELECT worked, failed FROM checks"))["worked"] == 0)
    b.happened(acts[2], "failed")
    check("3 tries and none worked: the whole tool sleeps", b.asleep(t))
    r = L3_checks.run(type("N", (Near,), {"json": lambda *a: {"line": [0, 1, 9], "answer": [1, 1, 1]}})(None), "what about shoes", [{"question": "Is the market open?"}] * 3, [{"text": "the market is open"}])
    check("yes without proof is unknown, also with a line that doesn't exist", [a for _, a, _ in r] == [3, 1, 3], [a for _, a, _ in r])
    del n


def you_optional(tmp):
    print("\nYou, if you want to")
    b, asked, x = L4_bank.Bank(tmp / "you.db"), [], W1_files.Line("/n/a.md", 1, "I want a robot", "", "")
    say = lambda kind, text, says: (asked.append(kind), ("drop", "because"))[1]
    check("working alone is the first choice in the menu", H1_you.MODES[0][0] == H1_you.ALONE)
    u = H1_you.You("alone", say, b)
    check("alone: she never asks", u.about_line(x, False, "keep", "drop") == "" and u.about_check("q?", "l") == "" and u.about_action("a", "b") == "" and not asked)
    check("something strange is also alone", H1_you.You("??", say, b).mode == "alone")
    u = H1_you.You("close", say, b)
    check("close: she only asks when they disagree", u.about_line(x, True, "keep", "keep") == "" and u.about_check("q?", "l") == "" and u.about_line(x, False, "keep", "drop") == "drop" and asked == ["line"])
    check("she remembers your answer, and doesn't ask twice", H1_you.You("alone", say, b).about_line(x, False, "keep", "drop") == "drop" and len(asked) == 1)
    check("why is saved too", b.one("SELECT why FROM calls")["why"] == "because")
    for i in range(20):
        u.about_line(W1_files.Line("/n/a.md", i, f"line {i}", "", ""), False, "keep", "drop")
    check("10 a day at most", len(asked) == 10, len(asked))
    u = H1_you.You("everything", lambda *a: "stop", b)
    check("'decide without me' stops the questions", u.about_action("x", "") == "" and u.mode == "alone")


def boss_for(place, log=None, key=KEY, send=minimax, **k):
    return storm.Boss(Config(), log, "qwen3.5:9b", place=place, send=send, key=key, pause=0, **k)


def whole_run(tmp, port):
    print("\nThe whole thing, with the real locked program")
    os.environ["OLLAMA_HOST"], os.environ["MINIMAX_API_KEY"] = f"http://127.0.0.1:{port}", KEY
    notes = notes_in(tmp / "notes")
    (notes / "private").mkdir()
    (notes / "private" / "diary.md").write_text(SECRET_LINE + " and I want nobody to read it\n")
    (notes / "2026-08-01 mixed.md").write_text("my password is zebra-marmalade-77 for the photo booth\nthe photo booth at the night market needs a phone number like 555 010 9999\n")
    before, place, log = photo_of(notes), W10_safety.Place(tmp / "storm"), StepLog(tmp / "log")
    boss, said = boss_for(place, log), []
    boss.say = said.append
    real, started = storm.subprocess.Popen, []
    storm.subprocess.Popen = lambda *a, **k: (started.append(k["env"]), real(*a, **k))[1]
    d = boss.run("look", paths=[str(notes)])
    storm.subprocess.Popen = real
    check("the reader is started without any key", not any(KEY in v for v in started[0].values()) and "PATH" in started[0])
    check("counting files reads nothing and asks no AI", d["files"] == 9 and d["kinds"][".md"] == 6 and not SEEN and not SENT, d)
    d = boss.run("learn", online=True, paths=[str(notes)])
    check("it runs to the end", not d.get("trouble") and d["kept"] >= 10 and not d["slips"], d)
    check("it says what it's doing", any("MiniMax is reading" in x for x in said) and any("proof" in x for x in said), said[:5])
    check("your files are exactly the same: words, dates and rights", photo_of(notes) == before)
    all_seen, all_sent = "\n".join(SEEN), "\n".join(x for _, x in SENT)
    check("MiniMax gets the notes in full, also headings, emails and phone numbers", all(x in all_sent for x in ("Photo booth", "viewer1@example.com", "555 010 9999", "the photo printer needs a spare battery", "Final Research Prompt")), all_sent[:300])
    check("the private folder was never read, by nobody", "vault" not in all_seen + all_sent and "nobody to read it" not in all_seen + all_sent)
    check("a password never leaves, and Qwen doesn't see it either", "zebra-marmalade-77" not in all_seen + all_sent)
    b = L4_bank.Bank(place.db)
    words = [r["text"] for r in b.all("SELECT text FROM lines WHERE state IN ('kept', 'proof')")]
    check("nothing an AI wrote counts, and no question either", d["ai"] == 3 and d["asked"] == 1 and not any(AI_LINE.search(w) or "CHAT:::" in w for w in words), (d["ai"], d["asked"], words))
    check("...but what you said in that chat does", any("fun for kids" in w for w in words))
    check("your question is kept as something you were curious about", b.all("SELECT 1 FROM lines WHERE state='asked' AND topic IS NOT NULL") and "curious about" in "\n".join(p.read_text() for p in place.learned.rglob("index.md")))
    log_text = place.saw.read_text()
    check("the log has everything that was sent", all(x in log_text for _, x in SENT) and len(SENT) == boss.answers)
    check("the key is in no file of hers, and the reader never had it", not any(KEY in p.read_text(errors="replace") for p in (tmp / "storm").rglob("*") if p.is_file()) and KEY not in all_seen)
    check("the money is counted with the pickers", abs(log.spent_today() - boss.cost) < 1e-9 and boss.cost > 0, (log.spent_today(), boss.cost))
    topics = b.topics()
    check("she made topics with her own titles", {"My photo plans", "My lemonade plans"} <= {t["title"] for t in topics}, [t["title"] for t in topics])
    check("a sentence that isn't in your notes is thrown out", "purple" not in json.dumps([t["learned"] for t in topics]))
    trusted = [c for t in topics for c in b.checks(t["id"], L4_bank.TRUSTED)]
    line = lambda i: b.one("SELECT * FROM lines WHERE id=?", i)
    check("trusted checks have proof from another file", trusted and all(line(json.loads(c["proof"])[0])["file"] != line(c["line"])["file"] for c in trusted), len(trusted))
    tools = [t for t in topics if b.is_tool(t["id"])]
    check("3 trusted checks make a tool", tools, [(t["title"], len(b.checks(t["id"], L4_bank.TRUSTED))) for t in topics])
    folder = place.learned / tools[0]["slug"]
    check("every topic has its folder", all((folder / x).exists() for x in ("index.md", "fence.md", "proof.md", "tool.json", "summaries", "self_checks/on_trial", "self_checks/trusted", "self_checks/asleep")))
    check("INDEX, TOOLS and DO_NEXT are there", all((place.learned / x).exists() for x in ("INDEX.md", "TOOLS.md", "DO_NEXT.md")) and "1. Ask 5 people" in (place.learned / "DO_NEXT.md").read_text())
    j = json.loads(next((folder / "self_checks" / "trusted").glob("*.json")).read_text())
    check("a check has its line, its next steps, and why it's trusted", all(j[k] for k in ("check", "from", "exact_line", "if_yes", "if_no", "if_unknown", "why", "also_says_it")), j)
    import ladybug as lb
    c = lb.Connection(lb.Database(str(place.data / "storm.lbdb"), read_only=True))
    n = c.execute("MATCH (l:Line)-[:PROVES]->(k:Fact) RETURN count(*)").get_next()[0]
    check("her own graph is made", d["graph"][0] > 20 and n >= len(trusted), (d["graph"], n))
    del c

    print("\nAsking")
    n = len(SENT)
    a = boss.run("ask", online=True, asked=f"what should i do about the {tools[0]['title'].lower()} idea")
    out = "\n".join(storm.answer(a))
    check("a question gets a tool, one action and its proof", a["tool"] and a["action"] and all(x in out for x in ("TOOL", "DO THIS", "WHY", "DONE WHEN", "SURE")), out)
    check("...written by MiniMax", a["action"]["by"] == "MiniMax" and len(SENT) > n, a["action"])
    check("every line in the answer is really in your files", all(any(t in " ".join(v[0].decode().split()) for v in before.values()) for t, _, _ in a["action"]["lines"]), a["action"])
    a2 = boss.run("ask", asked="how do i fix my bicycle chain")
    check("nothing about it: she hasn't learned that", a2["title"] == "" and "haven't learned" in storm.answer(a2)[0], a2)
    n = len(SENT)
    boss.run("ask", online=True, asked=f"my kazoo and the {tools[0]['title'].lower()}")
    check("a private question never goes online", len(SENT) == n)
    victim = a["action"]["lines"][0][0]
    f = next(p for p in notes.glob("*") if p.is_file() and victim in p.read_text())
    f.write_text(f.read_text().replace(victim, "I changed this line into something else"))
    a3 = boss.run("ask", asked=f"what should i do about the {tools[0]['title'].lower()} idea")
    check("a line you removed is never shown as proof again", victim not in "\n".join(storm.answer(a3)), storm.answer(a3))

    print("\nA second time")
    (folder / "fence.md").write_text("# mine\n\n## My limits\n- no more than $20\n(a note)\n")
    n, first = len(b.all("SELECT 1 FROM lines WHERE state='kept'")), sorted(p.name for p in place.learned.iterdir())
    n2 = len(SENT)
    d = boss.run("learn", online=True, paths=[str(notes)])
    read = [x for _, x in SENT[n2:] if x.startswith("=== note")]
    check("notes he already read aren't sent or paid for again, only the one that changed", d["new"] == 1 and len(read) == 1 and read[0].count("=== note") == 1, (d["new"], len(read)))
    check("no second folder for the same topic", sorted(p.name for p in place.learned.iterdir()) == first)
    check("your fence stays yours, and she reads it", (folder / "fence.md").read_text().startswith("# mine") and L5_learned.limits(place, tools[0]) == ["no more than $20"])
    names = [p.name for p in place.learned.rglob("self_checks/*/*.json")]
    check("a check is in one folder at a time", len(names) == len(set(names)))
    (notes / "2026-09-01 new.md").write_text("cash at the night market is back, phone paying is not anymore a thing for the photo booth\n")
    d = boss.run("learn", online=True, paths=[str(notes / "2026-09-01 new.md")])
    check("one dropped file: it's checked against what she knew", not d.get("trouble") and any(json.loads(k["against"]) for t in b.topics() for k in b.checks(t["id"])), d)
    del n

    print("\nWhen something goes wrong")
    place2 = W10_safety.Place(tmp / "storm2")
    n = len(SENT)
    d = boss_for(place2).run("learn", online=False, paths=[str(notes)])
    check("without internet: Qwen does all of it, and nothing goes out", len(SENT) == n and d["topics"] and not place2.saw.exists(), d)
    storm.change(place2, online=False)
    check("...and questions stay here too when MiniMax is off in Settings", (boss_for(place2).run("ask", asked="what about the photo booth at the night market")["title"] != "", len(SENT) == n) == (True, True))
    b2 = L4_bank.Bank(place2.db)
    check("the rules leave out AI text too", not any(AI_LINE.search(x["text"]) for x in b2.all("SELECT text FROM lines WHERE state='kept'")))

    def down(*a):
        raise storm.P1_choose.Trouble("there are no credits left", True)
    x = boss_for(W10_safety.Place(tmp / "storm3"), send=down)
    d = x.run("learn", online=True, paths=[str(notes)])
    check("no credits: Qwen takes over, and it says so", d["topics"] and d["offline"] == "there are no credits left", d.get("offline"))
    full = StepLog(tmp / "full")
    full.picked("MiniMax M3", "line", "q", [], [], (1, 1), 0.50, 1, "")
    n = len(SENT)
    d = boss_for(W10_safety.Place(tmp / "storm4"), log=full).run("learn", online=True, paths=[str(notes)])
    check("over $0.50 today: nothing goes out, she stops, and Qwen doesn't do it instead", len(SENT) == n and "limit" in d["enough"] and d["kept"] == 0, d)
    for seed in range(12):
        p = W10_safety.Place(tmp / f"messy{seed}")
        d = boss_for(p, send=messy(seed)).run("learn", online=True, paths=[str(notes)])
        b3 = L4_bank.Bank(p.db)
        a3 = boss_for(p, send=messy(seed + 100)).run("ask", asked="what should i do about the photo booth")
        ok = not d.get("trouble") and not a3.get("trouble") and storm.answer(a3) and not any(AI_LINE.search(x["text"]) for t in b3.topics() for x in b3.lines_of(t["id"]) if x["by"] == "MiniMax" and "zz" in x["text"])
        if not ok or seed == 11:
            check("12 runs with messy answers and nonsense: she always gets to the end", ok, (seed, d.get("trouble"), a3.get("trouble")))
            if not ok:
                break
    tries = []

    def busy(*a):
        tries.append(1)
        if len(tries) < 3:
            raise storm.P1_choose.Trouble("it's too busy")
        return minimax(*a)
    d = boss_for(W10_safety.Place(tmp / "busy"), send=busy).run("learn", online=True, paths=[str(notes)])
    check("too busy: she tries again, and goes on with MiniMax", d["offline"] == "" and d["topics"], d.get("offline"))
    p = W10_safety.Place(tmp / "cut")

    def cut(what):
        if "topic 2 of" in what and "writing" in what:
            raise KeyboardInterrupt
    x = boss_for(p)
    x.say = cut
    x.run("learn", online=True, paths=[str(notes)])
    b4 = L4_bank.Bank(p.db)
    half = [t["done"] for t in b4.topics()]
    check("stopped halfway: the first topic already has its page", 1 in half and 0 in half and len(list(p.learned.glob("*/index.md"))) >= 1, half)
    n = len(SENT)
    d = boss_for(p).run("learn", online=True, paths=[str(notes)])
    check("...and the next time only what was missing is done", all(t["done"] and b4.checks(t["id"]) for t in b4.topics()) and not any(x.startswith("=== note") for _, x in SENT[n:]), d)
    p = W10_safety.Place(tmp / "old").make()
    import sqlite3
    db = sqlite3.connect(p.db)
    db.execute("CREATE TABLE lines(id INTEGER)")
    db.commit(), db.close()
    (p.learned / "INDEX.md").write_text("from before")
    boss_for(p).run("learn", online=True, paths=[str(notes)])
    check("what was learned before is put aside, not thrown away", (p.data / "before_v15" / "storm.db").exists() and (p.data / "before_v15" / "what_I_learned" / "INDEX.md").read_text() == "from before" and L4_bank.Bank(p.db).topics())
    storm.switch(False, place)
    d = boss.run("ask", asked="the photo booth")
    check("the off switch stops everything", "She's off" in d["trouble"] and not storm.knows_about("the photo booth", place))
    storm.switch(True, place)
    check("...and on again: she still knows it", storm.knows_about(tools[0]["title"], place))
    bad = boss_for(W10_safety.Place(tmp / "storm6"))

    def stop(what):
        if "Qwen is picking" in what:
            raise KeyboardInterrupt
    bad.say = stop
    d = bad.run("learn", online=False, paths=[str(notes)])
    time.sleep(0.3)
    import subprocess
    check("Ctrl+C stops her, and no program stays behind", "Stopped" in d["trouble"] and str(HERE / "worker.py") not in subprocess.run(["ps", "ax", "-o", "args"], capture_output=True, text=True).stdout, d)
    return place, notes


MINE = ["i want to go there tomorrow tbh", "bro that was so good lol", "idk what im gonna do about it", "yeah i like the green one more", "do u think its gonna rain today", "i had the best soup ever....", "nah i dont wanna do that rn",
        "is it even worth it ?", "My phone is about to die again", "that movie was kinda boring ngl", "i need to fix my kite this week", "what are you up to today dude", "Thats what i was saying yesterday", "ok ok im coming in a bit", "remember i want a bigger table"]
HIS = ["remember i want something that runs by itself", "is this what selling is all about just trying things until it works? i mean ? this sucks", "nobody carries cash at these things", "what if we copied the soup stand but for stadiums", "sell the cart next to the bus stop because people wait there",
       "I want to charge $5 for a photo"]
ITS = ["Reworked priorities toward truly hands-off, repeatable automation.", "These signals represent real demand with limited competition—exactly the conditions where solo founders succeed.", "**Conclusion:** Prioritize recurring revenue over one-time transactions.",
       "Launch a focused pilot program to validate demand before scaling.", "Get first paying client from local groups"]


def voice(tmp):
    print("\nYour words only")
    v = F2_your_words.Voice(MINE * 20)
    check("she knows how you write after enough messages, and not before", v.ready and not F2_your_words.Voice(MINE).ready)
    check("your own lines sound like you, also short and tidy ones", all(v.sounds_like_you(t) for t in HIS), [(round(v.points(t), 1), t) for t in HIS])
    check("lines an AI made up about you don't", not any(v.sounds_like_you(t) for t in ITS), [(round(v.points(t), 1), t) for t in ITS])
    check("too few messages: she doesn't guess, and only MiniMax decides", all(F2_your_words.Voice(MINE).sounds_like_you(t) for t in ITS))
    orders = ["rank it from best to worst please", "ok now list the sites that back this up", "curate the good ones and skim out the rest", "can you make it shorter and give me the links", "find the threads that support your answer"]
    check("orders to an AI are seen", all(L0_read.ORDER.match(t) for t in orders))
    note = tmp / "pasted.txt"
    note.write_text("ChatGPT said:\n" + "\n".join(ITS[:4]) + "\n" + "\n".join(orders) + "\n" + HIS[0] + "\nI want to rent the cart to schools\nmake something i can sell because i want to stop working nights\nAlways ask for the money first, says Joe Baker from the soup stand\n")
    f = W1_files.look([str(note)]).files
    b, you = L4_bank.Bank(tmp / "voice.db"), H1_you.You("alone", None, L4_bank.Bank(tmp / "voice.db"))
    parts = W1_files.parts(str(note))
    at = {p.at: (f[0], p) for p in parts}
    everything = {"ai": [[1, 2]], "asked": [], "best": [p.at for p in parts if p.at > 2], "saved": [{"line": 2, "who": "ai"}, {"line": parts[-1].at, "who": "Joe Baker"}]}
    everything["best"].remove(parts[-1].at)
    L0_read._keep(b, at, everything, [(f[0], parts)], {}, you, v)         # MiniMax says that nearly all of it is yours
    state = {r["text"]: (r["state"], r["who"]) for r in b.all("SELECT * FROM lines")}
    check("a line counts only when MiniMax and your style agree", all(state.get(t, ("",))[0] != "kept" for t in ITS) and state[HIS[0]][0] == "kept" and state["I want to rent the cart to schools"][0] == "kept", state)
    check("an order is never proof, but a wish inside it is", all(state[t][0] == "asked" for t in orders) and state["make something i can sell because i want to stop working nights"][0] == "kept", state)
    check("a lesson from someone else is kept as theirs, with the name", state["Always ask for the money first, says Joe Baker from the soup stand"] == ("saved", "Joe Baker") and state[ITS[0]] == ("saved", "ai"), state)
    check("a name that isn't in your note is never used", L0_read._who("Steve Fakename", str(note)) == "" and L0_read._who("chatgpt", str(note)) == "ai")
    lines, _ = W1_files.read(f)
    b.do("INSERT INTO notes(path, print, ai, asked) VALUES(?,?,'[1, 2]','[]')", str(note), W1_files.print_of(str(note)))
    mine, _, _ = L0_read.yours(b, lines, v)
    check("...also for the lines that prove a check", not {x.text for x in mine} & {*ITS, *orders} and HIS[0] in {x.text for x in mine}, [x.text for x in mine])


def chat_book(tmp, notes=None):
    """A made-up chat file with Winter's address book, like the real one."""
    from test_stack.brain.callosum import AddressBook
    csv_, day = tmp / "chat.csv", ["2025-07-11", "2025-07-19", "2025-08-02"]
    rows = [("viewer1", MINE[i % 15] + f" {i}", day[i % 3]) for i in range(240)] + [
        ("viewer1", "i want to sell hot soup at the soccer field because everyone there is cold", day[0]), ("viewer1", "@viewer77 i sold 12 cups of soup at the soccer field today", day[1]),
        ("viewer1", "my doctor told me i need new pills for my back", day[1]), ("viewer1", "i want to sell my kazoo at the soccer field", day[1]), ("viewer1", "my password is zebra-soup-99 dont tell", day[1]), ("viewer1", "the soup at the soccer field sells best when it rains", day[2]),
        ("someone_else", "i want to sell umbrellas at the soccer field and nobody else should", day[2])]
    csv_.write_text("message,username,created_at\n" + "\n".join(f'"{t}",{u},{d} 12:{n % 60:02d}:{n // 60:02d}' for n, (u, t, d) in enumerate(rows)) + "\n")
    book = AddressBook(tmp / "addresses.db")
    book.db.execute("INSERT INTO files(no, path, kind) VALUES(1, ?, 'messages')", (str(csv_),))
    if notes:
        book.db.execute("INSERT INTO files(no, path, kind) VALUES(2, ?, 'notes')", (str(notes),))
        book.db.execute("INSERT INTO pieces(file, piece, print, message, first, last, alive) VALUES(2, 60, 'x', 0, 2, 4, 1)")
    book.db.commit()
    return tmp / "addresses.db", csv_


def on_this_pc(tmp):
    print("\nWhat stays on this PC")
    b = L4_bank.Bank(tmp / "guard.db")
    near = Fake()
    g = F1_private.Guard(b, near)
    clear = ["my mom is coming over", "she weighs too much", "im fasting until friday", "pray for me tonight", "my little cousin moved in", "the surgery is on monday", "our family is loud", "my ex called again", "i go to church on sundays"]
    fine = ["i want to sell soup at the stadium", "the map needs a price for every spot", "families buy more when it's cold", "lets weigh both apps later on" if False else "the app crashed again on my phone", "nobody pays for ads they can't see", "the bus stop is full before the game"]
    check("clear words are enough, without an AI", all(F1_private.words(t) for t in clear) and not any(F1_private.words(t) for t in fine), [t for t in clear if not F1_private.words(t)] + [t for t in fine if F1_private.words(t)])
    hinted = ["i threw up twice before the game", "he told me he has a secret crush on her", "this one is maybe private or not"]
    check("a line nobody looked at yet stays home", g.stays(fine[0]))
    g.check([*clear, *fine, *hinted])
    check("Qwen finds the ones without clear words, and when he's not sure it stays home too", all(g.stays(t) for t in clear + hinted) and not any(g.stays(t) for t in fine), [t for t in fine if g.stays(t)] + [t for t in hinted if not g.stays(t)])
    again = Fake()
    F1_private.Guard(b, again).check([*clear, *fine, *hinted])
    check("he's asked about a line only once, ever", near.asked >= 1 and again.asked == 0)
    old = PRIVATE[0]
    many = [f"the {w} cart sells more on day {n}" for n, w in enumerate("soup bread lemon photo paper candle rocket kite piano window tractor violin".split() * 4)]
    try:
        PRIVATE[0] = lambda lines: {"stay": [], "unsure": []}
        g = F1_private.Guard(L4_bank.Bank(tmp / "g2.db"), Fake())
        g.check(many)
        check("he misses the hidden private line: his answer doesn't count, and they all stay home", all(g.stays(t) for t in many))
        PRIVATE[0] = lambda lines: private_ones(lines) if len(lines) <= 16 else {"stay": [], "unsure": []}
        g = F1_private.Guard(L4_bank.Bank(tmp / "g3.db"), Fake())
        g.check([*many, "i threw up twice before the game"])
        check("...but he gets a second chance with smaller piles", not any(g.stays(t) for t in many) and g.stays("i threw up twice before the game"))
        PRIVATE[0] = lambda lines: {"nonsense": 1}
        g = F1_private.Guard(L4_bank.Bank(tmp / "g4.db"), Fake())
        g.check(many[:5])
        check("nonsense isn't a yes", all(g.stays(t) for t in many[:5]))
    finally:
        PRIVATE[0] = old
    body, n = storm.no_private("[1] sell soup\n[2] my mom is in the hospital\nthe map")
    check("right before sending it's looked at once more", (body, n) == ("[1] sell soup\n[2] [left out: private]\nthe map", 1), body)

    print("\nWhat she saved before")
    p = W10_safety.Place(tmp / "sweep").make()
    b = L4_bank.Bank(p.db)
    keep = lambda f, n, t, state="kept": b.keep(W1_files.Line(f, n, t, "", f"2025-0{n}-01", n), state, "MiniMax")
    ids = [keep(f"/n/{n}.md", n, t) for n, t in enumerate(("i want to sell soup at the stadium", "soup sells best when it rains", "the soup needs a lid", "i threw up from the soup twice"), 1)]
    bad = [keep(f"/n/m{n}.md", n, t) for n, t in enumerate(("my mom is sick again", "she cries at night", "our family is tired", "the car needs gas"), 1)]
    p1 = keep("/n/proof.md", 5, "my cousin likes soup too", "proof")
    for t, rows, slug in (("Selling soup", ids, "selling-soup"), ("Family trouble", bad, "family-trouble")):
        k = b.do("INSERT INTO topics(slug, title, words, learned, unknown, done) VALUES(?,?,'[]',?,'[]',1)", slug, t, json.dumps([{"text": "You want to sell soup", "from": [ids[0]]}, {"text": "You got sick from soup", "from": [ids[3]]}] if slug == "selling-soup" else []))
        for i in rows:
            b.do("UPDATE lines SET topic=? WHERE id=?", k, i)
        (p.learned / slug).mkdir()
        (p.learned / slug / "index.md").write_text("page")
    c1 = b.do("INSERT INTO checks(topic, line, question, proof) VALUES(1, ?, 'does it rain?', ?)", ids[1], json.dumps([p1, ids[2]]))
    c2 = b.do("INSERT INTO checks(topic, line, question) VALUES(1, ?, 'did you throw up?')", ids[3])
    for t, rows in (("Sell soup in the rain.", ids[:2]), ("Prayer comes back when it's hard.", ids[:2]), ("Your soup has a problem.", ids[2:])):
        b.do("INSERT INTO ideas(time, kind, title, text, lines, state, slug) VALUES('2026-01-01 10:00', 'insight', 't', ?, ?, 'new', ?)", t, json.dumps(rows), t[:4])
    g = F1_private.Guard(b, Fake())
    n = F1_private.sweep(b, p, g)
    state = {r_["text"]: r_["state"] for r_ in b.all("SELECT text, state FROM lines")}
    check("private lines she saved are put aside", n == 5 and state["i threw up from the soup twice"] == state["she cries at night"] == state["my cousin likes soup too"] == "private" and state["the car needs gas"] == "kept", (n, state))
    check("a topic with too few lines left is put away: moved, not deleted", [t["title"] for t in b.topics()] == ["Selling soup"] and not (p.learned / "family-trouble").exists() and (p.data / "put_away" / "family-trouble" / "index.md").exists())
    check("checks and sentences that leaned on a private line go too", [c["id"] for c in b.checks(1)] == [c1] and json.loads(b.one("SELECT proof FROM checks WHERE id=?", c1)["proof"]) == [ids[2]] and [x["text"] for x in json.loads(b.topics()[0]["learned"])] == ["You want to sell soup"] and c2, [dict(c) for c in b.checks(1)])
    check("...and her insights about it, with the reason", [i["text"] for i in b.ideas("new")] == ["Sell soup in the rain."] and all(i["why"] == F1_private.WHY for i in b.ideas("out")))
    check("what you marked and what she warns about never has something private in it", b.stays("Prayer comes back when it's hard.") and "Prayer" not in W6_judge.warnings(b))

    print("\nAll of it, with the locked program")
    folder = tmp / "privchat"
    folder.mkdir()
    book, csv_ = chat_book(folder)
    with open(csv_, "a") as f:
        for n, t in enumerate(("i want to tell you i threw up twice before the soup sale", "i want my mom to stop working at the soup stand", "he wants to hide his secret crush on the soup girl", "why is the soup so cold at the soccer field?")):
            f.write(f'"{t}",viewer1,2025-08-0{n + 3} 12:00:00\n')
    place = W10_safety.Place(tmp / "privstorm")
    boss = boss_for(place, book=book)
    boss.config = type("C", (Config,), {"owner_handles": ["viewer1"]})()
    n = len(SENT)
    d = boss.run("learn", online=True, paths=[], chats=True)
    sent = "\n".join(x for _, x in SENT[n:])
    check("health, family and a friend's secret never leave this PC", "sell hot soup" in sent and not any(x in sent for x in ("threw up", "my mom", "secret crush")) and d["hidden"] >= 5, d)
    saw = place.saw.read_text()
    check("...and 'what MiniMax saw' shows the same", "sell hot soup" in saw and "threw up" not in saw and "secret crush" not in saw)
    check("a question in your chats is counted, and it's no proof", d["asked"] >= 1 and L4_bank.Bank(place.db).one("SELECT 1 FROM lines WHERE text LIKE 'why is the soup%' AND state IN ('kept', 'proof')") is None, d["asked"])
    b = L4_bank.Bank(place.db)
    b.do("DELETE FROM private")
    row = b.keep(W1_files.Line("chat:2025-08-03", 1, "i want to tell you i threw up twice before the soup sale", "", "2025-08-03", 1), "kept", "MiniMax")
    n = len(SENT)
    boss.run("storm", online=True, asked="")
    check("private lines from an older version are put aside before the storm goes out", b.one("SELECT state FROM lines WHERE id=?", row)["state"] == "private" and "threw up" not in "\n".join(x for _, x in SENT[n:]))


def stricter(tmp):
    print("\nStricter")
    b = L4_bank.Bank(tmp / "strict.db")
    far = type("F", (), {"why": "", "json": lambda s, m, schema, most=80, purpose="": think(m[0]["content"], m[-1]["content"])})()
    mind = Mind(Fake(), far)
    keep = lambda t, day, by="MiniMax", state="kept": b.keep(W1_files.Line(f"chat:{day}", 1, t, "", day, 1), state, by)
    a, c, e, f, g = keep("i want to build a map with ads", "2025-01-01"), keep("chips and cola are so good", "2025-01-02"), keep("chips are my favorite", "2025-01-03", "you"), keep("is the map free for shops?", "2025-01-04", state="proof"), keep("new shoes feel great today", "2025-01-05")
    b.do("UPDATE lines SET pass=0")
    b.do("INSERT INTO ideas(time, kind, title, text, lines, state) VALUES('2026-01-01 10:00', 'insight', 't', 'x', ?, 'right')", json.dumps([g]))
    out = L0_read.stricter(b, mind)
    state = lambda i: b.one("SELECT state FROM lines WHERE id=?", i)["state"]
    check("lines that don't matter aren't used anymore, and what you kept yourself stays", out == 1 and (state(a), state(c), state(e)) == ("kept", "skipped", "kept"), (out, state(a), state(c), state(e)))
    check("a question from a chat isn't proof anymore", state(f) == "asked")
    check("the line behind an insight that's still there stays", state(g) == "kept")
    n = len(b.all("SELECT 1 FROM lines"))
    check("nothing is deleted, and it's done only once", n == 5 and L0_read.stricter(b, mind) == 0)
    b.do("UPDATE lines SET pass=0")
    far.why = "too busy"
    far.json = lambda *a, **k: None
    check("MiniMax can't now: everything stays, and it's done the next time", L0_read.stricter(b, mind) == 0 and state(a) == "kept" and b.one("SELECT pass FROM lines WHERE id=?", a)["pass"] == 0)


def deeper(tmp):
    print("\nDeeper insights")
    p = W10_safety.Place(tmp / "deep").make()
    b, heard = L4_bank.Bank(p.db), []
    far = type("F", (), {"why": "", "json": lambda s, m, schema, most=80, purpose="": (heard.append((m[0]["content"], m[-1]["content"])), think(m[0]["content"], m[-1]["content"]))[1]})()
    mind, you = Mind(Fake(), far), H1_you.You("alone", None, b)
    old, old2, oldv, W1_files.CHATS[0], chat = DEEP[0], INSIGHTS[0], VERSIONS[0], None, W1_files.CHATS[0]
    says = ["i want to build a map with paid spots", "the map needs a price for every spot", "i will ask a shop about the map this week", "changed the map colors again", "the map looks better with small spots", "i decided the map should be free for shops"]
    t1 = b.do("INSERT INTO topics(slug, title, words) VALUES('map', 'The paid map', '[]')")
    t2 = b.do("INSERT INTO topics(slug, title, words) VALUES('soup', 'Selling soup', '[]')")
    for n, t in enumerate(says, 1):
        b.do("UPDATE lines SET topic=? WHERE id=?", t1, b.keep(W1_files.Line(f"chat:2025-0{n}-05", n, t, "", f"2025-0{n}-05", n, f"0x01@{n}"), "kept", "MiniMax"))
    for n, t in enumerate(("i want more people at the soup stand", "nobody finds the soup stand", "the soup stand is behind the shops"), 1):
        b.do("UPDATE lines SET topic=? WHERE id=?", t2, b.keep(W1_files.Line(f"chat:2025-0{n}-09", n, t, "", f"2025-0{n}-09", n, f"0x01@{n + 50}"), "kept", "MiniMax"))
    f = L10_deep.facts(b.lines_of(t1))
    check("code counts the lines and the days", f.startswith("6 lines on 6 days, from Jan 5 2025 to Jun 5 2025.") and "map in 6 lines" in f, f)
    at = lambda lines, t: next(n for n, x in lines.items() if t in x)
    good = lambda lines: {"title": "You change the map, not the deal", "text": "You keep fixing the map and leave the shop out of it. The map came up on 6 days from January to June, and the shop you'd ask never came back. The next version of the map is a talk with one shop.",
                          "main": at(lines, "ask a shop"), "from": [at(lines, "ask a shop"), at(lines, "colors again"), at(lines, "small spots"), at(lines, "a price for")]}

    def finds(lines, two, said):
        if two:
            return [{"title": "The map finds the soup", "text": "Your map has empty spots and your soup stand can't be found. Put the soup stand on the map first, then you have a spot that shows how it works.", "main": at(lines, "nobody finds"), "from": [at(lines, "nobody finds"), at(lines, "a price for"), at(lines, "behind the shops")]}]
        if "paid map" not in said:
            return []
        g = good(lines)
        return [g, g | {"title": "One day map", "text": "The map is a shop window. One look at the map colors and shops know what a spot is worth to them.", "from": [g["main"]]},
                g | {"title": "Made up count", "text": "You keep fixing the map and leave the shop out. The map came up 41 times. The next version is a talk with one shop."}]
    DEEP[0], INSIGHTS[0], VERSIONS[0] = finds, lambda lines: [], lambda said: []
    try:
        fine, out = L8_insights.find(b, mind, {}, you)
        texts = [i["text"] for i in b.ideas("new")]
        whys = {i["title"]: i["why"] for i in b.ideas("out")}
        check("she reads one subject from old to new, and finds what's behind it", any("a talk with one shop" in t and "6 days" in t for t in texts), (texts, whys))
        check("...and two subjects that solve each other's problem", any("Put the soup stand on the map" in t for t in texts), (texts, whys))
        check("one day isn't a pattern, and a count that isn't from code is made up", whys.get("One day map") == "one or two days isn't a pattern" and "made up a number: 41" in whys.get("Made up count", ""), whys)
        head = next(i["head"] for i in b.ideas("new") if "6 days" in i["text"])
        check("the address says over how many days it goes", head == "[0x01@3 · your chat, 4 days, Feb to May]", head)
        order = next(said for ask, said in heard if ask == L10_deep.FIND and "paid map" in said)
        check("the lines go from old to new, with what code counted", order.index("paid spots") < order.index("colors again") < order.index("free for shops") and "Counted by code: 6 lines on 6 days" in order)
        n = len([1 for ask, _ in heard if ask == L10_deep.FIND])
        L8_insights.find(b, mind, {}, you)
        check("a subject with nothing new isn't read or paid for again", len([1 for ask, _ in heard if ask == L10_deep.FIND]) == n)
    finally:
        DEEP[0], INSIGHTS[0], VERSIONS[0], W1_files.CHATS[0] = old, old2, oldv, chat
    rows = b.lines_of(t1)
    check("'never' is only allowed when she saw all of it", L10_deep.why_shallow("You never came back to it.", rows, False) and not L10_deep.why_shallow("You never came back to it.", rows, True))
    marks = lambda so: L8_insights.score(Fake(), {"text": "x", "deep": True}, rows, (9, 9, 1, so))[1] if False else L8_insights.score(type("M", (), {"near": Fake()})(), {"text": "x", "deep": True}, rows, (9, 9, 1, so))[1]
    check("it has to say what that means for you", "what that means for you" in marks(2) and marks(7) == "")
    why = lambda t: L8_insights.why_weak({"title": "The map", "text": t}, rows, [])
    check("nothing about faith, family or feelings", "private" in why("You pray before you change the map again. The map gets better after it every time.") and "feelings" in why("Changing the map is what you do when things feel hard. The map price can wait."))
    check("no business talk, unless it's your own word", "business talk" in why("The map is context-aware retail media with a price for every spot. Shops get a spot.") and why("The map with small spots wins. A price for every spot makes it a shop.") == "", why("The map with small spots wins. A price for every spot makes it a shop."))
    check("short ones like the one you liked still get through", why("A paid spot changes what a map is. Free was a drawing, and a price for every spot makes it a shop.") == "", why("A paid spot changes what a map is. Free was a drawing, and a price for every spot makes it a shop."))


def storm_rules(tmp):
    print("\nStricter storm")
    b, p, _ = stormy(tmp, "rules")
    mind = Mind(Fake())
    rows = b.all("SELECT * FROM lines ORDER BY id")
    ai = b.keep(W1_files.Line("/n/ai.md", 1, "maps beat lists when people walk around", "", "2026-01-01", 1), "saved", "MiniMax", "ai")
    ai2 = b.keep(W1_files.Line("/n/ai2.md", 1, "ads near the shop work best at noon", "", "2026-01-02", 1), "saved", "MiniMax", "ai")
    line = lambda i: b.one("SELECT * FROM lines WHERE id=?", i)
    x = {"title": "Soup and umbrellas", "idea": "Sell umbrellas at the soup stand on rainy days. The soup stand sells out when it rains.", "first": "Ask the owner for one Saturday", "lines": [rows[0], rows[1]]}
    check("only lines of an AI: out", W6_judge.why_not(b, x | {"lines": [line(ai), line(ai2)]}) == "there's no line of yours in it")
    check("list and sketch are homework", all("homework" in W6_judge.why_not(b, x | {"first": t}) for t in ("List one campaign at the stadium", "Sketch one street block with slots", "Make a small list of stands", "Write down three stands")) and W6_judge.why_not(b, x) == "", W6_judge.why_not(b, x))
    check("the same for advice", "homework" in L6_actions.gate(Fake(), {"act": "Sketch the photo table for the market", "uses": [1, 2], "done_when": "it's done"}, {1: "photo table", 2: "market"}, "photo", ["photo"], ()))
    check("a sentence that your lines don't say: out, with the sentence", "your lines don't say this" in W6_judge.why_untrue(b, mind, x | {"idea": "Half of the invented people at the soup stand want an umbrella. " + x["idea"]}))
    b.keep(W1_files.Line("/n/have.md", 1, "already mine: sell umbrellas at the soup stand", "", "2026-02-02", 1), "kept", "MiniMax")
    check("you already had it, in your own words: out", W6_judge.why_untrue(b, mind, x) == "you already have this one", W6_judge.already(b, x))
    b.do("DELETE FROM lines WHERE file='/n/have.md'")
    check("a good one gets through", W6_judge.why_untrue(b, mind, x) == "")
    blind = Mind(type("N", (Fake,), {"json": lambda s, *a, **k: {}})())
    check("no answer isn't a yes", W6_judge.why_untrue(b, blind, x) == "she couldn't check it")
    i = b.do("INSERT INTO ideas(time, kind, title, text, lines, state, trail) VALUES('2026-01-01 10:00', 'storm', 't', 'an old one', ?, 'new', '{\"steps\": [], \"edges\": []}')", json.dumps([ai, ai2]))
    W7_pick.look_back(b)
    check("ideas from before v17 follow the new rule too", b.one("SELECT state FROM ideas WHERE id=?", i)["state"] == "out")
    got = W4_tentacles.starts("lost", [ai, ai2, rows[0]["id"], rows[1]["id"]], {r_["id"]: r_ for r_ in b.all("SELECT * FROM lines")}, b, 4, 3)
    check("she always starts at a line of yours", set(got) == {rows[0]["id"], rows[1]["id"]}, got)


def chats(tmp):
    print("\nYour chat messages")
    folder = tmp / "chats"
    folder.mkdir()
    note = folder / "2025-09-01 soup.md"
    note.write_text("# Soup\nI want to put the soup stand next to the soccer field\nthe soup needs a lid because kids run into it\n")
    book, csv_ = chat_book(folder, note)
    before, place = (photo_of(folder)), W10_safety.Place(tmp / "chatstorm")
    boss = boss_for(place, book=book)
    boss.config = type("C", (Config,), {"owner_handles": ["Viewer1"]})()
    d = boss.run("look", paths=[], chats=True)
    check("only your own messages are counted, one day is one note", d["days"] == 3 and d["messages"] == 246 and d["files"] == 0 and d["price"] > 0, d)
    n, m = len(SENT), len(SEEN)
    d = boss.run("learn", online=True, paths=[], chats=True)
    sent = "\n".join(x for _, x in SENT[n:]) + "\n".join(SEEN[m:])
    check("she learns from chats alone", not d.get("trouble") and d["kept"] >= 3 and not d["slips"] and d["voice"], d)
    check("private topics, passwords and other people's messages stay out", "sell hot soup" in sent and not any(x in sent for x in ("pills", "zebra-soup", "umbrellas", "kazoo")))
    check("the name of who you talked to doesn't go online", "viewer77" not in "\n".join(x for _, x in SENT) and "@someone i sold 12 cups" in sent)
    b = L4_bank.Bank(place.db)
    r = b.one("SELECT * FROM lines WHERE text LIKE 'i want to sell hot soup%'")
    check("every message keeps its address and its day", re.fullmatch(r"0x01@\d+", r["addr"]) and r["day"] == "2025-07-11" and L5_learned.where(r) == f"your chat, 2025-07-11, {r['addr']}", dict(r))
    from sources import Sources
    from test_stack.brain.callosum import AddressBook
    real = AddressBook(book)
    check("...and typing that address opens the real line", Sources(real).line(r["addr"]).words == r["text"])
    n = len(SENT)
    d = boss.run("look", paths=[str(folder / note.name)], chats=True)
    check("files and chats together, and only what's new costs money", d["files"] == 1 and d["days"] == 3 and d["new"] == 1, d)
    d = boss.run("learn", online=True, paths=[str(note)], chats=True)
    check("days that he read aren't sent again", d["new"] == 1 and not any(x.startswith("=== 2025") for _, x in SENT[n:]), d)
    c = W3_chats.Chats(book, ["viewer1"])
    check("a note gets Winter's address too", c.address(str(note), 3) == "0x02:003C" and c.address(str(note), 9) == "" and c.address("/x.md", 1) == "")
    check("the chat file, the note and the address book are exactly the same", {k: v for k, v in photo_of(folder).items()} == before)
    try:
        c.book.db.execute("DELETE FROM files")
        check("the address book can't be changed from here", False)
    except sqlite3.OperationalError:
        check("the address book can't be changed from here", True)
    open_ = W10_safety.Place(tmp / "openchat")
    storm.change(open_, private=False)
    n, boss2 = len(SENT), boss_for(open_, book=book)
    boss2.config = boss.config
    boss2.run("learn", online=True, paths=[], chats=True)
    check("private topics never leave your chats, also when you let them in for your notes", len(SENT) > n and not any("pills" in x or "kazoo" in x for _, x in SENT[n:]))
    d = boss_for(W10_safety.Place(tmp / "nochat"), book=tmp / "nothing.db").run("look", paths=[], chats=True)
    check("no chats yet: it says so, and nothing is made there", "can't find your chat" in d["trouble"] and not (tmp / "nothing.db").exists(), d)


def insights(tmp):
    print("\nInsights")
    p = W10_safety.Place(tmp / "ins").make()
    b, mind, you = L4_bank.Bank(p.db), Mind(Fake(), type("F", (), {"why": "", "json": lambda s, m, schema, most=80, purpose="": think(m[0]["content"], m[-1]["content"])})()), H1_you.You("alone", None, L4_bank.Bank(p.db))
    old, W1_files.CHATS[0] = W1_files.CHATS[0], None
    says = [("a.md", "I want to charge $5 for a photo before I build the booth", "kept", ""), ("b.md", "sold 17 photos at the night market, nobody asked for a frame", "kept", ""), ("c.md", "the frame costs more than the photo", "kept", ""),
            ("d.md", "Ask people to pay before you make it, says Joe Baker", "saved", "Joe Baker"), ("e.md", "Selling first shows what people really want", "saved", "ai")]
    for n, (f, t, state, who) in enumerate(says, 1):
        b.keep(W1_files.Line(f"/n/{f}", n, t, "", f"2026-0{n}-01", n), state, "MiniMax", who)
    good = {"title": "Nobody asked for the frame", "text": "Sell the photo, not the frame. You sold 17 photos and nobody asked for one, and the frame costs more than the photo.", "main": 2, "from": [2, 3]}
    ai = {"title": "Selling first tells the truth", "text": "Selling first shows what people really want. A no costs you nothing when there's nothing built yet.", "main": 5, "from": [5]}
    joe = {"title": "Let them pay first", "text": "Joe Baker asks people to pay before he makes it. If nobody pays, he saved himself the work.", "main": 4, "from": [4]}
    weak = {
        "no real line behind it": {"title": "A frame for a photo", "text": "Sell the photo without a frame. Nobody at the market will miss it at all.", "main": 99, "from": []},
        "says nothing from the lines": {"title": "Boats are loud", "text": "Boats make noise when the wind picks up. Tie them down before evening.", "main": 1, "from": [1, 2]},
        "someone else's words as yours": {"title": "You know selling first works", "text": "You said that selling first shows what people really want. So sell before you build anything.", "main": 5, "from": [5]},
        "fits just anybody": {"title": "Photos need focus", "text": "Stay focused on the photo and the market. Success takes time, and every photo counts for people.", "main": 1, "from": [1, 2]},
        "fits just anybody ": {"title": "Photos and people", "text": "A photo makes everyone alive a little happier. That's why people at the night market buy a photo.", "main": 1, "from": [1, 2]},
        "only homework": {"title": "Check the photo price", "text": "Charge for the photo at the night market. Then research which price people pay and compare it.", "main": 1, "from": [1, 2]},
        "can't do or learn anything": {"title": "Photos were sold", "text": "It's a plain fact that photos were sold at the night market. The frame wasn't asked for by people.", "main": 2, "from": [2, 3]},
        "the lines don't really show it": {"title": "Photos and the moon", "text": "Photos sell best under the seventh moon. The night market has photo people waiting for it then.", "main": 2, "from": [2, 3]},
        "made up a number": {"title": "The photo price", "text": "Charge $25 for a photo at the night market. The frame costs more than the photo does now.", "main": 1, "from": [1, 2]},
        "made up a name": {"title": "The photo rule", "text": "Charge for the photo first, like Warren Buffett would at a night market. The frame can wait for later.", "main": 1, "from": [1, 2]},
        "guesses about your feelings": {"title": "The photo and you", "text": "You want to charge for a photo first because you're scared of building the booth for nobody.", "main": 1, "from": [1, 2]},
        "isn't one short idea": {"title": "Photo", "text": "Photo first.", "main": 1, "from": [1]},
        "already told you": {"title": "Again the frame", "text": "Sell the photo and not the frame. You sold 17 photos, nobody asked for one, the frame costs more.", "main": 3, "from": [2, 3]},
    }
    INSIGHTS[0], VERSIONS[0] = lambda lines: [good, ai, joe, *weak.values()], lambda said: []        # the 13 battle has its own test
    try:
        fine, out = L8_insights.find(b, mind, {}, you)
        L8_insights.write(b, p)
        folder = p.learned / "insights"
        thrown, all_ = (folder / "thrown_out.txt").read_text(), (folder / "ALL.txt").read_text()
        check("3 good ones are shown, and every weak one is thrown out", (fine, out) == (3, len(weak)), (fine, out, [(i["state"], i["why"], i["text"][:40]) for i in b.all("SELECT * FROM ideas")]))
        for why, x in weak.items():
            i = b.one("SELECT * FROM ideas WHERE text=?", x["text"])
            check(f"thrown out: {why.strip()}", i and i["state"] == "out" and why.strip() in i["why"] and x["text"] in thrown and i["why"] in thrown and x["text"].split()[0:6] != all_.split()[0:6], i and i["why"])
        one = (folder / "nobody-asked-for-the-frame.txt").read_text()
        check("the file looks like you asked: @winterInsights, the address, 2 or 3 sentences", re.match(r"@winterInsights \[b\.md, line 2 · \+1 more\]\n\[from \w+ 2026, may not be true anymore\]\nmade \w{3} \w{3} \d+ \d{4}, \d+:\d\d [AP]M\nSell the photo, not the frame\.", one) and len(one.split("\n")) <= 8, one)
        check("from an AI? Then it says so. From a person? Then his name is in it", L8_insights.FROM_AI in (folder / "selling-first-tells-the-truth.txt").read_text() and L8_insights.FROM_AI not in (folder / "let-them-pay-first.txt").read_text() + one)
        check("ALL.txt has all of them", all(" ".join(x["text"].split()) in " ".join(all_.split()) for x in (good, ai, joe)))
        L8_insights.find(b, mind, {}, you)
        check("the same ones again: nothing double, in both lists", len(b.ideas("new", "right")) == 3 and len(b.ideas("out")) >= len(weak) and len({i["text"] for i in b.ideas("out")}) == len(b.ideas("out")))
        g = b.one("SELECT * FROM ideas WHERE text=?", good["text"])
        L8_insights.rate(b, g["id"], "wrong")
        L8_insights.write(b, p)
        L8_insights.find(b, mind, {}, you)
        check("you said wrong: it's gone from the list, it says why, and never comes back", good["text"] not in [i["text"] for i in b.ideas("new", "right")] and "you said it's wrong" in (folder / "thrown_out.txt").read_text() and not (folder / "nobody-asked-for-the-frame.txt").exists())
        w = b.one("SELECT * FROM ideas WHERE text=?", weak["only homework"]["text"])
        L8_insights.rate(b, w["id"], "back")
        L8_insights.write(b, p)
        check("you can bring one back", (folder / "check-the-photo-price.txt").exists() and w["text"] not in (folder / "thrown_out.txt").read_text())
        heard = []
        mind.far.json = lambda m, schema, most=80, purpose="": (heard.append(m[-1]["content"]), {"insights": []})[1]
        check("nothing good: she says so, and makes nothing up", L8_insights.find(b, mind, {}, you) == (0, 0))
        check("she learns from what you said", any("He liked these" in x and "never again" in x and good["text"] in x for x in heard))
        empty = W10_safety.Place(tmp / "ins2").make()
        L8_insights.write(L4_bank.Bank(empty.db), empty)
        check("an empty list says 'Nothing good yet'", (empty.learned / "insights" / "ALL.txt").read_text() == "Nothing good yet.\n")
        things = ["lemon", "kite", "piano", "tractor", "candle", "rocket", "violin", "window"]
        for n, t in enumerate(things):
            b.keep(W1_files.Line(f"/n/x{n}.md", 1, f"I sold {n + 3} {t} prints near the {t} shop on Sunday", "", f"2026-03-{n + 1:02d}", 1), "kept", "MiniMax")
            b.keep(W1_files.Line(f"/n/y{n}.md", 1, f"the {t} shop wants more {t} prints next week", "", f"2026-04-{n + 1:02d}", 1), "kept", "MiniMax")

        def seven(lines):
            at = lambda t: [n for n, x in lines.items() if t in x]
            return [{"title": f"The {t} shop buys", "text": f"{extra} The {t} shop said yes already, grade {chr(107 + things.index(t))}.", "main": at(t)[0], "from": at(t)} for t, extra in zip(things, ("Sour people buy sweet prints.", "Wind sells what hands can't.", "Lessons end, and then walls need filling.", "Farmers hang things in barns too.", "Dark rooms want bright paper.", "Children point, parents pay.", "Strings break, posters stay.", "Glass looks empty without paper.")) if at(t)] + [{"title": "The lemon again", "text": "Lemon prints go to whoever stands closest. The lemon shop wants more of them.", "main": at("lemon")[0], "from": at("lemon")}]
        INSIGHTS[0] = seven
        mind.far.json = lambda m, schema, most=80, purpose="": think(m[0]["content"], m[-1]["content"])
        b.do("DELETE FROM ideas")
        real_fight, crash, slips = L9_battle.fight, [1], []

        def odd(*a, **k):
            if crash:
                crash.pop()
                raise KeyError("strange")
            return real_fight(*a, **k)
        L9_battle.fight = odd
        L8_insights.find(b, mind, {}, you, slip=slips.append)
        L9_battle.fight = real_fight
        check("one strange battle never stops the rest", len(slips) == 1 and b.ideas("new") and any("went wrong" in i["why"] for i in b.ideas("out")), slips)
        b.do("DELETE FROM ideas")
        fine, out = L8_insights.find(b, mind, {}, you)
        check("5 new ones at most", fine == 5 and sum("5 better ones" in i["why"] for i in b.ideas("out")) == 3, (fine, [(i["text"], i["why"]) for i in b.ideas("out")]))
    finally:
        INSIGHTS[0], VERSIONS[0], W1_files.CHATS[0] = one_insight, thirteen, old
    check("'less than 5 of 10 sure' is really counted", L8_insights.sure([{"file": "a", "state": "kept"}], 5, 4, 2) < 5 <= L8_insights.sure([{"file": "a", "state": "kept"}, {"file": "b", "state": "kept"}], 8, 7, 2))


def better_advice(tmp):
    print("\nBetter advice")
    lines = {1: "looking for a computer job in the newest posts", 2: "I want something that pays this week"}
    say = lambda act, judge=None: L6_actions.gate(Fake(), {"act": act, "uses": [1, 2], "done_when": "you have 2 answers"}, lines, "the job", ["job", "computer"], (), "around [1]: titles only, newest first", judge)
    check("one that fits gets through", say("Send 3 messages today to people with a computer job in the newest posts") == "", say("Send 3 messages today to people with a computer job in the newest posts"))
    check("homework is stopped", all("homework" in say(x) for x in ("Compare 3 tools for a computer job against your list", "Research a computer job in the newest posts", "Define your criteria for a computer job, then score 3 of them")))
    check("turned around, like posting when you were searching, is stopped", "doesn't fit what you were doing" in say("Post a computer job upside down in the newest posts"))
    check("he instead of you is stopped", "about you instead of to you" in say("Message 3 people about the computer job he wants"))
    note = tmp / "around.txt"
    note.write_text("newest first\ntitles only\nlooking for a computer job in the newest posts\nsorted by day\n")
    check("she sees what stood around a line", L0_read.around(str(note), 3) == ["newest first", "titles only", "sorted by day"])
    b, p = L4_bank.Bank(tmp / "adv.db"), W10_safety.Place(tmp / "adv").make()
    note2 = tmp / "around2.txt"
    note2.write_text("I want a computer job that pays this week\n")
    for f, n, t in ((note, 3, "looking for a computer job in the newest posts"), (note2, 1, "I want a computer job that pays this week")):
        b.keep(W1_files.Line(str(f), n, t, "", "2026-01-01", n), "kept", "MiniMax")
    t = b.do("INSERT INTO topics(slug, title, words, learned, unknown) VALUES('job', 'A computer job', '[\"job\", \"computer\"]', '[]', '[]')")
    b.do("UPDATE lines SET topic=?", t)
    heard = []

    class Bad(Fake):
        def write(self, purpose, system, lines_, schema, head="", most=0):
            heard.append(head)
            return {"act": "Compare 3 sites for a computer job", "uses": [1, 2], "done_when": "you have 3", "dont_know": ""}, "MiniMax"
    bad = Bad()
    bad.near = bad
    a, why = L6_actions.make(b, bad, H1_you.You("alone", None, b), t, "what now?", b.lines_of(t), [], [], False)
    check("she reads around your lines, gets one more try, and hears what was wrong", a is None and len(heard) == 2 and "titles only" in heard[0] and "homework" in heard[1], (why, heard))
    L8_insights.write(b, p)
    check("thrown-out advice is in thrown_out.txt with its reason", "advice, why: it's only homework" in (p.learned / "insights" / "thrown_out.txt").read_text())

    class Fine(Bad):
        def write(self, *a, **k):
            return {"act": "Send 3 messages today to people with a computer job", "uses": [1, 2], "done_when": "you have 2 answers", "dont_know": ""}, "MiniMax"
    fine = Fine()
    fine.near = fine
    a, why = L6_actions.make(b, fine, H1_you.You("alone", None, b), t, "what now?", b.lines_of(t), [], [], False)
    check("advice never stands on old lines only", a is None and "old lines" in why, why)
    b.do("UPDATE lines SET fresh='2026-07-01'")
    a, why = L6_actions.make(b, fine, H1_you.You("alone", None, b), t, "what now?", b.lines_of(t), [], [], False)
    check("less than 5 of 10 sure is thrown out", a is None and "4 of 10 sure" in why, why)
    check("why a topic isn't a tool yet", "3 more good checks" in L5_learned.needs(b, t), L5_learned.needs(b, t))


def filters(tmp):
    print("\nFilter 3: is it worth an idea?")
    b, near = L4_bank.Bank(tmp / "worth.db"), Fake()
    keep = lambda f, n, t, state="kept", by="MiniMax", day="2026-07-01": b.keep(W1_files.Line(f, n, t, "", day, n), state, by)
    asked, old = [], (WORTH[0], L4_bank.START[0])
    L4_bank.START[0] = 0
    try:
        WORTH[0] = lambda lines: (asked.append(list(lines.values())), worth_it(lines))[1]
        says = ["i want to do a map for parking spots", "this snack is the best thing ever", "people bought the map with my dog on it", "it was raining the whole day", "small shops can't find the parking map", "ok cool"]
        ids = [keep(f"/n/{n}.md", n, t) for n, t in enumerate(says, 1)]
        mine = keep("/n/9.md", 9, "chips on a stick are my thing", by="you")
        told = []
        got = F3_worth_it.look(b, near, told.append)
        worth = lambda i: b.one("SELECT worth FROM lines WHERE id=?", i)["worth"]
        check("projects and what people did are in, snacks and small talk are out", [worth(i) for i in ids] == [1, 2, 1, 2, 1, 2] and got == (4, 3), (got, [worth(i) for i in ids]))
        check("what you kept yourself is always in", worth(mine) == 1)
        check("in every pile are two made-up lines, one clearly in and one clearly out", len(asked) == 1 and len(set(asked[0]) & set(F3_worth_it.CLEAR_IN)) == 1 and len(set(asked[0]) & set(F3_worth_it.CLEAR_OUT)) == 1, asked)
        check("he's asked only once for every line", F3_worth_it.look(b, near) == (0, 0) and len(asked) == 1)
        many = [keep(f"/m/{n}.md", n, f"i want to sell the map number {n} to a shop") for n in range(1, 41)]
        for bad, name in ((lambda lines: {"in": []}, "he misses the one that's clearly in"), (lambda lines: {"in": list(lines)}, "he lets everything in, also the one that's clearly out"), (lambda lines: {"what": 1}, "nonsense")):
            WORTH[0] = bad
            F3_worth_it.look(b, near)
            check(f"{name}: his answer doesn't count, and nothing is made from those lines", all(worth(i) == 0 for i in many) and not any(r["id"] in many for r in W12_tunnels.material(b)))
        WORTH[0] = worth_it
        F3_worth_it.look(b, near)
        check("...and the next time he does them again", all(worth(i) == 1 for i in many))
        F3_worth_it.put(b, ids[1], F3_worth_it.IN)
        check("you put one back: your pick wins", worth(ids[1]) == 1 and F3_worth_it.look(b, near) == (0, 0) and ids[1] in {r["id"] for r in W12_tunnels.material(b)})
        F3_worth_it.put(b, ids[1], F3_worth_it.OUT)
        t = b.do("INSERT INTO topics(slug, title, words) VALUES('t', 'Maps', '[]')")
        b.do("UPDATE lines SET topic=? WHERE id IN (?,?)", t, ids[0], ids[1])
        check("nothing is made from a line that's out: no storm, no insight, no advice, no topic, no morning page", not {ids[1], ids[3]} & {r["id"] for rows in (W12_tunnels.material(b), L8_insights.material(b, {}), b.good_of(t), b.lines_of(t), b.loose()) for r in rows}
              and not any("snack" in x for x in W9_morning.page(b)))
        nobody = [keep(f"/k/{n}.md", n, "the kettle is on again and it whistles") for n in range(1, 5)]
        b.do("UPDATE lines SET topic=? WHERE id=?", t, nobody[0])
        check("a line nobody looked at yet isn't used either, only shown", nobody[0] not in {r["id"] for r in b.good_of(t)} and nobody[0] in {r["id"] for r in b.lines_of(t)} and not any("kettle" in x for x in W9_morning.page(b)))
        b.do("DELETE FROM lines WHERE text LIKE 'the kettle%'")
        only = L4_bank.Bank(tmp / "kettle.db")
        for n in range(1, 5):
            only.keep(W1_files.Line(f"/k/{n}.md", n, "the kettle is on again and it whistles", "", "2026-07-01", n), "kept", "MiniMax")
        check("the morning page is empty when there are only weak lines", not any("kettle" in x for x in W9_morning.page(only)), W9_morning.page(only))
        check("...but it's still saved", len(b.all("SELECT 1 FROM lines")) == 47 and b.one("SELECT state FROM lines WHERE id=?", ids[1])["state"] == "kept")
        row = lambda i: b.one("SELECT * FROM lines WHERE id=?", i)
        strong = lambda *i: F3_worth_it.strong(b, near, [row(x) for x in i])
        check("2 strong lines that belong together", [r["id"] for r in strong(ids[0], ids[2])[0]] == [ids[0], ids[2]])
        check("one strong line isn't enough", strong(ids[0], ids[1]) == ([], "there aren't 2 strong lines"))
        off = keep("/n/20.md", 1, "i want to sell a lamp that's a stranger to it")
        F3_worth_it.look(b, near)
        check("lines that don't belong together: nothing", strong(ids[0], off) == ([], "the lines don't belong together"))
        hist = keep("/n/21.md", 1, "i want to sell the old parking map")
        F3_worth_it.look(b, near)
        b.do("UPDATE lines SET newer=-1 WHERE id=?", hist)
        check("something you're done with is only history, also for the storm", F3_worth_it.door(b, near, [row(hist), row(ids[0])]) == ([], "you said something newer about it") and len(F3_worth_it.door(b, near, [row(ids[0]), row(ids[2])])[0]) == 2)
        same = keep("/n/1.md", 2, "the parking map needs a price")
        F3_worth_it.look(b, near)
        check("two lines from one note: nothing", strong(ids[0], same)[1] == "it's all from one note or day")

        print("\nNothing strong: nothing is made")
        L4_bank.START[0] = 1
        b, p, _ = stormy(tmp, "nothing")
        heard = []
        far = type("F", (), {"why": "", "json": lambda s, m, schema, most=80, purpose="": (heard.append(purpose), think(m[0]["content"], m[-1]["content"]))[1]})()
        real, F3_worth_it.strong = F3_worth_it.strong, lambda *a: ([], "the lines don't belong together")
        d = W7_pick.out(b, Mind(near, far), p)
        F3_worth_it.strong = real
        check("nothing strong tonight: MiniMax isn't asked for anything", d["made"] == 0 and d["stopped"] > 0 and heard == [] and "nothing strong" in d["why"], (d, heard))
        d = W7_pick.out(b, Mind(near, far), p)
        check("with strong lines she goes out again", d["made"] > 0 and any(x.startswith("storm") for x in heard), d)
        d = W14_compare.run(b, Mind(near, far))
        n = len(b.ideas("branch", "new", "right", "out", kind="storm"))
        b.do("UPDATE lines SET worth=2 WHERE id%2=0")
        d2 = W14_compare.run(b, Mind(near, far))
        check("test 6: the same places, once with the rules of v17 and once with these", d["places"] == W14_compare.PLACES and d["old"]["made"] >= d2["new"]["made"] and d2["new"]["stopped"] > 0, (d, d2))
        check("...and nothing of it is saved as an idea", len(b.ideas("branch", "new", "right", "out", kind="storm")) == n and "Ideas kept" in "\n".join(M0_menu.rules(d2)))
        d = F0_try.run(near)
        check("test 5: made-up lines for the filters, and what he got wrong is shown", d["in"][1] == 10 and d["out"][0] == 10 - len(d["wrong"]["out"]) and d["wrong"]["out"] and "wrong" in "\n".join(M0_menu.tried(d)), d)
        check("the made-up lines of the test aren't the hidden ones", not set(F0_try.PRIVATE + F0_try.NORMAL + F0_try.IN + F0_try.OUT) & set(F1_private.HIDDEN + F1_private.HIDDEN_BODY + F3_worth_it.CLEAR_IN + F3_worth_it.CLEAR_OUT))
    finally:
        WORTH[0], L4_bank.START[0] = old

    print("\nFilter 1, stricter")
    body = ["my sugar spiked again", "a sugar crash after the soda", "they said no to my plasma", "sleep apnea is no joke", "i have a headache", "im so sick today", "my back hurts", "i got diagnosed last year"]
    fine = ["im sick of this app", "that trick was sick", "the map needs a sugar daddy joke", "sell the soup with less sugar", "the app has a back button", "eyes on the price"]
    check("words about food and the body stay here", all(F1_private.words(t) for t in body), [t for t in body if not F1_private.words(t)])
    check("...and normal lines still go", not any(F1_private.words(t) for t in fine), [t for t in fine if F1_private.words(t)])
    b = L4_bank.Bank(tmp / "round.db")
    b.do("INSERT INTO private VALUES(?, 0, 'Qwen')", F1_private.key("i threw up after the ramen"))
    b.do("INSERT INTO private VALUES(?, 1, 'Qwen')", F1_private.key("the soup is orange"))
    g = F1_private.Guard(b, near)
    g.check(["i threw up after the ramen", "the soup is orange"])
    check("what he let through with the older rules is looked at again, and what stayed home stays home", g.stays("i threw up after the ramen") and g.stays("the soup is orange"))
    old = PRIVATE[0]
    try:
        PRIVATE[0] = lambda lines: {"stay": [n for n, t in lines.items() if t in F1_private.HIDDEN], "unsure": []}
        g = F1_private.Guard(L4_bank.Bank(tmp / "round2.db"), near)
        g.check(["sell the soup", "the map is blue"])
        check("he finds the first hidden line but misses the one about the body: it doesn't count", g.stays("sell the soup") and g.stays("the map is blue"))
    finally:
        PRIVATE[0] = old
    b, p = L4_bank.Bank(tmp / "hide.db"), W10_safety.Place(tmp / "hide").make()
    b.throw_out("insight", "Your sugar spike means soup is out.", "weak")
    b.throw_out("insight", "Sell the soup at noon.", "weak")
    line = b.keep(W1_files.Line("/n/1.md", 1, "x y z", "", "2026-01-01", 1), "private", "Qwen")
    b.throw_out("storm", "Something about that line.", "weak", [line])
    L8_insights.write(b, p)
    said = (p.learned / "insights" / "thrown_out.txt").read_text()
    check("private ones aren't in the thrown-out list or its file anymore", [i["text"] for i in L8_insights.thrown(b)[0]] == ["Sell the soup at noon."] and "sugar" not in said and "Something about" not in said and "2 more are about something private" in said, said)

    print("\nOne bad sentence isn't the whole idea")
    b, p, _ = stormy(tmp, "mend")
    rows = b.all("SELECT * FROM lines ORDER BY id")
    x = lambda idea: {"title": "Soup and umbrellas", "idea": idea, "first": "Ask the owner for one Saturday", "lines": [rows[0], rows[1]]}
    base = "Sell umbrellas at the soup stand on rainy days. The soup stand sells out when it rains."
    y = x(base + " Half of the invented people buy two.")
    check("a sentence the lines don't say goes out, and the idea stays", W6_judge.why_untrue(b, Mind(near), y) == "" and y["idea"] == base and y["cut"] == ["Half of the invented people buy two."], y)
    y = x(base + " It gives context-aware guidance.")
    check("the same for a sentence with business talk or a made-up name", W6_judge.without_one(b, y) == "" and y["idea"] == base and W6_judge.without_one(b, (z := x(base + " Then Rodriguez comes too."))) == "" and z["idea"] == base, y)
    y = x("Sell context-aware umbrellas at the soup stand on rainy days. The soup stand sells out when it rains.")
    check("is the first sentence wrong, then it's out as a whole", "business talk" in W6_judge.without_one(b, y))
    check("nothing about feelings is fixed: that's out", W6_judge.without_one(b, x(base + " You are afraid of rain.")) != "")
    lines = [{"text": "little ceasers pizza on stream", "day": "2026-07-01", "who": "", "fresh": ""}]
    check("a name you typed a bit differently isn't made up", L8_insights.made_up("Eat Little Caesars pizza on stream.", lines) == "" and "Domino" in L8_insights.made_up("Eat it with Domino pizza.", lines), L8_insights.made_up("Eat Little Caesars pizza on stream.", lines))
    check("...but another name is, also when it looks a bit like a word", "Boston" in L8_insights.made_up("Sell it in Boston today.", [{"text": "the bottom button is broken", "day": "", "who": ""}]) and "Pizzo" in L8_insights.made_up("Eat with Pizzo today and Marcus.", [{"text": "the market is big", "day": "", "who": ""}]))
    mind = Mind(near)
    b.do("DELETE FROM ideas")
    keepit = b.do("INSERT INTO ideas(time, kind, title, text, first, lines, state, night, branch, trail) VALUES('2026-07-01 10:00', 'storm', 'Soup and umbrellas', ?, 'Ask the owner for one Saturday', ?, 'branch', 1, 'night-1/x', '{\"steps\": [], \"edges\": []}')", base + " Half of the invented people buy two.", json.dumps([rows[0]["id"], rows[1]["id"]]))
    W7_pick.pick(b, mind, 1)
    check("the shorter one is what you get to see", (i := b.one("SELECT * FROM ideas WHERE id=?", keepit))["state"] == "new" and i["text"] == base, dict(i))

    print("\nTime")
    check("3 months is old, and no day isn't", L11_age.is_old("2025-07-16") and not L11_age.is_old("2026-06-01") and not L11_age.is_old("") and L11_age.ago("2025-07-16") == "1 year ago" and L11_age.ago("2026-05-01") == "2 months ago" and L11_age.when("2025-07-16") == "July 2025")
    L11_age.MONTHS[0] = 12
    check("you can change how long", not L11_age.is_old("2025-12-01"))
    L11_age.MONTHS[0] = 3
    b = L4_bank.Bank(tmp / "age.db")
    keep = lambda n, t, day: b.keep(W1_files.Line(f"chat:{day}", n, t, "", day, n), "kept", "MiniMax")
    jobs, later, fresh, sell = keep(1, "i have three jobs now and buy tickets", "2025-07-16"), keep(2, "i quit two jobs, i dont have three jobs not anymore", "2025-11-02"), keep(3, "i want to sell stickers", "2026-07-01"), keep(4, "i want to sell people a warm hat in line", "2025-08-01")
    add = lambda t, ids: b.do("INSERT INTO ideas(time, kind, title, text, lines, state, slug) VALUES('2026-07-01 10:00', 'insight', ?, ?, ?, 'new', ?)", t[:20], t, json.dumps(ids), L5_learned.slug(t)[:20])
    one, two, three = add("Money changes what feels possible.", [jobs]), add("People pay when they wait.", [sell]), add("The hat is a plan for the line.", [sell])
    n = L11_age.look(b, near)
    st = lambda i: b.one("SELECT * FROM ideas WHERE id=?", i)
    check("you said something newer: the older one is only history, with your newer line", n == 1 and st(one)["state"] == "was" and "2025-11-02" in st(one)["why"], (n, dict(st(one))))
    check("a fact from last year says so, and a lesson doesn't get old", "[from August 2025, may not be true anymore]" in L8_insights.page(st(three)) and "may not be true" not in L8_insights.page(st(two)), L8_insights.page(st(three)))
    asked = near.asked
    L11_age.look(b, near)
    check("...and it's not asked again when nothing is new", near.asked == asked)
    L8_insights.rate(b, three, "was")
    p = W10_safety.Place(tmp / "age").make()
    L8_insights.write(b, p)
    then = (p.learned / "insights" / "back_then.txt").read_text()
    check("'was true, not anymore' goes to Back then: not shown as true, and not as a mistake", st(three)["state"] == "was" and "The hat is a plan" in then and "The hat" not in (p.learned / "insights" / "ALL.txt").read_text() and "The hat" not in (p.learned / "insights" / "thrown_out.txt").read_text())
    L8_insights.rate(b, three, "back")
    check("...and you can put it back", st(three)["state"] == "right")
    line = lambda i: b.one("SELECT * FROM lines WHERE id=?", i)
    check("old lines written like it's now are thrown out", "like it's true now" in L8_insights.why_weak({"title": "Three jobs", "text": "You still have three jobs and buy tickets with it."}, [line(jobs)], []) and L8_insights.why_weak({"title": "Three jobs", "text": "In July 2025 you had three jobs and could buy tickets."}, [line(jobs)], []) == "",
          L8_insights.why_weak({"title": "Three jobs", "text": "In July 2025 you had three jobs and could buy tickets."}, [line(jobs)], []))
    check("the writers hear what day it is, and that it's old", "Today is July 2026" in L11_age.tell() and "from August 2025 or before" in L11_age.tell([line(sell)]) and "Everything here" not in L11_age.tell([line(fresh)]))
    check("she asks about old plans, and not about new ones or what's over", [r["id"] for r in L11_age.to_ask(b)] == [sell], [r["text"] for r in L11_age.to_ask(b)])
    check("the morning page asks it too", any("STILL WANT THIS?" in x for x in W9_morning.page(b)) and any("warm hat" in x for x in W9_morning.page(b)))
    L11_age.say(b, sell, True)
    check("still true: it counts as said today", L11_age.day_of(line(sell)) == "2026-07-16" and not L11_age.is_old(L11_age.day_of(line(sell))) and L11_age.to_ask(b) == [])
    L11_age.say(b, sell, False)
    check("not anymore: she doesn't build on it", [r["id"] for r in L11_age.still(b, near, [line(sell), line(fresh)])] == [fresh])
    t = b.do("INSERT INTO topics(slug, title, words) VALUES('jobs', 'Selling umbrellas', '[\"umbrellas\"]')")
    for n, w in enumerate(("i want to sell umbrellas at the gate", "umbrellas sell when it rains"), 1):
        (tmp / f"umbrella{n}.txt").write_text(w + "\n")
        b.do("UPDATE lines SET topic=? WHERE id=?", t, b.keep(W1_files.Line(str(tmp / f"umbrella{n}.txt"), 1, w, "", f"2025-09-0{n}", 1), "kept", "MiniMax"))
    heard = []
    far = type("F", (), {"why": "", "json": lambda s, m, schema, most=80, purpose="": (heard.append(purpose), think(m[0]["content"], m[-1]["content"]))[1]})()
    d = L7_tools.use(b, Mind(near, far), H1_you.You("alone", None, b), p, t, "what about the umbrellas?")
    check("only old lines about it: no advice, MiniMax isn't asked, and she says what to do", d["action"] is None and "September 2025" in d["why_not"] and "Still true?" in d["why_not"] and heard == [], (d, heard))
    b, p, _ = stormy(tmp, "oldidea")
    b.do("UPDATE lines SET day='2025-07-16'")
    d = W7_pick.out(b, Mind(near), p)
    i = next(iter(b.ideas("new", kind="storm")), None)
    check("...and she says what to do", "Still true?" in d["why"], d)
    check("old ideas wait: she makes nothing from them", i is None)
    b.do("UPDATE lines SET fresh='2026-07-10'")
    W7_pick.out(b, Mind(near), p)
    i = b.ideas("new", kind="storm")[0]
    b.do("UPDATE lines SET fresh=''")
    check("an idea that got old comes back as a question", "[you wanted this in July 2025. Still want it?]" in W7_pick.page(b, i), W7_pick.page(b, i))
    W7_pick.rate(b, i["id"], "right")
    check("you still want it: then its lines count as new again", not any("Still want it?" in x for x in W7_pick.page(b, b.one("SELECT * FROM ideas WHERE id=?", i["id"]))))

    print("\nIn the menu")
    b, p, _ = stormy(tmp, "menu18")
    b.do("UPDATE lines SET worth=2 WHERE id<=3")
    b.do("UPDATE lines SET day='2025-07-16', text='i want to sell ' || text WHERE id=5")
    b.do("INSERT INTO ideas(time, kind, title, text, lines, state, slug) VALUES('2026-07-01 10:00', 'insight', 'Old one', 'You had three jobs then.', '[7]', 'new', 'old-one')")
    b.db.commit()
    go = lambda k: (M0_menu.Menu(type("A", (), {"config": Config})(), screen=k, say=lambda *a, **q: None, boss=boss_for(p), place=p, browse=k.browse).run(), k)[1]
    first = b.one("SELECT text FROM lines WHERE id=1")["text"]
    go(Keys("Left out", first, "Put it back"))
    check("Left out: you can put a line back", b.one("SELECT worth, worth_by FROM lines WHERE id=1")["worth"] == 1)
    go(Keys("Still true?", "Still true"))
    check("Still true?: she asks, and you say yes", len(b.all("SELECT 1 FROM lines WHERE fresh='2026-07-16'")) == 1)
    go(Keys("Insights", "Old one", "Was true, not anymore"))
    check("the third button is there", b.one("SELECT state FROM ideas WHERE slug='old-one'")["state"] == "was")
    go(Keys("Insights", "Back then", "Old one", "Still true"))
    check("...and Back then, with a way back", b.one("SELECT state FROM ideas WHERE slug='old-one'")["state"] == "right")
    go(Keys("Settings", "Old after", "Old after"))
    check("Settings: old after 3, 6 or 12 months", storm.settings(p)["old"] == 12)
    L11_age.MONTHS[0] = 3

    here = tmp / "moved"
    (here / "preliminary-filters").mkdir(parents=True)
    (here / "preliminary-filters" / "F1_private.py").write_text("new")
    (here / "V2_private.py").write_text("before")
    p = W10_safety.Place(here)
    check("the two files that moved are put aside after unzipping, not deleted", storm.tidy(p, here) == 1 and not (here / "V2_private.py").exists() and (p.data / "old_files" / "V2_private.py").read_text() == "before" and storm.tidy(p, here) == 0)


def v19(tmp):
    print("\nNew in v19")
    import L12_workflows
    b, p, _ = stormy(tmp, "v19")
    near, ids = Fake(), [r["id"] for r in b.all("SELECT id FROM lines ORDER BY id")]
    soup, bikes = (b.do("INSERT INTO topics(slug, title, words) VALUES(?,?,'[]')", w, w) for w in ("soup", "bikes"))
    b.do(f"UPDATE lines SET topic=? WHERE id IN ({','.join(map(str, ids[:4]))})", soup)
    b.do(f"UPDATE lines SET topic=?, day='2026-07-01' WHERE id IN ({','.join(map(str, ids[4:7]))})", bikes)
    sub = F3_worth_it.subjects(b)
    rows = {r["id"]: r for r in W12_tunnels.material(b)}
    got = W4_tentacles.starts("wander", ids, rows, b, 5, 1, subject=sub)
    check("she starts in your biggest subjects, and what isn't old goes first", F3_worth_it.biggest(b) == [soup, bikes] and set(got) <= set(sub) and set(got[:3]) == set(ids[4:7]), (got, sub))
    b.do("UPDATE lines SET worth_by='Qwen' WHERE id=?", ids[0])
    b.do("UPDATE lines SET worth_by='you' WHERE id=?", ids[1])
    F3_worth_it.look(b, near)
    by = lambda i: b.one("SELECT worth_by FROM lines WHERE id=?", i)["worth_by"]
    check("the filter has a new rule: his older picks are done once more, and yours stay", by(ids[0]) == F3_worth_it.ROUND and by(ids[1]) == "you")
    x = {"title": "t", "idea": "If you started today, you would check the exact hardware support before assuming the install would work.", "first": "f", "lines": [rows[i] for i in ids[:2]]}
    check("'check this first' isn't an idea", "check something first" in W6_judge.without_one(b, x) and not W6_judge.CHECK_FIRST.search("Sell umbrellas at the soup stand when it rains."))
    weak = lambda t: L8_insights.why_weak({"title": "Upload speed", "text": t}, [{"text": "upload in thirty minutes with crf 16 and h.265", "day": "2026-07-01", "who": "", "state": "kept", "fresh": ""}], [])
    check("only repeating your settings is out", weak("Your upload in thirty minutes with CRF 16 and H.265 keeps speed and quality.") == "it only repeats your settings")
    check("fancy talk is out", all(L8_insights.FANCY.search(t) for t in ("That blip proves the whole shape of it.", "The map is not a listing; it is a set of cars.")) and not L8_insights.FANCY.search("People pay when they're waiting."))
    said = {"name": "Rain watch", "why": "The soup stand sells out when it rains.", "steps": [{"block": "when", "what": "every morning"}, {"block": "get", "what": "the weather"}, {"block": "do", "what": "a message to bring umbrellas"}], "from": [1, 2]}
    far = type("F", (), {"why": "", "json": lambda s, m, schema, most=80, purpose="": said})()
    b.do("UPDATE lines SET fresh='2026-07-10' WHERE topic=?", soup)
    d = L12_workflows.make(b, Mind(near, far), p)
    told = (p.learned / "workflows" / "ALL.txt").read_text()
    check("a workflow has its steps and lines, and you always say yes before the last one", d["made"] >= 1 and told.index(L12_workflows.YES) < told.index("a message to bring") and "from:" in told, (d, told))
    said["steps"] = said["steps"][1:]
    check("wrong steps: no workflow, and it says why", L12_workflows.make(b, Mind(near, far), p)["out"][0][1] == "the steps aren't right")
    b.do("UPDATE lines SET fresh='', day='2025-01-01'")
    check("old subjects wait too", {w for _, w in L12_workflows.make(b, Mind(near, far), p)["out"]} == {F3_worth_it.OLD})
    b.do("UPDATE lines SET day='2026-07-01'")
    d = W14_compare.run(b, Mind(near))
    said = "\\n".join(M0_menu.rules(d | {"stopped": {"because": 2}, "out": {"old": [["an idea", "a reason"]], "new": []}}))
    check("test 6 says why something was stopped or thrown out", {"stopped", "out"} <= set(d) and "2 times: because" in said and "a reason: an idea" in said, said)


def the_money(tmp, notes):
    print("\nThe money")
    log, place = StepLog(tmp / "money"), W10_safety.Place(tmp / "money2")
    log.picked("MiniMax M3", "line", "q", [], [], (1, 1), 0.401, 1, "")
    boss = boss_for(place, log=log)
    n = len(SENT)
    d = boss.run("learn", online=True, paths=[str(notes)])
    check("reading stops at $0.40, so there's always some left to think", "limit" in d["enough"] and d["unread"] > 0 and not any(x.startswith("=== note") for _, x in SENT[n:]) and d["kept"] == 0, d)

    def dear(*a):
        r = minimax(*a)
        r["usage"] = {"prompt_tokens": 1_600_000, "completion_tokens": 100}
        return r
    place, log = W10_safety.Place(tmp / "money3"), StepLog(tmp / "money4")
    boss = boss_for(place, log=log, send=dear)
    d = boss.run("learn", online=True, paths=[str(notes)])
    check("halfway: she stops, and says what's left", "limit" in d["enough"] and boss.answers <= 2 and not d.get("trouble"), (d.get("enough"), boss.answers))
    n = len(SENT)
    d = boss_for(place).run("learn", online=True, paths=[str(notes)])
    check("...and the next day she goes on, without reading it again", not d["enough"] and d["topics"] and not any(x.startswith("=== note") for _, x in SENT[n:]), d)


def tests_on_the_past(tmp):
    print("\nThe tests on your past")
    folder = tmp / "past"
    folder.mkdir()
    subjects = ["robot", "lemonade", "photo", "garden", "bicycle", "piano", "castle", "kite", "soup", "rocket", "window", "candle", "tractor", "violin"]
    for i in range(40):
        a, b_ = subjects[i % 14], subjects[(i * 3 + 1) % (14 if i < 22 else 7)]
        (folder / f"2026-{1 + i // 4:02d}-{1 + i % 4 * 7:02d} n.md").write_text(f"I want to work on the {a} because it's fun\nthe {b_} needs a new part this month\n")
    f = W1_files.look([str(folder)])
    lines, _ = W1_files.read(f.files)
    old, new, how = L1_past.split(f.files, 0.7)
    day = {p: d for p, _, d in f.files}
    check("the later files are really later, and nothing is in both", max(day[p] for p in old) < min(day[p] for p in new) and not old & new and "before" in how, how)
    same = [(p, s, "2026-12-24") for p, s, _ in f.files]
    o, n, how2 = L1_past.split(same, 0.7)
    check("files that all have the day of the move: a random part is hidden, and it says so", not o & n and len(o) == 28 and "random" in how2, how2)
    rows = L1_past.subjects(lines, old, new)
    check("she only ever sees lines from the older files", all(x.file in old for r in rows for x in r["lines"]))
    b, near = L4_bank.Bank(tmp / "past.db"), Mind(Fake())
    d = L1_past.test_1(b, near, f.files, lines)
    check("the test gives a score against 'most mentioned'", d["verdict"] in ("wins", "close", "loses") and 0 <= d["hers"] <= d["of"] and 0 <= d["most"] <= d["of"], d)
    check("too few files: she says so, and gives no score", L1_past.test_1(b, near, f.files[:5], lines)["verdict"] == "can't")
    good = [{"word": str(i), "back": i % 2 == 0, "facts": [], "said": [1 if i % 2 == 0 else 2]} for i in range(20)]
    w = L1_past.weigh(good)
    check("a question that always tells is worth a lot, and one that never does nothing", w[0][True] > 1 > -1 > w[0][False] and L1_past.without_itself(good) == 20)
    check("a small difference is called luck", L1_past.luck(3, 2) > 0.1 > L1_past.luck(6, 1))
    out = "\n".join(M0_menu.score({"test 1": d, "test 2": {"verdict": "can't", "why": "x"}}))
    check("the score is in plain words", "Most mentioned" in out and "Test 1" in out, out)


class Keys:
    """Plays you, instead of the screen: the rows you choose, and the lines you type."""
    def __init__(self, *rows, lines=()):
        self.rows, self.lines, self.seen, self.pages = list(rows), list(lines), [], []

    def choose(self, items, steps=(), step=0, head=(), at=0, foot="", more=(), right="", back="< Back"):
        self.seen.append((steps, step, items, list(head)))
        self.backs = [*getattr(self, "backs", []), back]
        want = self.rows.pop(0) if self.rows else None
        if want is None:
            return None, ""
        return next(i.value for i in items if i.name.startswith(want)), "enter"

    def page(self, lines, *a, **k):
        self.pages.append("\n".join(lines))

    def line(self, *a, **k):
        return self.lines.pop(0) if self.lines else None

    def browse(self, start="", keep=None):
        """You selected this folder."""
        return ([self.lines.pop(0)], False, []) if self.lines else None


def the_menu(tmp, place, notes):
    print("\nThe menu")
    say = lambda *a, **k: None
    adapter = type("A", (), {"config": Config(), "log": None, "picker": None})()
    menu = lambda k, pl, **b: M0_menu.Menu(adapter, k, say, boss_for(pl, **b), pl, k.browse)
    go = lambda k, pl, dropped="", **b: colors.strip(menu(k, pl, **b).run(dropped))
    new = W10_safety.Place(tmp / "menu")
    k = Keys("Learn", "Browse", "No, work alone", "Start without", lines=[str(notes)])
    out = go(k, new)
    check("Files > Help > Start, in order", [(x[0], x[1]) for x in k.seen[1:]] == [(M0_menu.STEPS, 0), (M0_menu.STEPS, 1), (M0_menu.STEPS, 2)], [(x[0], x[1]) for x in k.seen])
    check("you're optional: 'No, work alone' is on top", k.seen[2][2][0].name == "No, work alone" and "don't have to" in k.seen[2][3][0])
    head = "\n".join(k.seen[3][3])
    check("before you start: files, skipped, read only, private topics and the limit", all(x in head for x in ("Files", "Skipped", "private", "read only", "Private topics", "$0.50")), head)
    check("MiniMax is the first choice, and it says that Qwen looks for private lines first", k.seen[3][2][0].name == "Start" and "First Qwen looks for private lines" in k.seen[3][2][0].info)
    check("afterwards: a table with your topics", "TRUSTED" in out and "Not used" in out and "Nothing went online" in out, out)
    check("every row explains itself at the bottom, and names are short", all(i.info and len(i.name.split()) <= 5 for x in k.seen for i in x[2]))
    k = Keys("No, work alone", "Start", lines=[str(notes)])
    out = colors.strip(menu(k, new).ls())
    check("/ls goes on with step 2, and then she learns with MiniMax", "MiniMax: $" in out, out)
    n = len(SENT)
    out = go(Keys("Learn", "Same as last time", "No, work alone", "Start"), new)
    check("the same as last time, and only new notes are read", "0 new or changed" in out and not any(x.startswith("=== note") for _, x in SENT[n:]), out)
    check("Esc closes it and nothing is read", go(Keys("Learn"), W10_safety.Place(tmp / "none")) == "" and not (tmp / "none" / "storm_data" / "storm.db").exists())
    check("a path behind /witherstorm goes straight to step 2, and Esc at the end reads nothing", go(Keys("No, work alone"), W10_safety.Place(tmp / "none2"), f"'{notes / '2026-05-09 robot.md'}'") == "" and not (tmp / "none2" / "storm_data" / "last.json").exists())
    check("a private folder is refused in plain words", "private" in go(Keys(), new, str(notes / "private")))
    k = Keys("Learn", "Browse", "No, work alone", "Start", lines=[str(notes)])
    go(k, W10_safety.Place(tmp / "nokey"), key="")
    check("without a key there's one Start, and it says why", [i.name for i in k.seen[3][2]] == ["Start"] and "/picker" in k.seen[3][2][0].info)
    b = L4_bank.Bank(place.db)
    act = b.one("SELECT * FROM actions WHERE state='open' AND checks<>'[]' ORDER BY id DESC")
    out = go(Keys("Rate", act["act"], "It worked"), place)
    check("it worked: saved, and the checks go up", "count more" in out and b.one("SELECT state FROM actions WHERE id=?", act["id"])["state"] == "worked" and any(c["worked"] for c in b.checks(act["topic"])), out)
    t = next(t for t in b.topics() if b.checks(t["id"], L4_bank.TRUSTED))
    q = b.checks(t["id"], L4_bank.TRUSTED)[0]
    k = Keys("Topics", t["title"], "Read it", t["title"], "Checks", q["question"])
    go(k, place)
    where = list(place.learned.rglob(f"{q['id']:04d}-*.json"))
    check("you can read a topic, and say that a check is wrong", "What I learned" in k.pages[0] and len(where) == 1 and where[0].parent.name == "asleep", where)
    out = go(Keys("Ask", lines=[f"what should i do about {t['title']}"]), place)
    check("asking from the menu works", "TOOL" in out, out)
    out = go(Keys("Tests", "1 and 2", "Browse", lines=[str(notes)]), place)
    check("the tests run from the menu, or say why not", "Test 1" in out and "Test 2" in out, out)
    out = go(Keys("Tests", "3: advice", "I judge", "A", "B", "Both", "A", "B"), place)
    check("the blind test only tells whose was whose at the end", "Hers" in out or "nothing good enough" in out, out)
    k = Keys("Settings", "What MiniMax saw", "Your help", "MiniMax", "Private topics", "Wither storm")
    go(k, place)
    s = storm.settings(place)
    check("settings: what MiniMax saw, your help, MiniMax, private topics and off", "=== " in k.pages[0] and s == {"online": False, "private": False, "help": "close", "old": 3} and storm.is_off(place), s)
    go(Keys("Settings", "Your help", "Your help", "MiniMax", "Private topics", "Wither storm"), place)
    check("...and back again", storm.settings(place) == {"online": True, "private": True, "help": "alone", "old": 3} and not storm.is_off(place))
    (notes / "2026-10-01 talk.md").write_text("my therapy helps me to build the photo booth every week\n")
    n = len(SENT)
    boss_for(place).run("learn", online=True, paths=[str(notes)])
    check("private topics stay out while that switch is on", not any("my therapy" in x for _, x in SENT[n:]))
    storm.change(place, private=False)
    p2 = W10_safety.Place(tmp / "open")
    storm.change(p2, private=False)
    boss_for(p2).run("learn", online=True, paths=[str(notes)])
    check("...and go along when you turned it off", any("my therapy" in x for _, x in SENT[n:]))
    storm.change(place, private=True)
    go(Keys("Settings", "Not my words", "2026-06-20"), place)
    d = boss_for(place).run("learn", online=True, paths=[str(notes)])
    check("not my words: you can put a note back", d["ai"] == 0 and b.one("SELECT yours FROM notes WHERE path LIKE '%pasted chat%'")["yours"] == 1, d["ai"])
    check("your answer in the chat window gets to her", menu(Keys("Drop"), place)._you("line", "a line", "MiniMax: not sure") == ("drop", "") and menu(Keys(), place)._you("line", "x", "") == "stop")


def the_battle(tmp):
    print("\nThe 13 battle")
    e = L9_battle.elo([1, 2, 3], [(1, 2, 1.0, 32), (2, 3, 1.0, 32), (1, 3, 1.0, 32)])
    check("Elo: everyone starts at 1000, winners go up, and the points stay in the game", e[1] > 1000 > e[3] and abs(sum(e.values()) - 3000) <= 2 and L9_battle.elo([1, 2], []) == {1: 1000, 2: 1000}, e)
    strong, weak = L9_battle.elo([1, 2, 3], [(1, 2, 1.0, 32)] * 6 + [(3, 1, 1.0, 32)]), L9_battle.elo([1, 2, 3], [(1, 2, 1.0, 32)] * 6 + [(3, 2, 1.0, 32)])
    check("beating a strong one gives more than beating a weak one", strong[3] > weak[3] > 1000, (strong, weak))
    games = [(1, 2, 1.0, 32), (3, 1, 0.0, 32), (2, 3, 1.0, 16)] * 3
    check("the order of the games doesn't matter", L9_battle.elo([1, 2, 3], games) == L9_battle.elo([1, 2, 3], games[::-1]))
    check("a pair counts as one game, whoever judged it", L9_battle.record(1, [(1, 2, 1.0, 32), (1, 2, 0.0, 16), (3, 1, 0.5, 32)]) == (1, 2))

    class First(Fake):                                        # a judge that always says "the first one"
        def json(self, messages, schema, most=80, purpose=""):
            return {"win": [1] * len(re.findall(r"^Game ", messages[-1]["content"], re.M))}
    lazy = Mind(Fake(), First())
    lazy.far.why = ""
    got = L9_battle.duels(lazy, [("one grade a", "two grade k"), ("three grade k", "four grade a")])
    check("a judge that always picks the first one changes nothing: that's a draw", [g[0][0] for g in got] == [0.5, 0.5] and [g[1][0] for g in got] == [0.0, 1.0], got)
    b = L4_bank.Bank(tmp / "battle.db")
    p = W10_safety.Place(tmp / "bat").make()
    for n, (t, state, who) in enumerate((("I want to charge $5 for a photo", "kept", ""), ("sold 17 photos at the night market", "kept", ""), ("Photos sell best near the exit", "saved", "ai")), 1):
        b.keep(W1_files.Line(f"/n/{n}.md", n, t, "", f"2026-01-0{n}", n), state, "MiniMax", who)
    rows, heard = b.all("SELECT * FROM lines"), []
    far = type("F", (), {"why": "", "json": lambda s, m, schema, most=80, purpose="": (heard.append(m[-1]["content"]), think(m[0]["content"], m[-1]["content"]))[1]})()
    mind, old = Mind(Fake(), far), VERSIONS[0]
    say = lambda n, t: {"way": n, "title": f"Photo way {n}", "text": t}
    VERSIONS[0] = lambda said: [say(n, f"Sell the photo where people wait, grade {"abcdefghijk"[n]}. You sold 17 photos at the night market.") for n in range(1, 10)] + [
        say(10, "You asked if a photo can be sold at the night market, and then sold 17 photos there."), say(11, "The saved analysis says that photos sell at the exit of the night market."), say(12, "Charge $99 for a photo at the night market, grade z."),
        say(13, "Stay focused on the photo at the night market, because success takes time."), say(1, "Twice the same way, grade z."), say(44, "A way that isn't there, grade z.")]
    try:
        W1 = {"title": "Photos", "text": "Sell the photo where people wait."}
        L9_battle.WAYS, ways = [(a, b_) for a, b_ in L9_battle.WAYS], L9_battle.WAYS
        best, why = L9_battle.fight(b, mind, W1, rows)
        v = {x["way"]: x for x in b.all("SELECT * FROM versions")}
        check("13 versions, and only the best one wins", len(v) == 13 and best and "grade j" in best["text"] and best["won"] == best["played"] == 8 and best["elo"] > 1000, (len(v), best, why))
        check("weak ones are out before the first game, with the reason", [bool(v[w]["why"]) for w, _ in ways] == [False] * 9 + [True] * 4 and "only tells you what you wrote" in v[ways[9][0]]["why"] and "notes and lines" in v[ways[10][0]]["why"]
              and "made up a number" in v[ways[11][0]]["why"] and "anybody" in v[ways[12][0]]["why"], [(x["way"], x["why"]) for x in v.values()])
        check("nobody's way or number is taken twice", not any("grade z" in x["text"] and x["way"] != ways[11][0] for x in v.values()))
        check("MiniMax sees every pair both ways around", sum(x.count("grade j. You") for x in heard if "Game 1\n" in x) >= 16)
        i = L8_insights.add(b, best, rows, 8)
        L8_insights.write(b, p)
        one = next((p.learned / "insights").glob("photo-way*.txt")).read_text()
        check("the file has the date, the score and where it's partly from", "[partly from an AI, not checked]" in one and re.search(r"^made .* · won 8 of 8 · Elo 1\d\d\d$", one, re.M), one)
        fight_ = next((p.learned / "insights" / "battles").glob("*.txt")).read_text()
        check("all 13 are saved with their scores", all(w in fight_ for w, _ in ways) and "out. the missing piece" in fight_, fight_)
        n, first = 0, best["text"]
        while (pair := L9_battle.next_pair(b)) and n < 20:
            idea, x, y = pair
            L9_battle.vote(b, idea, x, y, 1.0 if "grade i" in x["text"] else 0.0 if "grade i" in y["text"] else 0.5)
            n += 1
        now = b.one("SELECT * FROM ideas WHERE id=?", i)
        check("your own picks count double: another one can win", n == 6 and "grade i" in now["text"] and first != now["text"], (n, now["text"], [(x["way"], x["elo"]) for x in b.all("SELECT * FROM versions ORDER BY elo DESC")][:3]))
        check("...and she learns your taste", "grade i" in L9_battle.taste_of(b) and "picked these himself" in L9_battle.taste_of(b))
        rows = [dict(rows[0]) | {"text": "I want to charge $5 for a photo, grade z"}, *rows[1:]]
        VERSIONS[0] = lambda said: [say(n, f"Sell a photo at the night market, that is all. A photo, grade {'abc'[n % 3]}.") for n in range(1, 14)]
        best, why = L9_battle.fight(b, mind, W1, rows)
        check("the best of 13 bad ones is still bad: your own line has to lose", best is None and "your own line" in why, (best, why))
        VERSIONS[0] = lambda said: [say(n, "You asked about a photo at the night market.") for n in range(1, 14)]
        check("all 13 weak: nothing is shown", L9_battle.fight(b, mind, W1, rows)[0] is None)
    finally:
        VERSIONS[0] = old
    old_one = b.do("INSERT INTO ideas(time, kind, title, text, lines, state, slug, sure) VALUES('2026-12-25 17:40', 'insight', 'Old', 'You asked about a photo at the night market.', ?, 'new', 'old', 7)", json.dumps([r_["id"] for r_ in b.all("SELECT id FROM lines")]))
    get = lambda: b.one("SELECT * FROM ideas WHERE id=?", old_one)
    VERSIONS[0] = lambda said: [say(n, f"Sell the photo where people wait, grade {'abcdefghijklmn'[n]}. You sold 17 photos.") for n in range(1, 14)]
    try:
        L8_insights.upgrade(b, mind)
        check("one from before gets the battle too, and a better one takes its place", "grade n" in get()["text"] and get()["time"] == "2026-12-25 17:40" and "You asked about a photo" in "\n".join(L9_battle.page(b, get()["battle"])), dict(get()))
        b.do("UPDATE ideas SET battle=0, text='Photos sell while people wait in line, grade z.' WHERE id=?", old_one)
        L8_insights.upgrade(b, mind)
        check("...but never when yours is better", "grade z" in get()["text"] and get()["battle"] == -1)
        n = len(heard)
        L8_insights.upgrade(b, mind)
        check("...and it isn't tried or paid for again", len(heard) == n)
        b.do("UPDATE ideas SET battle=0, text='You asked about a photo.', state='right' WHERE id=?", old_one)
        L8_insights.upgrade(b, mind)
        check("what you marked as right is never rewritten", get()["text"] == "You asked about a photo." and len(heard) == n)
        b.do("UPDATE ideas SET state='new' WHERE id=?", old_one)
        far.why = "it's too busy"
        L8_insights.upgrade(b, mind)
        far.why = ""
        check("MiniMax can't now: it's not counted as 'yours was better', but tried again later", get()["battle"] == 0)
    finally:
        VERSIONS[0] = old
    check("lines of people waiting are fine to talk about", not L8_insights.only_retells("The lines at the stadium are your shop window."))
    told = ["You asked whether every stand needs a big crowd to be worth an ad, then found small ones that did fine.", "You explored putting posters on a real map. The saved comparisons say that place matters.", "You questioned if size is needed for a good ad spot and how posters work.",
            "You treated paid posters, free comments and video posts as parts of the same idea, then asked why others missed it.", "You separated nearby ads from ads in shops, while the saved lesson warns that beacons failed."]
    check("the 5 book reports of the last run are all stopped", all(L8_insights.only_retells(t) for t in told), [L8_insights.only_retells(t) for t in told])
    check("...but saying what you did is fine after the point is made", not L8_insights.only_retells("Fill one block before you want the whole map. You asked if size matters, and it's the crowd nearby that does.") and not L8_insights.only_retells("You sold 17 photos without a single frame."))


def copied_pages(tmp):
    print("\nCopied pages")
    f = tmp / "page.txt"
    talk = [f"This is a longer sentence about stand number {n} that an AI wrote for the page." for n in range(8)]
    f.write_text("Skip to content Chat history You said: are their any soup stands that take cards at the stadium ChatGPT said: " + talk[0] + "\n" + "\n".join(talk[1:]) + "\nYou said:\ni want a soup stand that only takes cards because nobody has cash\nChatGPT said:\nGreat idea! Here's a comprehensive plan for the soup stand.\nhe said: hello to all of the people there\n")
    parts = W1_files.parts(str(f))
    texts = [p.text for p in parts]
    check("one long line is cut where someone else starts talking", texts[:5] == ["Skip to content Chat history", "You said:", "are their any soup stands that take cards at the stadium", "ChatGPT said:", talk[0]] and "he said: hello to all of the people there" in texts, texts[:6])
    check("buttons of the page and labels are never proof", not any(p.fine for p in parts if p.text in ("Skip to content Chat history", "You said:", "ChatGPT said:")))
    b, v, you = L4_bank.Bank(tmp / "page.db"), F2_your_words.Voice(MINE * 20), H1_you.You("alone", None, L4_bank.Bank(tmp / "page.db"))
    file, at = W1_files.look([str(f)]).files[0], {}
    for p in parts:
        at[p.at] = (file, p)
    marks = {}
    L0_read._keep(b, at, {"ai": [[1, len(parts)]], "best": [], "asked": []}, [(file, parts)], marks, you, v)
    mine = {p.text for p in parts if p.at not in marks[str(f)]["ai"]}
    check("your words stay yours, even when MiniMax says that all of it is an AI", {"are their any soup stands that take cards at the stadium", "i want a soup stand that only takes cards because nobody has cash"} <= mine and not mine & set(talk), mine)
    check("a file like that is read once more, and a normal one isn't", W1_files.print_of(str(f)).endswith("|cut") and not W1_files.print_of(__file__).endswith("|cut") or "said:" in Path(__file__).read_text())
    g, h = tmp / "page (2).txt", tmp / "other.txt"
    g.write_text(f.read_text() + "one more line at the end of it\n")
    h.write_text("a totally different note about kites and the wind on the beach today\n" * 3)
    files = W1_files.look([str(f), str(g), str(h)]).files
    t = W1_files.twins(files)
    check("the same chat in two notes is one place", len(t) == 1 and str(h) not in t and set(t) | set(t.values()) == {str(f), str(g)}, t)
    for path, same in t.items():
        b.do("INSERT INTO twins VALUES(?,?)", path, same)
    ids = [b.keep(W1_files.Line(str(x), 1, f"soup line {n}", "", ""), "kept", "MiniMax") for n, x in enumerate((f, g, h))]
    c = b.do("INSERT INTO checks(topic, line, question) VALUES(1, ?, 'q?')", ids[2])
    b.add_proof(c, "proof", ids[0]), b.add_proof(c, "proof", ids[1])
    check("...so it can't prove a check twice, and doesn't make her surer", len(json.loads(b.one("SELECT proof FROM checks WHERE id=?", c)["proof"])) == 1 and b.places(b.all("SELECT * FROM lines WHERE text LIKE 'soup line%'")) == 2)
    n = tmp / "near.txt"
    n.write_text("I went to my doctor today\nthe soup stand needs a lid\nmy password is zebra-lid-44\n")
    W1_files.TOPICS[:] = ["doctor"]
    check("what stands around a line never has a password or a private topic in it", L0_read.around(str(n), 2) == [])
    W1_files.TOPICS[:] = []
    check("...and a note that's gone breaks nothing", L0_read.around("/nowhere/x.txt", 2) == [])


def from_v15(tmp):
    print("\nComing from v15")
    p = W10_safety.Place(tmp / "v15").make()
    db = sqlite3.connect(p.db)
    db.executescript("""CREATE TABLE ideas(id INTEGER PRIMARY KEY, time TEXT, kind TEXT, title TEXT, text TEXT, lines TEXT DEFAULT '[]', head TEXT DEFAULT '', ai INTEGER DEFAULT 0, sure INTEGER DEFAULT 0, state TEXT, why TEXT DEFAULT '', slug TEXT DEFAULT '', by TEXT DEFAULT '');
        INSERT INTO ideas(time, kind, title, text, state, slug, head) VALUES('2026-12-25 17:40', 'insight', 'Old one', 'You asked about a map and it was good.', 'new', 'old-one', '[a.txt, line 3]'); PRAGMA user_version=15;""")
    db.commit(), db.close()
    check("nothing you had is moved away", not L4_bank.make_room(p) and not list(p.data.glob("before*")))
    b = L4_bank.Bank(p.db)
    L8_insights.write(b, p)
    check("your insights from v15 are still there, now with the date", "made Fri Dec 25 2026, 5:40 PM" in (p.learned / "insights" / "ALL.txt").read_text() and "You asked about a map" in (p.learned / "insights" / "old-one.txt").read_text())
    check("dates read right around noon and midnight", [L4_bank.nice(f"2026-01-05 {t}") for t in ("00:05", "12:00", "23:59")] == ["Mon Jan 5 2026, 12:05 AM", "Mon Jan 5 2026, 12:00 PM", "Mon Jan 5 2026, 11:59 PM"])


STORMY = ["the soup stand at the stadium sells out when it rains", "I want to sell umbrellas next to the soup stand when it rains", "kids at the piano school wait an hour for their lesson", "the piano school has an empty room in the morning",
          "parents wait outside the piano school in their car", "I plan to fix old bicycles in the empty garage", "the garage has a big door and nobody uses it in the morning", "the bicycle shop throws away good wheels every week",
          "bicycle wheels make a nice frame for a mirror", "the mirror in the hallway makes the room look twice as big", "I want to paint the hallway yellow because it's dark", "yellow umbrellas sold twice as fast as black ones",
          "the stadium lets people in two hours early", "early people at the stadium have nothing to do", "a photo with the mascot costs nothing to make", "the mascot walks past the soup stand before every game",
          "I decided to stop selling black umbrellas", "the bicycle garage could be open before the game", "soup in a bread bowl needs no plate", "bread from yesterday is free at the bakery", "the bakery opens at five and is empty until seven", "the piano teacher wants more students in the morning"]


def stormy(tmp, name="stormy"):
    """A bank with lines from many days, and its graph."""
    import W2_body
    folder, p = tmp / name, W10_safety.Place(tmp / (name + "_her")).make()
    folder.mkdir()
    b = L4_bank.Bank(p.db)
    for n, t in enumerate(STORMY):
        day = f"2026-{1 + n // 3:02d}-{1 + n:02d}"
        f = folder / f"{day} n{n}.txt"
        f.write_text(t + "\n")
        b.keep(W1_files.Line(str(f), 1, t, "", day, 1), "kept", "MiniMax")
    W2_body.build(b, p)
    return b, p, folder


def the_storm(tmp):
    print("\nThe storm")
    b, p, folder = stormy(tmp)
    before = photo_of(folder)
    rows = {r["id"]: r for r in W12_tunnels.material(b)}
    T = W12_tunnels.Tunnels(b, p)
    ids, dug = T.lines(), W12_tunnels.dig(b, list(rows.values()))
    kinds = {k for _, _, k, _, _ in dug}
    check("there are near, far and old tunnels, and never inside one note", kinds == {"near", "far", "old"} and all(rows[a]["file"] != rows[c]["file"] for a, c, *_ in dug), kinds)
    check("the graph gives back exactly what was dug", all(sorted(x for x, _, _ in T.go(i, k)) == sorted(c for a, c, kind, _, _ in dug if (a, kind) == (i, k)) for i in ids for k in W12_tunnels.KINDS))
    one = [dict(rows[ids[0]]) | {"id": n, "text": t, "file": "/n/same.txt"} for n, t in ((9001, "the blue whale statue costs a lot"), (9002, "a blue whale statue needs a roof"))]
    check("two lines of one note are never linked, but from two notes they are", not W12_tunnels.dig(b, one) and W12_tunnels.dig(b, [one[0], one[1] | {"file": "/n/other.txt"}]))
    a, c = next((a, c) for a, c, k, _, _ in dug if k == "far" and len(T.go(a, "far")) > 1)
    last = T.go(a, "far")[-1][0]
    strong = {to: s for to, s, _ in T.go(a, "far")}[last]
    W12_tunnels.rate(b, [(a, last)], 2)
    T.close()
    T = W12_tunnels.Tunnels(b, p)
    check("a warm trail gets stronger", {to: s for to, s, _ in T.go(a, "far")}[last] > strong)
    T.close()
    for _ in range(30):
        W12_tunnels.warm(b, [])
    check("and a boring one fades until it's forgotten", not b.all("SELECT 1 FROM trails"))

    print("\nThe tentacles")
    move, mind = W4_tentacles.MOVES[0], Mind(Fake())
    origin, read = lambda i: b.origin(rows[i]["file"]), W7_pick.reader(b)
    T = W12_tunnels.Tunnels(b, p)
    t = W4_tentacles.Tentacle(move, T, read, mind)
    x = t.run(a, origin)
    check("a tentacle walks, reads real lines and writes one idea", x and len(x["lines"]) >= 2 and x["trail"][0] == f"WANDER {a}" and x["trail"][-1] == "WRITE" and {s.split()[0] for s in x["trail"]} <= set(W4_tentacles.STEPS), x and x["trail"])
    check("every line is from another note", len({r["file"] for r in x["lines"]}) == len(x["lines"]))
    for bad in ("DELETE", "MOVE", "RUN"):
        try:
            t.step(bad, 1)
            check(f"it can't {bad}", False)
        except W4_tentacles.Stop:
            check(f"it can't {bad}", True)
    try:
        for _ in range(50):
            t.step("OPEN", 1)
        check("too many steps stops it", False)
    except W4_tentacles.Stop:
        check("too many steps stops it", True)
    gone = Path(x["lines"][1]["file"])
    words = gone.read_text()
    gone.write_text("something else now\n")
    t = W4_tentacles.Tentacle(move, T, W7_pick.reader(b), mind)
    y = t.run(a, origin)
    check("a line you removed is never used", y is None or x["lines"][1]["id"] not in {r["id"] for r in y["lines"]})
    gone.write_text(words)
    T.close()
    before = photo_of(folder)
    check("3 tentacles: always one near, one far and one old, and other ones the next night", [sorted(m[1] for m in W4_tentacles.tonight(n, 3)) for n in (1, 2, 9)] == [["far", "near", "old"]] * 3 and W4_tentacles.tonight(1, 3) != W4_tentacles.tonight(2, 3))
    check("13 tentacles have 13 different moves", len({m[0] for m in W4_tentacles.tonight(1, 13)}) == 13)

    print("\nThe judge and the boss")
    two = [rows[ids[0]], rows[ids[5]]]
    good = {"title": "Soup for early people", "idea": f"Bring the {' '.join(terms(two[0]['text'])[:3])} together with the {' '.join(terms(two[1]['text'])[:3])}. That's where the time is.", "first": "Ask the owner for one Saturday", "lines": two}
    bad = {"no source": {"lines": two[:1]}, "said no to this": {"idea": "Sell cold tea from a boat at the harbor every single night, next to the umbrellas and soup."}, "homework": {"first": "Research the market"}, "no first step": {"first": ""}, "notes and lines": {"idea": good["idea"] + " The saved lesson says so."},
           "made up a price": {"first": "Ask the owner to pay $900"}, "made up a number": {"idea": good["idea"] + " It makes $900."}, "only tells you": {"idea": "You wrote about " + good["idea"][6:]}}
    b.do("INSERT INTO actions(topic, act, uses, checks, state) VALUES(0, 'Sell cold tea from a boat at the harbor every single night', '[]', '[]', 'failed')")
    check("a good one gets through the rules", W6_judge.why_not(b, good) == "", W6_judge.why_not(b, good))
    for why, d in bad.items():
        check(f"out: {why}", why in W6_judge.why_not(b, good | d), W6_judge.why_not(b, good | d))
    said = [f"Bring umbrellas to the {terms(two[0]['text'])[0]} {terms(two[0]['text'])[1]} when clouds arrive, and rent them out for two games, grade c.", f"Wheels and mirrors beat the {terms(two[0]['text'])[0]} {terms(two[0]['text'])[1]} on Sunday, because garages open early and nobody looks up before noon, grade k.", f"Bread twisted around a {terms(two[0]['text'])[0]} {terms(two[0]['text'])[1]} sells itself.",
            f"Lessons before a {terms(two[0]['text'])[0]} {terms(two[0]['text'])[1]} are already known around here.", f"Mascots without a {terms(two[0]['text'])[0]} {terms(two[0]['text'])[1]} look pointless at noon.", f"Everyone wants a {terms(two[0]['text'])[0]} {terms(two[0]['text'])[1]}, and everyone alive eats."]
    many = W6_judge.judge(b, mind, [good | {"idea": t} for t in said])
    check("the judge throws out: twisted, already known, pointless, for anybody", [x["why"] for x in many] == ["it lost all its games", "", "it twists what the lines say", "it's already in one of your lines", "you can't do anything with it", "it fits just anybody"], [x["why"] for x in many])
    check("what's left plays each other, and the better one has more points", many[1]["elo"] > 1000 > many[0]["elo"], (many[0]["elo"], many[1]["elo"]))

    print("\nA night")
    got = W7_pick.out(b, mind, p)
    n1 = b.one("SELECT * FROM nights")
    ideas = b.ideas("new", kind="storm")
    check("one night: 3 tentacles, and 3 ideas at most", n1["arms"] == 3 and 3 <= got["made"] <= 9 and 1 <= got["kept"] <= 3 and len(ideas) == got["kept"], (got, [(i["state"], i["why"]) for i in b.all("SELECT * FROM ideas WHERE kind='storm'")]))
    check("every idea stands on 2 real lines from 2 notes, and has its trail", all(b.places([b.one("SELECT * FROM lines WHERE id=?", i) for i in json.loads(x["lines"])]) >= 2 and json.loads(x["trail"])["steps"] for x in ideas))
    check("every tentacle had its own branch", len({i["branch"] for i in b.all("SELECT branch FROM ideas WHERE kind='storm'")}) == 3 and all(i["branch"].startswith("night-1/") for i in ideas))
    check("the others are out, with the reason", all(i["why"] for i in b.ideas("out", kind="storm")) and not b.ideas("branch", kind="storm"))
    trails = [tuple(r) for r in b.all("SELECT src, dst, heat FROM trails ORDER BY src, dst")]
    check("the trails of the best ones are warm now", trails and {(a, c) for a, c, _ in trails} == {tuple(e) for x in ideas for e in json.loads(x["trail"])["edges"]})
    b.do("INSERT INTO ideas(time, kind, title, text, first, lines, state, night, branch, trail) VALUES('2026-01-01 00:00', 'storm', 'Left behind', ?, 'Ask the owner', ?, 'branch', 1, 'night-1/combine', '{\"steps\": [], \"edges\": []}')", good["idea"], json.dumps([r["id"] for r in two]))
    W7_pick.out(b, mind, p)
    check("what a night didn't finish is judged the next night", b.one("SELECT state FROM ideas WHERE title='Left behind'")["state"] != "branch")
    W7_pick.out(b, mind, p)
    sets = [set(json.loads(i["lines"])) for i in b.ideas("new", kind="storm")]
    check("two ideas never stand on the same lines, also not from different nights", len(sets) >= 2 and not any(len(x & y) >= 2 and len(x & y) >= 0.6 * min(len(x), len(y)) for n, x in enumerate(sets) for y in sets[n + 1:]) and b.all("SELECT 1 FROM ideas WHERE why LIKE '%same lines%'"), sets)
    texts = [i["text"] for i in b.ideas("new", kind="storm")]
    check("the same idea never comes twice", len(texts) == len(set(texts)))
    check("other places every night", len({i["lines"] for i in b.all("SELECT lines FROM ideas WHERE kind='storm'")}) > 9)
    W7_pick.rate(b, ideas[0]["id"], "wrong")
    check("boring: it's gone, and it's on the list of things she never says again", "boring" in b.one("SELECT why FROM ideas WHERE id=?", ideas[0]["id"])["why"] and ideas[0]["text"] in W6_judge.corrections(b)[0] and "Never again" in W6_judge.warnings(b))
    now = len(b.all("SELECT 1 FROM trails"))
    W7_pick.go_back(b, 1)
    check("go back to a night: its trails are exactly there again, and no night is lost", [(a, c, round(h, 2)) for a, c, h in map(tuple, b.all("SELECT src, dst, heat FROM trails ORDER BY src, dst"))] == [(a, c, round(h, 2)) for a, c, h in trails] != [] and now != 0 and len(b.all("SELECT 1 FROM nights")) == 3)
    check("two nights next to each other", dict((r[0], r[1:]) for r in W7_pick.compare(b, 1, 2))["Tentacles"] == (3, 3) and len(W7_pick.compare(b, 1, 2)) == 7)
    W7_pick.write(b, p)
    page = (p.learned / "storm" / "ALL.txt").read_text()
    check("the storm has its folder: a file for every night, with date, first step and lines", (p.learned / "storm" / "night-2.txt").exists() and all(x in page for x in ("@winterStorm [night-", "made ", "first step: ", "from:")), page[:400])
    check("your files are exactly the same", photo_of(folder) == before)
    empty = L4_bank.Bank(tmp / "e.db")
    ep = W10_safety.Place(tmp / "ep").make()
    import W2_body
    W2_body.build(empty, ep)
    check("nothing learned: she says so, and doesn't go out", "needs more" in W7_pick.out(empty, mind, ep)["why"] and not empty.all("SELECT 1 FROM nights"))

    print("\nThe boss")
    mat = list(rows.values())
    check("your notes don't have it: really hard", W0_boss.sort(b, mind, "how do submarines breathe", mat)[0] == W0_boss.REALLY)
    check("about the world outside: really hard, without asking an AI", W0_boss.sort(b, None, "is it legal to sell soup at the stadium", mat)[0] == W0_boss.REALLY)
    check("lines but no answer: hard", W0_boss.sort(b, mind, "nobody comes to the soup stand at the stadium", mat)[0] == W0_boss.HARD)
    HOW_HARD[0] = 1
    check("an AI can't make it easy when there's no tool for it", W0_boss.sort(b, mind, "nobody comes to the soup stand at the stadium", mat)[0] == W0_boss.HARD)
    HOW_HARD[0] = 3
    check("...but it can make it harder", W0_boss.sort(b, mind, "nobody comes to the soup stand at the stadium", mat)[0] == W0_boss.REALLY)
    HOW_HARD[0] = 2
    level, why, about = W0_boss.sort(b, mind, "is it legal to sell soup at the stadium", mat)
    paste = W0_boss.to_paste(b, "is it legal to sell soup at the stadium", about, why)
    check("the question for Claude has your problem and your real lines, nothing made up", "is it legal" in paste and any(t in paste for t in STORMY) and all(q in STORMY for q in re.findall(r'^- "(.*)" \(', paste, re.M)), paste)

    print("\nThe storm against plain search")
    b9, p9, _ = stormy(tmp, "ten")
    pairs = W13_ten.make(b9, mind, p9)
    check("10 pairs, from 10 different places", len(pairs) == 10 and len({x["start"] for x in pairs}) == 10 and any(x["storm"] and x["plain"] for x in pairs), [(bool(x["storm"]), bool(x["plain"])) for x in pairs])
    check("having nothing loses from having something", W13_ten.judged(b, mind, [{"storm": "", "plain": "x"}, {"storm": "x", "plain": None}, {"storm": None, "plain": None}, {"storm": "grade a", "plain": "grade k"}]) == [0.0, 1.0, None, 0.0])
    verdicts = [W13_ten.save(b, r_, "x")["verdict"] for r_ in ([1.0] * 6 + [0.0] * 4, [0.0] * 6 + [1.0] * 2, [1.0] * 3 + [None] * 7, [1.0] * 9 + [0.0])]
    check("she only wins when it can't be luck", verdicts == ["close", "loses", "can't", "wins"], verdicts)
    check("a win gives her 13 tentacles", W7_pick.arms(b) == 13)
    got = W7_pick.out(b, mind, p)
    check("...and then 13 go out", b.one("SELECT arms FROM nights ORDER BY id DESC")["arms"] == 13 and got["made"] > 3, got)
    W13_ten.save(b, [0.0] * 8 + [1.0], "x")
    check("a loss brings her back to 3", W7_pick.arms(b) == 3)

    print("\nThe morning page")
    b.keep(W1_files.Line("/n/m.txt", 1, "black umbrellas are fine after all", "", "2026-10-01", 1), "proof", "MiniMax")
    line = lambda t: b.one("SELECT id FROM lines WHERE text LIKE ?", t + "%")["id"]
    b.do("INSERT INTO checks(topic, line, question, against) VALUES(0, ?, 'q?', ?)", line("I decided to stop"), json.dumps([line("black umbrellas")]))
    page = "\n".join(W9_morning.page(b))
    check("what you keep coming back to, what you'd do, where you changed your mind, and the storm", all(x in page for x in ("YOU KEEP COMING BACK TO", "YOU SAID YOU'D DO THIS", "YOU CHANGED YOUR MIND", "FROM THE STORM", "I plan to fix old bicycles")), page)
    quotes = re.findall(r'^ +(?:first: +|then: +)?"(.*?)"  ', page, re.M)
    check("every line on it is really yours", quotes and all(b.one("SELECT 1 FROM lines WHERE text=?", q) for q in quotes), quotes)
    check("nothing learned yet: an empty page says so", "Nothing yet" in "\n".join(W9_morning.page(empty)))


def storm_menu(tmp, port):
    print("\nThe storm in the menu")
    del port
    b, p, folder = stormy(tmp, "menustorm")
    say = lambda *a, **k: None
    adapter = type("A", (), {"config": Config(), "log": None, "picker": None})()

    def go(k, **more):
        return colors.strip(M0_menu.Menu(adapter, k, say, boss_for(p, **more), p, k.browse).run(""))
    n = len(SENT)
    out = go(Keys("Storm", "Let her out"))
    check("let her out: real locked program, MiniMax, and what she kept", "Night 1" in out and "@winterStorm [" in out and "MiniMax: $" in out and "Not proven yet" in out and len(SENT) > n, out)
    out = go(Keys("Storm", "Give her", lines=["is it legal to sell soup at the stadium"]))
    check("really hard: a question to paste", out.startswith("REALLY HARD") and "My problem: is it legal" in out and (p.learned / "storm" / "ask_claude.txt").exists(), out)
    out = go(Keys("Storm", "Give her", lines=["nobody comes to the soup stand at the stadium"]))
    check("hard: the storm goes out for it", out.startswith("HARD") and "Night 2" in out, out)
    n = len(SENT)
    boss_for(p).run("storm", asked="nobody comes to the soup stand at the stadium since my mom runs it", online=True)
    check("a problem about family stays here: nothing goes online for it", len(SENT) == n)
    d = boss_for(p).run("storm", asked="nobody comes to the soup stand at the stadium since i threw up there", online=True)
    check("...also when only the meaning is private, and Qwen does it alone", len(SENT) == n and not d.get("trouble") and d["level"], d)
    first = b.ideas("new", kind="storm")[0]
    k = Keys("Storm", "Ideas", first["title"], "Its trail", first["title"], "More like this")
    go(k)
    check("you can see its trail with the real lines, and say more", "WANDER" in k.pages[0] and 'OPEN' in k.pages[0] and any(t in k.pages[0] for t in STORMY) and b.one("SELECT state FROM ideas WHERE id=?", first["id"])["state"] == "right", k.pages)
    k = Keys("Storm", "Nights", "Night 1", "Compare it", "Night 2", "Night 1", "Read it", "Night 1", "Go back to it")
    go(k)
    check("nights: compare two, read one, go back to one", "NIGHT 1" in colors.strip(k.pages[0]) and "Mood" in k.pages[0] and "Night 1" in k.pages[0] and "goes on from there" in k.pages[2], k.pages)
    k = Keys("Morning page", None, )
    go(k)
    check("the morning page opens from the menu, and is in the folder", "Good morning" in k.pages[0] and (p.learned / "MORNING.txt").exists())
    out = go(Keys("Tests", "4: storm", "They judge"))
    check("test 4 without you", "Test 4" in out and "Judged by MiniMax and Qwen" in out, out)
    out = go(Keys("Tests", "4: storm", "I judge", *["Both the same"] * 10))
    check("test 4 with you: they never say whose is whose", "Test 4" in out, out)
    n = len(SENT)
    full = StepLog(tmp / "fullstorm")
    full.picked("MiniMax M3", "line", "q", [], [], (1, 1), 0.50, 1, "")
    out = go(Keys("Storm", "Let her out"), log=full)
    check("no money left: the storm stops too, and nothing goes out", "limit" in out and len(SENT) == n, out)
    check("...and the storm never touched your files", all((folder / f).read_text().strip() in STORMY for f in os.listdir(folder)))


def going_back(tmp, notes):
    print("\nBack")
    say, place = lambda *a, **k: None, W10_safety.Place(tmp / "backmenu")
    adapter = type("A", (), {"config": Config(), "log": None, "picker": None})()

    class Goes(Keys):
        """None in the list = Back."""
        def choose(self, items, steps=(), step=0, **k):
            if not self.rows:
                raise EOFError
            return super().choose(items, steps, step, **k)

    def walk(*rows, lines=()):
        k = Goes(*rows, lines=lines)
        k.choose = lambda items, steps=(), step=0, head=(), at=0, foot="", more=(), right="", back="< Back": Goes.choose(k, items, steps, step, head=head, at=at, foot=foot, more=more, right=right, back=back)
        try:
            out = M0_menu.Menu(adapter, k, say, boss_for(place), place, k.browse).run("")
        except EOFError:
            out = "still open"
        return k, out
    k, out = walk("Learn", "Browse", "No, work alone", None, "Only when", None, None, None, "Settings", None, None, lines=[str(notes), str(notes)])
    way = [(s[0], s[1]) for s in k.seen]
    S = M0_menu.STEPS
    check("Start > Help > Files > the first screen, one step at a time", way[:6] == [((), 0), (S, 0), (S, 1), (S, 2), (S, 1), (S, 2)] and way[6:10] == [(S, 1), (S, 0), ((), 0), (("Settings",), 0)], way)
    check("only the first screen closes, all the others have < Back", out == "" and [b for b in k.backs if b == "Close"] and all((b == "Close") == (s[0] == ()) for b, s in zip(k.backs, k.seen)), k.backs)
    check("nothing was read on the way", not (tmp / "backmenu" / "storm_data" / "last.json").exists())
    keep, home = {}, tmp / "backhome"
    home.mkdir()
    (home / "a.txt").write_text("x"), (home / "b.txt").write_text("y")
    from prompt_toolkit.input import create_pipe_input
    from prompt_toolkit.output import DummyOutput

    def browse(*typed):
        with create_pipe_input() as inp:
            for t in typed:
                inp.send_text(t)
            inp.send_text("\x03")
            return M1_browse.run(home, "", inp, DummyOutput(), keep)
    check("in your files: the last row is < Back, and Enter on it goes back", browse(" ", "\x1b[A\x1b[A" if False else "\x1b[A", "\r") is None and keep["browser"].files, keep.get("browser") and keep["browser"].files)
    got = browse("go\r")
    check("...and what you selected is still selected", got and got[0] == [str(home / "a.txt")], got)
    b = M1_browse.Browser(home)
    check("there's always a < Back row", b.rows[-1].name == "< Back" and M1_browse.Browser(home).open(b.rows[-1]) == "back")

    def pressed(f, *typed):
        with create_pipe_input() as inp:
            for t in typed:
                inp.send_text(t)
            inp.send_text("\x03")
            return f(inp=inp, out=DummyOutput())
    pick = [M2_screen.Item("a", value=1), M2_screen.Item("b", value=2)]
    check("the row, Esc and the left arrow all go back", pressed(lambda **k: M2_screen.choose(pick, **k), "\x1b[A\r") == (None, "enter") and pressed(lambda **k: M2_screen.choose(pick, **k), "\x1b[D") == (None, "") and pressed(lambda **k: M2_screen.choose(pick, **k), "\x1b[B\r") == (2, "enter"))


def new_in_the_menu(tmp, notes):
    print("\nNew in the menu")
    say, folder = lambda *a, **k: None, tmp / "chatmenu"
    folder.mkdir()
    book, _ = chat_book(folder)
    config = type("C", (Config,), {"owner_handles": ["viewer1"]})()
    adapter, place = type("A", (), {"config": config, "log": None, "picker": None})(), W10_safety.Place(tmp / "menu5")

    def go(k):
        boss = boss_for(place, book=book)
        boss.config = config
        return colors.strip(M0_menu.Menu(adapter, k, say, boss, place, k.browse).run(""))
    k = Keys("Learn", "My chat messages", "Only my chats", "No, work alone", "Start")
    out = go(k)
    head = "\n".join(k.seen[4][3])
    check("only your chats: it says how many, and the price before you start", "246 over 3 days" in head and "about $0.1" in head and "goes on the next day" in head and "Files" not in head, head)
    check("...and she learns from them", "3 days" in out and "Your lines" in out, out)
    k = Keys("Learn", "My chat messages", "My chats and files", "Browse", "No, work alone", "Start", lines=[str(notes)])
    out = go(k)
    head = "\n".join(k.seen[5][3])
    check("chats and files together", "Files" in head and "Chat messages" in head and "are in" in k.seen[3][3][0], head)
    print(out) if "-v" in sys.argv else None
    check("the table shows sleeping checks, and why the first topic isn't a tool or that it is", "ASLEEP" in out and ("not a tool yet" in out or "yes" in out), out)
    check("she shows her new insights, and a few lines that she thinks aren't yours", "@winterInsights [" in out and "aren't yours" in out, out)
    k = Keys("Learn", "Same as last time")
    go(k)
    check("the same as last time knows about your chats", any(i.name == "Same as last time" and "your chat messages" in i.info for i in k.seen[1][2]))
    b = L4_bank.Bank(place.db)
    i = b.ideas("new")[0]
    k = Keys("Insights", i["title"], "Its lines", i["title"], "Right")
    go(k)
    check("you can read the real lines of an insight, and say it's right", b.one("SELECT state FROM ideas WHERE id=?", i["id"])["state"] == "right" and json.loads(i["lines"]) and b.one("SELECT text FROM lines WHERE id=?", json.loads(i["lines"])[0])["text"] in k.pages[0], k.pages)
    go(Keys("Insights", i["title"], "Wrong"))
    check("...or wrong", b.one("SELECT state FROM ideas WHERE id=?", i["id"])["state"] == "wrong" and i["text"] not in (place.learned / "insights" / "ALL.txt").read_text())
    k = Keys("Insights", "Thrown out", i["text"], "Bring it back")
    go(k)
    check("thrown out: with the reason, and you can bring it back", "you said it's wrong" in k.seen[2][2][0].info + "".join(x.info for x in k.seen[2][2]) and i["text"] in " ".join((place.learned / "insights" / "ALL.txt").read_text().split()))
    boss = boss_for(place)
    m = M0_menu.Menu(adapter, Keys(), say, boss, place, None)
    check("a price above what's left says how many days", "(3 days" in m._price({"price": 1.2, "new": 5}) and "days" not in m._price({"price": 0.3, "new": 5}), m._price({"price": 1.2, "new": 5}))
    size, M2_screen.look.width = M2_screen.look.width, lambda: 60
    try:
        t = {"title": "A really long name for a topic that would never fit in one small column of a table", "needs": "x", "lines": 5, "trusted": 1, "trial": 2, "asleep": 3, "tool": False}
        d = {"files": 1, "days": 0, "new": 1, "kept": 1, "ai": 0, "asked": 0, "hidden": 0, "topics": [t], "insights": 0, "actions": 0, "thrown": 0, "enough": "", "unread": 0, "voice": True, "aside": [], "left": 0, "slips": [], "all": 0, "less": 0, "home": 0}
        out = colors.strip(m.after(d))
        check("a long topic name is shown in full, and nothing good is just that", " ".join(out.split()).count(t["title"]) == 2 and "Insights: nothing good yet." in out and all(len(x) <= 60 for x in out.split("\n") if x.startswith("  ")), out)
    finally:
        M2_screen.look.width = size


def the_look(tmp):
    print("\nThe look")
    import os as _os
    I = M2_screen.Item
    items = [I("Learn from files", "", "Choose files, and she learns from them. " * 3), I("Topics", "12", "x"), I("A very long name " * 9, "3 open", "y", None, True)]
    size = _os.get_terminal_size
    for wide in (40, 60, 100, 200):
        look_w = M2_screen.look.width
        M2_screen.look.width = lambda: wide
        try:
            for on in range(3):
                rows = [M2_screen.row(i.name, i.right, n == on) for n, i in enumerate(items)]
                f = M2_screen.frame(M2_screen.crumbs(("Files", "Help", "Start"), 1), rows, items[on].info, "Enter open   Esc back", 10)[1].split("\n")
                if on == 0:
                    high = len(f)
                ok = len(f) == high and all(M2_screen.look.size(x) <= wide for x in f)
                if not ok:
                    break
            ends = {M2_screen.look.size(x) for x in rows if colors.strip(x).rstrip().endswith(("12", "open"))}
            check(f"window of {wide}: nothing sticks out, the height stays, and the right side lines up", ok and len(ends) == 1, (ends, [M2_screen.look.size(x) for x in f]))
        finally:
            M2_screen.look.width = look_w
    del size
    t = [colors.strip(x) for x in M2_screen.table(("TOPIC", "LINES"), [("photo", 7), ("a longer one", 120)])]
    check("a table: numbers end in the same place", len({len(x) for x in t}) == 1, t)
    from prompt_toolkit.input import create_pipe_input
    from prompt_toolkit.output import DummyOutput

    def keys(f, *typed):
        with create_pipe_input() as inp:
            for x in typed:
                inp.send_text(x)
            inp.send_text("\x03\x03")
            return f(inp=inp, out=DummyOutput())
    pick = [I("a", value=1), I("b", value=2), I("c", value=3)]
    b = M1_browse.Browser(tmp / "me")
    check("spaces aren't squeezed out", M2_screen.fit("a   b", 9) == "a   b" and M2_screen.cell("    NAME", 12) == "    NAME    " and M2_screen.fit("abcdefghij", 6) == "abc...")
    del b
    check("arrows and Enter", keys(lambda **k: M2_screen.choose(pick, **k), "\x1b[B\x1b[B\r") == (3, "enter") and keys(lambda **k: M2_screen.choose(pick, **k)) == (None, ""))
    check("typing a line", keys(lambda **k: M2_screen.line("x", **k), "hello there\r") == "hello there")
    check("a long page scrolls and closes", keys(lambda **k: M2_screen.page(["line"] * 200, **k), "\x1b[B  \x1b[A") is None)


def browsing(tmp):
    print("\nWalking through your folders")
    home = tmp / "me"
    for f in ("notes/ideas/robot idea.md", "notes/events/van.md", "notes/events/sales.csv", "notes/README.md", "notes old/a.md", "Documents/photo booth/one.txt", "Documents/Two.TXT", "november plans/x.md", "private/diary.md", "notes/My Private/b.md",
              ".hidden/c.md", "todo.txt", "picture.png", "passwords.txt", "node_modules/z.md", "it's odd (1)/q [2].md"):
        (home / f).parent.mkdir(parents=True, exist_ok=True)
        (home / f).write_text("I want this line to be here\n")
    (home / "empty").mkdir()
    (home / "way out").symlink_to("/usr")
    (home / "round").symlink_to(home)
    b = M1_browse.Browser(home)
    names = lambda b: [r.name for r in b.rows if r.kind in ("dir", "file")]
    shut = lambda b: {r.name: r.info for r in b.rows if r.kind == "shut"}
    fits = lambda x, b=b: [m.name for m in b.matches(x)]
    check("it starts at home, and shows folders, then files", b.short(b.cwd) == "~" and names(b)[-1] == "todo.txt" and "Documents" in names(b), names(b))
    check("hidden things and other files aren't there", not any(x in names(b) + list(shut(b)) for x in (".hidden", "picture.png")))
    check("private is there with a lock, and so is what looks like passwords", shut(b)["private"] == "never opened" and "passwords.txt" in shut(b), shut(b))
    check("a shortcut out of your home folder is locked", "home" in shut(b)["way out"])
    go = lambda *x: [b.do(y) for y in x][-1]
    go("cd notes/events")
    check("cd goes in, more folders at once too", b.short(b.cwd) == "~/notes/events" and names(b) == ["sales.csv", "van.md"])
    go("cd ..")
    check("cd .. goes back, and the arrow is where you were", b.short(b.cwd) == "~/notes" and b.rows[b.at].name == "events", b.rows[b.at])
    go("cd")
    check("cd alone goes home", b.cwd == home)
    for x in ("cd private", "cd notes/My Private", "cd ../..", "cd /", "cd /usr", "cd way out", "cd .hidden", "cd nope", "cd todo.txt", "ls private", "pick private", "pick private/diary.md", "pick notes/my private/b.md", "pick passwords.txt", "pick picture.png"):
        go(x)
        check(f"says no: {x}", b.cwd == home and b.note and not b.selected() and "diary" not in b.note, (b.cwd, b.note, b.selected()))
    before = sorted(str(p) for p in home.rglob("*"))
    for x in ("rm todo.txt", "mv todo.txt x", "sudo rm -rf notes", "ls; rm todo.txt", "cd notes && rm README.md", "$(rm todo.txt)", "pick `rm todo.txt`"):
        go("cd"), go(x)
        check(f"does nothing: {x}", b.note and sorted(str(p) for p in home.rglob("*")) == before and not b.selected(), b.note)
    go("cd")
    check("ls of another folder shows its names, and you stay here", (go("ls notes/events"), "van.md" in b.note and b.cwd == home)[1], b.note)

    print("\nAutocomplete")
    check("matches come while you type, the best first", fits("cd no")[:3] == ["notes/", "notes old/", "november plans/"], fits("cd no"))
    m = b.matches("cd no")[0]
    check("the rest of the best one is in grey, and Tab fills it in", (m.grey, m.fill) == ("tes/", "cd notes/"), m)
    check("...and then you see what's in there", fits("cd notes/") == ["events/", "ideas/"], fits("cd notes/"))
    check("big or small letters don't matter", fits("cd doc") == ["Documents/"] and (go("cd documents/PHOTO BOOTH"), b.short(b.cwd))[1] == "~/Documents/photo booth", b.note)
    go("cd ..")
    check("the middle of a name is found too, after names that start with it", fits("cd booth") == ["photo booth/"] and b.matches("cd booth")[0].grey == "")
    go("cd")
    check("cd shows only folders, pick shows files too", "todo.txt" not in fits("cd t") and "todo.txt" in fits("pick t"))
    check("the words complete too", fits("pi") == ["pick", "picked"] and fits("se") == ["select"] and fits("un") == ["unpick"] and b.matches("pi")[0].fill == "pick ")
    check("private is never a match", not any("rivate" in x or "assw" in x for w in ("cd p", "pick p", "ls p", "cd private/", "pick private/d", "cd notes/m", "pick notes/my private/") for x in fits(w)))
    check("nothing from outside your home folder", not fits("cd /us") and not fits("cd ../") and not fits("cd way out/"))
    line, done = b.enter_line("cd no")
    check("Enter takes the best match", b.short(b.cwd) == "~/notes" and line == "" and not done, b.cwd)
    go("cd")
    b.enter_line("cd no", 1, True)
    check("or the one you chose with the arrows", b.short(b.cwd) == "~/notes old", b.cwd)
    go("cd")
    b.enter_line("cd notes")
    check("a whole name is never swapped for a longer one", b.short(b.cwd) == "~/notes")
    b.enter_line("cd ..")
    check("cd .. stays cd ..", b.cwd == home)
    check("half a word with something behind it: she fills it in and waits", b.enter_line("pi") == ("pick ", False))

    print("\nPicking")
    P = lambda *x: {str(home / y) for y in x}
    row = lambda n: next(r for r in b.rows if r.name == n)
    check("Enter on a file with nothing picked: just that one", b.open(row("todo.txt")) is True and b.selected() == P("todo.txt"))
    b.toggle(row("todo.txt"))
    check("Space takes it off again", not b.selected())
    go("pick todo.txt", "cd notes/events", "pick *.csv")
    check("picks stay when you go to another folder", b.selected() == P("todo.txt", "notes/events/sales.csv"), b.selected())
    go("cd ..", "pick all")
    want = P("todo.txt", "notes/events/sales.csv", "notes/events/van.md", "notes/ideas/robot idea.md")
    check("a whole folder, without private and readmes from others", b.selected() == want, b.selected())
    go("unpick events/van.md")
    check("you can take one out of a folder you picked", b.selected() == want - P("notes/events/van.md"), b.selected())
    f = W1_files.look(b.result()[0], b.result()[1], b.result()[2])
    check("the reader gets exactly what you see", {p for p, _, _ in f.files} == b.selected(), f.files)
    go("pick README.md")
    f = W1_files.look(*b.result())
    check("a readme you pick yourself is read", str(home / "notes/README.md") in {p for p, _, _ in f.files} and b.selected() == {p for p, _, _ in f.files})
    go("picked")
    check("picked shows your list", b.view == "picked" and {r.kind for r in b.rows} == {"dir", "file", "back"}, b.rows)
    b.open(row("~/todo.txt"))
    check("...and Enter there takes it off", str(home / "todo.txt") not in b.selected() and b.view == "picked")
    check("unpick only offers what you picked", set(fits("unpick ")) == {"~/notes/", "~/notes/README.md"}, (fits("unpick "), b.files))
    b.up()
    go("unpick all")
    check("unpick all", not b.selected())
    go("cd", "cd notes", "pick here")
    check("nothing right here but a readme: here takes only that", b.selected() == P("notes/README.md"), b.selected())
    go("unpick all", "cd", "find o")
    check("find looks in all folders under this one, never in private, and doesn't go round in circles", b.view == "find" and "Documents/photo booth" in names(b) and len(b.found) < 20 and not any("rivate" in r.name for r in b.found), names(b))
    b.up()
    go("unpick all", "cd notes")
    b.right_here()
    check("h: only the files right here", b.selected() == set() and "no files" not in b.note or b.selected() == P("notes/README.md"), b.selected())
    go("unpick all")
    b.whole()
    check("a: everything here, with subfolders. Again = off", len(b.selected()) == 3 and b.tick(row("events")) == "[x]" and (b.whole(), b.selected())[1] == set(), b.selected())
    go("pick events/van.md")
    check("[-] when only a part of a folder is selected", b.tick(row("events")) == "[-]" and b.tick(row("ideas")) == "[ ]")
    go("unpick all", "select events")
    check("select is the same word as pick", len(b.selected()) == 2)
    go("unpick events/van.md")
    check("...also when you took something out", b.tick(row("events")) == "[-]")
    go("unpick all", "cd")
    odd = home / "it's odd (1)" / "q [2].md"
    go("pick it's odd (1)/q [2].md")
    check("strange names work without quotes", b.selected() == {str(odd)}, b.note)
    go("unpick all", "'" + str(home / "notes old" / "a.md") + "'")
    check("dragging a file into it picks it", b.selected() == P("notes old/a.md"), b.note)
    go("unpick all", "cd empty")
    b.up()
    b.toggle(row("empty"))
    check("an empty folder gets no tick, and it says why", not b.folders and "nothing" in b.note, b.note)
    go("cd empty")
    check("an empty folder is fine", not b.selected() and names(b) == [] and b.do("go") is False and b.note)
    go("cd", "pick notes", "unpick notes/events", "pick notes/events/van.md")
    check("a folder out, and one file of it back in", b.selected() == P("notes/ideas/robot idea.md", "notes/events/van.md") and {p for p, _, _ in W1_files.look(*b.result()).files} == b.selected(), b.selected())
    big = home / "big"
    big.mkdir()
    for i in range(8000):
        (big / f"note number {i}.md").touch()
    t = time.time()
    b.do("cd big")
    first = time.time() - t
    t = time.time()
    for x in ("pick n", "pick no", "pick note number 7", "pick note number 77", "pick 99"):
        b.matches(x)
    each = (time.time() - t) / 5
    check("8,000 files: it opens fast, and every letter is fast", first < 2 and each < 0.1, (round(first, 2), round(each, 3)))

    print("\nWith real keys")
    from prompt_toolkit.input import create_pipe_input
    from prompt_toolkit.output import DummyOutput

    def keys(*typed, start=""):
        with create_pipe_input() as inp:
            for x in typed:
                inp.send_text(x)
            inp.send_text("\x03" * 6)                         # if it isn't closed by now, it closes
            return M1_browse.run(home, start, inp, DummyOutput())
    check("cd no Tab, id Tab, Enter, pick ro Enter, go", keys("cd no\t", "id\t", "\r", "pick ro\r", "go\r") == ([str(home / "notes/ideas/robot idea.md")], False, []))
    check("Tab many times and typing fast breaks nothing", keys("cd no\t\t\t\t", "ev\t\t", "\r", "\x1b[B\x1b[B\x1b[A" * 30, "pick all\r", "go\r")[0] == [str(home / "notes/events")])
    check("only arrows, Space and Enter", keys("\x1b[C", " ", "go\r") is not None)
    check("a selects everything, h only the files here", keys("cd notes/events\r", "a", "go\r")[0] == [str(home / "notes/events")] and keys("h", "go\r")[0] == [str(home / "todo.txt")])
    check("? shows the help, and you come back with your selection", keys("h", "?", "\x03", "go\r") is not None)
    check("/ls notes starts in notes", keys("pick README.md\r", "go\r", start="notes")[0] == [str(home / "notes/README.md")])
    check("Esc closes it, and nothing is picked", keys("\x03") is None and keys("pick todo.txt\r", "\x03") is None)


def in_winter(place):
    print("\nInside Winter")
    from toolbox import K14_learned, box
    from tui.window import commands
    check("/witherstorm and /ls are in the / menu", {"witherstorm", "ls"} <= {c for c, _ in commands()})
    real = storm.Place
    storm.Place = lambda *a: place
    try:
        title = next(t["title"] for t in L4_bank.Bank(place.db).topics() if L4_bank.Bank(place.db).is_tool(t["id"]) or True).lower()
        check("a question about something she learned goes to K14", box.by_rules(f"what should i do about {title}?")[0] is K14_learned)
        for q in ("what should i do about my bicycle chain?", "do you like coffee?", "how many times did i say coffee?", "should i wear a hat"):
            check(f"everything else goes like before: {q}", box.by_rules(q)[0] is not K14_learned)
    finally:
        storm.Place = real
    from only_picks import Generated, OnlyPicks
    try:
        OnlyPicks(Fake()).chat_json([], {"type": "object", "properties": {"title": {"type": "string"}}})
        check("the pickers in Winter's chat still can't write", False)
    except Generated:
        check("the pickers in Winter's chat still can't write", True)
    src = "\n".join(p.read_text(encoding="utf-8") for p in HERE.glob("*.py") if p.name != "test_storm.py")
    check("no code of hers runs something she wrote herself", not re.search(r"\b(?:eval|exec)\(|shell=True|os\.system|pickle", src))
    ignored = (HERE / ".gitignore").read_text().split()
    check("what she learned stays off GitHub", {"what_I_learned/", "storm_data/"} <= set(ignored))


def main():
    server = ThreadingHTTPServer(("127.0.0.1", 0), PretendOllama)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    with tempfile.TemporaryDirectory(prefix="storm-") as t:
        tmp = Path(t).resolve()
        choosing(tmp)
        filtering()
        whose_words(tmp)
        locked(tmp)
        rules(tmp)
        you_optional(tmp)
        voice(tmp)
        stricter(tmp)
        insights(tmp)
        deeper(tmp)
        better_advice(tmp)
        the_battle(tmp)
        copied_pages(tmp)
        from_v15(tmp)
        the_storm(tmp)
        place, notes = whole_run(tmp, server.server_port)
        chats(tmp)
        on_this_pc(tmp)
        storm_rules(tmp)
        filters(tmp)
        v19(tmp)
        the_money(tmp, notes)
        tests_on_the_past(tmp)
        the_menu(tmp, place, notes)
        new_in_the_menu(tmp, notes)
        storm_menu(tmp, server.server_port)
        going_back(tmp, notes)
        browsing(tmp)
        the_look(tmp)
        in_winter(place)
    server.shutdown()
    print(f"\n{'✅' if not FAILED else '❌'} {len(PASSED)} passed" + (f", {len(FAILED)} failed: {FAILED}" if FAILED else ""))
    sys.exit(bool(FAILED))


if __name__ == "__main__":
    main()
