"""15 small coding tasks, 3 for each of 5 types.

Every task has TWO sets of checks:
  examples = shown to the model. If they fail, the exact error goes back to it (the potion).
  hidden   = never shown. Code that passes the examples but fails here is a SILENT WRONG.

Never paste these tasks into prompts, templates or training data. Then they stop being a fair test.
"""


def T(id, type, ask, examples, hidden, files=None, version=None):
    """version: change it when the wording changes, so old scores aren't compared with new ones."""
    return {"id": id, "type": type, "ask": ask, "version": version, "files": files or {"solution.py": ""},
            "examples": examples.strip(), "hidden": hidden.strip()}


TASKS = [
    # ---------- write: make a new function ----------
    T("write_slug", "write",
      "Write slug(text). Lowercase it, turn every run of characters that are not a-z or 0-9 into ONE dash, "
      "and leave no dash at the start or end.",
      """
from solution import slug
assert slug("Hello World") == "hello-world"
assert slug("a  b") == "a-b"
""", """
from solution import slug
assert slug("  Hi!! There?? ") == "hi-there"
assert slug("---") == ""
assert slug("") == ""
assert slug("Track 01: Go") == "track-01-go"
"""),
    T("write_duration", "write",
      "Write seconds(text). It reads times like '1h30m', '45s' or '2m 5s' and returns the total seconds as an int. "
      "Units are h, m and s, in any case. Raise ValueError if the text is empty, is only spaces, or has anything else in it.",
      """
from solution import seconds
assert seconds("1h30m") == 5400
assert seconds("45s") == 45
""", """
from solution import seconds
assert seconds("2m 5s") == 125
assert seconds("1H") == 3600
for bad in ("", "   ", "abc", "5", "5x", "1h junk"):
    try:
        seconds(bad)
    except ValueError:
        continue
    raise AssertionError(f"seconds({bad!r}) should raise ValueError")
""", version="v2"),
    T("write_top_words", "write",
      "Write top_words(text, n). Return a list of (word, count) for the n most common words, ignoring case. "
      "A word is a run of letters a-z. Most common first. Ties go in alphabetical order.",
      """
from solution import top_words
assert top_words("cat dog cat", 1) == [("cat", 2)]
""", """
from solution import top_words
assert top_words("b a b a c", 2) == [("a", 2), ("b", 2)]
assert top_words("Zed zed, apple!", 5) == [("zed", 2), ("apple", 1)]
assert top_words("", 3) == []
assert top_words("a b", 0) == []
"""),

    # ---------- fix: find the bug ----------
    T("fix_pages", "fix",
      "pages(items, size) should split a list into pages, but the last items go missing. Fix it.",
      """
from solution import pages
assert pages([1, 2, 3, 4, 5], 2) == [[1, 2], [3, 4], [5]]
""", """
from solution import pages
assert pages([1, 2, 3, 4], 2) == [[1, 2], [3, 4]]
assert pages([], 3) == []
assert pages([1], 5) == [[1]]
""", {"solution.py": '''def pages(items, size):
    out = []
    for i in range(len(items) // size):
        out.append(items[i * size:(i + 1) * size])
    return out
'''}),
    T("fix_shared_list", "fix",
      "Tags from one call show up in the next call. Fix add_tag so every call without a list starts fresh. "
      "It must also leave a list that is passed in unchanged.",
      """
from solution import add_tag
assert add_tag("a") == ["a"]
assert add_tag("b") == ["b"]
""", """
from solution import add_tag
mine = ["x"]
assert add_tag("y", mine) == ["x", "y"]
assert mine == ["x"], "the list passed in was changed"
empty = []
assert add_tag("z", empty) == ["z"]
assert empty == [], "the empty list passed in was changed"
""", {"solution.py": '''def add_tag(tag, tags=[]):
    tags.append(tag)
    return tags
'''}),
    T("fix_newest", "fix",
      "newest(messages) should return the text of the message with the latest date. Dates look like '9/5/2026' "
      "(month/day/year). It picks the wrong one. Fix it. Return None for an empty list.",
      """
from solution import newest
assert newest([{"date": "9/5/2026", "text": "old"}, {"date": "10/1/2026", "text": "new"}]) == "new"
""", """
from solution import newest
assert newest([{"date": "12/31/2025", "text": "old"}, {"date": "1/2/2026", "text": "new"}]) == "new"
assert newest([{"date": "3/9/2026", "text": "old"}, {"date": "3/10/2026", "text": "new"}]) == "new"
assert newest([]) is None
""", {"solution.py": '''def newest(messages):
    return max(messages, key=lambda m: m["date"])["text"]
'''}),

    # ---------- edit: change one thing, leave the rest alone ----------
    T("edit_discount", "edit",
      "Change ONLY total(): add an optional percent discount, total(prices, discount=0). total([10, 10], 50) is 10. "
      "Keep every other function exactly as it is. Return the whole file.",
      """
from solution import total
assert total([10, 10]) == 20
assert total([10, 10], 50) == 10
""", """
import ast
from solution import total, average, label
assert total([], 10) == 0
assert abs(total([20], discount=25) - 15) < 1e-9
src = {n.name: ast.dump(n) for n in ast.parse(open("solution.py", encoding="utf-8").read()).body
       if isinstance(n, ast.FunctionDef)}
old = {n.name: ast.dump(n) for n in ast.parse(ORIGINAL["solution.py"]).body if isinstance(n, ast.FunctionDef)}
for name in ("average", "label"):
    assert src.get(name) == old[name], f"{name}() was changed"
""", {"solution.py": '''def total(prices):
    return sum(prices)


def average(prices):
    return sum(prices) / len(prices) if prices else 0


def label(price):
    return "$" + format(price, ".2f")
'''}),
    T("edit_mute", "edit",
      "Add a mute(name) method to Chat. After it, say() from that name is ignored, in any upper or lower case. "
      "Old messages stay. Do not change how say() works for everyone else. Return the whole file.",
      """
from solution import Chat
c = Chat()
c.mute("viewer1")
c.say("viewer1", "hi")
c.say("viewer2", "yo")
assert c.lines == ["viewer2: yo"]
""", """
from solution import Chat
c = Chat()
c.say("Viewer1", "first")
c.mute("VIEWER1")
c.say("viewer1", "second")
c.say("viewer10", "ok")
assert c.lines == ["Viewer1: first", "viewer10: ok"]
assert c.count() == 2
assert Chat().lines == [], "chats share data"
d = Chat()
d.say("viewer1", "hi")
assert d.lines == ["viewer1: hi"], "mutes leak into other chats"
""", {"solution.py": '''class Chat:
    def __init__(self):
        self.lines = []

    def say(self, name, text):
        self.lines.append(f"{name}: {text}")

    def count(self):
        return len(self.lines)
'''}),
    T("edit_limit", "edit",
      "Add an optional limit to search(notes, word, limit=None). It returns at most that many matches. "
      "limit=0 means zero matches. Keep the matching rule the same. Return the whole file.",
      """
from solution import search
assert search(["cat", "dog", "cats"], "cat") == ["cat", "cats"]
assert search(["cat", "dog", "cats"], "cat", 1) == ["cat"]
""", """
from solution import search
assert search(["cat"], "cat", 0) == []
assert search(["Cat", "CATS"], "cat", limit=5) == ["Cat", "CATS"]
assert search([], "cat", 2) == []
""", {"solution.py": '''def search(notes, word):
    return [n for n in notes if word.lower() in n.lower()]
'''}),

    # ---------- files: more than one file, change the right one ----------
    T("files_tax", "files",
      "The receipt total is wrong because tax is added twice. Fix it. price_with_tax() is used in other places too, "
      "so it must keep working the way it does now.",
      """
from receipt import receipt_total
assert receipt_total([100]) == 110
""", """
from receipt import receipt_total
from prices import price_with_tax
assert price_with_tax(100) == 110, "price_with_tax() was changed"
assert receipt_total([100, 200]) == 330
assert receipt_total([]) == 0
""", {"prices.py": '''def price_with_tax(price):
    return round(price * 1.10, 2)
''', "receipt.py": '''from prices import price_with_tax


def receipt_total(prices):
    total = sum(price_with_tax(p) for p in prices)
    return price_with_tax(total)
'''}),
    T("files_rename", "files",
      "Rename the function load_user to get_user everywhere. Nothing should still be called load_user.",
      """
from app import greet
from users import get_user
assert get_user(1) == "viewer1"
assert greet(1) == "hi viewer1"
""", """
import users
from app import greet, both
assert not hasattr(users, "load_user"), "load_user is still there"
assert greet(9) == "hi nobody"
assert both(1, 2) == ["viewer1", "viewer2"]
for f in ("users.py", "app.py"):
    assert "load_user" not in open(f, encoding="utf-8").read(), f"load_user is still in {f}"
""", {"users.py": '''USERS = {1: "viewer1", 2: "viewer2"}


def load_user(id):
    return USERS.get(id, "nobody")
''', "app.py": '''from users import load_user


def greet(id):
    return "hi " + load_user(id)


def both(a, b):
    return [load_user(a), load_user(b)]
'''}),
    T("files_setting", "files",
      "Add a setting called shout to settings.py, off by default. When it is on, reply() returns the whole "
      "line in capital letters, the name too. reply() must read the setting each time it is called.",
      """
import settings
from bot import reply
assert settings.shout is False
assert reply("yo") == "bot: yo"
""", """
import settings
from bot import reply
settings.shout = True
assert reply("yo") == "BOT: YO", f"with shout on, reply('yo') gave {reply('yo')!r}"
settings.shout = False
assert reply("yo") == "bot: yo"
settings.name = "winter"
assert reply("yo") == "winter: yo"
""", {"settings.py": '''name = "bot"
''', "bot.py": '''import settings


def reply(text):
    return f"{settings.name}: {text}"
'''}, version="v2"),

    # ---------- rules: several rules at once, easy to forget one ----------
    T("rules_password", "rules",
      "Write problems(password). Return a list with these exact words, in this order, for each rule that is broken: "
      "'short' (under 8 characters), 'digit' (no 0-9), 'upper' (no capital letter), 'space' (has a space). "
      "Return [] if it is fine.",
      """
from solution import problems
assert problems("Abcdefg1") == []
assert problems("abc") == ["short", "digit", "upper"]
""", """
from solution import problems
assert problems("") == ["short", "digit", "upper"]
assert problems("A b") == ["short", "digit", "space"]
assert problems("abcdefgh 1") == ["upper", "space"]
assert problems("Abcdefgh") == ["digit"]
"""),
    T("rules_queue", "rules",
      "Write a class Queue. add(name) puts a name at the end and returns True. A name already in line is not added "
      "again and returns False. The line holds at most 3 names, and add returns False when it is full. "
      "next() removes and returns the first name, or None if empty. Someone who left the line can join again.",
      """
from solution import Queue
q = Queue()
assert q.add("viewer1") is True
assert q.add("viewer1") is False
assert q.next() == "viewer1"
assert q.next() is None
""", """
from solution import Queue
q = Queue()
assert [q.add(n) for n in ("a", "b", "c", "d")] == [True, True, True, False]
assert q.next() == "a"
assert q.add("d") is True
assert q.add("a") is False
assert [q.next(), q.next(), q.next(), q.next()] == ["b", "c", "d", None]
assert q.add("a") is True
assert Queue().next() is None, "queues share data"
"""),
    T("rules_clean", "rules",
      "Write clean(messages). Each message is a dict with 'name' and 'text'. Return a NEW list of the texts, where: "
      "spaces at both ends are removed, empty texts are dropped, messages from the name 'bot' are dropped, "
      "and a text that is the same as the one kept just before it is dropped. Do not change the input.",
      """
from solution import clean
assert clean([{"name": "viewer1", "text": " hi "}, {"name": "bot", "text": "yo"}]) == ["hi"]
""", """
from solution import clean
def m(name, text):
    return {"name": name, "text": text}
data = [m("a", "hi"), m("bot", "x"), m("b", " hi"), m("a", "   "), m("a", "yo"), m("a", "hi")]
assert clean(data) == ["hi", "yo", "hi"]
assert data[2]["text"] == " hi", "the input was changed"
assert clean([]) == []
"""),
]
