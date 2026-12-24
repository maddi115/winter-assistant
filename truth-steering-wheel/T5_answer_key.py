#!/usr/bin/env python
"""T5 - did you already correct this one? Compares the pick to your own corrections.

  python truth-steering-wheel/T5_answer_key.py               shows every correction
  python truth-steering-wheel/T5_answer_key.py --remove 2    takes number 2 away

You make corrections while chatting: that's wrong / that's right.
They're saved in truth-steering-wheel/answer_key/answers.json, only on this computer.
"""
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
for p in (HERE, HERE.parent):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from marks import CANT, MATCH, NO_MATCH, Mark, Pick
from transport.classify import norm, unslang

FILE = HERE / "answer_key" / "answers.json"
EXTRA = r"(?:lol|lmao|bro|bruh|dude|fr|tbh|ngl|tho|though|then|please|pls|again|or what|or nah)"
FRONT = re.compile(rf"^(?:so|yo|ok|okay|hey|um|and|but|wait|{EXTRA}) ")
BACK = re.compile(rf" {EXTRA}$")
SHORT = {"u": "you", "ur": "your", "r": "are", "whats": "what is", "wheres": "where is", "whos": "who is"}


def same_question(question):
    """'yo what games do u play??' and 'What games do you play' are the same question. Different words are not."""
    q = norm(unslang(question)).replace("?", " ")
    q = " ".join(SHORT.get(w, w) for w in q.split())
    while True:
        new = BACK.sub("", FRONT.sub("", q))
        if new == q or not new:
            return q
        q = new


def one_line(text):
    return " ".join((text or "").split()).lower()


class AnswerKey:
    def __init__(self, path=FILE):
        self.path, self.before = Path(path), []              # before = older versions, for undo
        self.data = {}
        if self.path.exists():
            try:
                self.data = json.loads(self.path.read_text(encoding="utf-8"))
                assert isinstance(self.data, dict) and all({"question", "right", "wrong"} <= set(e) for e in self.data.values())
            except (ValueError, AssertionError, TypeError):
                raise SystemExit(f"🛑 I can't read your corrections: {self.path}\n"
                                 "   I didn't change the file. Rename it to start over, or paste this to Claude.")

    def __len__(self):
        return len(self.data)

    # ---------- reading ----------
    def find(self, question):
        return self.data.get(same_question(question))

    def right(self, question):
        return [Pick(*p) for p in (self.find(question) or {}).get("right", [])]

    def wrong(self, question):
        return [Pick(*p) for p in (self.find(question) or {}).get("wrong", [])]

    # ---------- your corrections ----------
    def mark(self, question, picks, right):
        """Save these picks as right or wrong for this question. The newest correction wins."""
        self.before.append(json.dumps(self.data))
        e = self.data.setdefault(same_question(question), {"question": question, "right": [], "wrong": []})
        mine, other = ("right", "wrong") if right else ("wrong", "right")
        new = {one_line(p.words) for p in picks}
        e[other] = [x for x in e[other] if one_line(x[1]) not in new]
        e[mine] = [x for x in e[mine] if one_line(x[1]) not in new] + [[p.addr, p.words] for p in picks]
        e["when"] = datetime.now().strftime("%Y-%m-%d %H:%M")
        self._save()

    def undo(self):
        """Take back the last correction made since she started. False if there isn't one."""
        if not self.before:
            return False
        self.data = json.loads(self.before.pop())
        self._save()
        return True

    def remove(self, n):
        self.before.append(json.dumps(self.data))
        gone = self.data.pop(list(self.data)[n - 1])
        self._save()
        return gone["question"]

    def _save(self):
        """Written next to the old file first, then swapped, so a crash can't leave half a file."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        new = self.path.with_suffix(".new")
        new.write_text(json.dumps(self.data, indent=1, ensure_ascii=False), encoding="utf-8")
        os.replace(new, self.path)


def check(question, pick, key):
    """The same words count as the same answer, even at another address (you often said a thing twice)."""
    say = lambda result, why="": Mark("T5", "your correction", result, why)
    words = one_line(pick.words)
    right, wrong = key.right(question), key.wrong(question)
    if words in {one_line(p.words) for p in right}:
        return say(MATCH)
    if words in {one_line(p.words) for p in wrong}:
        return say(NO_MATCH, "you said that one is wrong")
    if right:
        return say(NO_MATCH, f"you picked {right[0].addr} for this question")
    return say(CANT, "you haven't corrected this one yet")


def main():
    key, args = AnswerKey(), sys.argv[1:]
    if args[:1] == ["--remove"]:
        if len(args) != 2 or not args[1].isdigit() or not 1 <= int(args[1]) <= len(key):
            sys.exit("Which number? Like:  python truth-steering-wheel/T5_answer_key.py --remove 2")
        print(f"Removed: {key.remove(int(args[1]))}")
        return
    if not len(key):
        print("No corrections yet. While chatting, type:  that's wrong   or   that's right")
        return
    for n, e in enumerate(key.data.values(), 1):
        print(f"\n{n}. {e['question']}   ({e.get('when', '')})")
        for name, icon in (("right", "✅"), ("wrong", "❌")):
            for addr, words in e[name]:
                print(f"   {icon} {addr}  {' '.join(words.split())[:90]}")


if __name__ == "__main__":
    main()
