#!/usr/bin/env python
"""Checks backup.py, breaks.py and the papers for the next AI. Only made-up messages.   python checks/test_backup.py"""
import contextlib
import io
import json
import re
import shutil
import sqlite3
import sys
import tempfile
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "checks"), str(ROOT / "decision-model-branch")]
import backup
from breaks import BREAKS

GOOD, BAD = [], []


def check(what, ok, more=""):
    (GOOD if ok else BAD).append(what)
    print(f"  {'✅' if ok else '❌'} {what}" + (f"   -> {str(more)[:400]}" if not ok else ""))


def pc(t, name):
    """A made-up PC with Winter, a chat file and a cabinet."""
    home, root = t / name, t / name / "winter-assistant"
    files = {"main.py": "x", ".env": "KEY=secret1", "decision-model-branch/.env": "KEY=secret2", "archive/twitch-bot/twitch_token.json": "secret3", "venv/big.py": "x", ".git/config": "x",
             "storage/evidence.lance/data.bin": "vectors", "test_stack/brain_data/notes_db/n.lance/a": "my note words", "decision-model-branch/settings.json": "{}", "truth-steering-wheel/answer_key/answers.json": "{}",
             "config.json": json.dumps({"cabinet_path": str(home / "localjev" / "facts")})}
    for f, words in files.items():
        (root / f).parent.mkdir(parents=True, exist_ok=True)
        (root / f).write_text(words)
    (home / "localjev" / "facts").mkdir(parents=True)
    (home / "localjev" / "facts" / "food.json").write_text('["i eat soup"]')
    chat = home / "data" / "chat_messages.csv"
    chat.parent.mkdir()
    chat.write_text("body,time\ni like soup,2025-06-01\n")
    db = sqlite3.connect(root / backup.BOOK)
    db.execute("CREATE TABLE files(no INTEGER PRIMARY KEY, path TEXT UNIQUE, kind TEXT)")
    db.execute("CREATE TABLE settings(key TEXT PRIMARY KEY, value TEXT)")
    db.execute("INSERT INTO files VALUES(1, ?, 'chat')", (str(chat),))
    db.execute("INSERT INTO settings VALUES('messages', ?)", (json.dumps([str(chat)]),))
    db.commit(), db.close()
    return home, root, chat


def main():
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        home, root, chat = pc(t, "old")
        before = {p: p.read_bytes() for p in home.rglob("*") if p.is_file()}
        (t / "usb").mkdir()
        out, missing = backup.make(root, t / "usb")
        z = zipfile.ZipFile(out)
        names, everything = z.namelist(), b"".join(z.read(n) for n in z.namelist())
        check("the backup has your chat file, her memory, the cabinet, your corrections and the code", not missing and {"main.py", "storage/evidence.lance/data.bin", "from_backup/chats/1_chat_messages.csv",
              "from_backup/cabinet/food.json", "truth-steering-wheel/answer_key/answers.json"} <= set(names), (missing, names))
        check("...but no keys, no Twitch login, no words of your notes, no venv", b"secret" not in everything and b"my note words" not in everything and not any(n.startswith(("venv", ".git/")) for n in names), names)
        check("it changes nothing on the PC", before == {p: p.read_bytes() for p in home.rglob("*") if p.is_file()})
        check("--look says it's fine", backup.look(out)[1:] == (None, [], []), backup.look(out)[1:])
        new = t / "new" / "winter-assistant"
        z.extractall(new)
        for f in (home, ):
            shutil.move(f, t / "gone")                       # the old PC is dead
        (new / "config.json").write_text(json.dumps({"cabinet_path": str(t / "new" / "localjev" / "facts")}))
        backup.restore(new)
        db = sqlite3.connect(new / backup.BOOK)
        path = db.execute("SELECT path FROM files WHERE no=1").fetchone()[0]
        listed = json.loads(db.execute("SELECT value FROM settings WHERE key='messages'").fetchone()[0])
        db.close()
        check("on a new PC every address finds your chat file again", listed == [path] and Path(path).read_text().endswith("i like soup,2025-06-01\n") and str(new) in path, (path, listed))
        check("...and the cabinet is back", (t / "new/localjev/facts/food.json").exists())
        check("your chats in from_backup/ can't end up on GitHub", (new / "from_backup/.gitignore").read_text() == "*\n")
        (t / "new/localjev/facts/food.json").write_text("newer")
        backup.restore(new)
        check("restoring twice overwrites nothing", (t / "new/localjev/facts/food.json").read_text() == "newer")
        shutil.rmtree(new / "storage")
        (new / "from_backup" / "chats" / "1_chat_messages.csv").unlink()
        _, missing = backup.make(new, t / "usb")
        check("something is missing: it says what", "storage/evidence.lance" in missing and any("chat file" in m for m in missing), missing)

    import my_pc
    know = {q: right for q, _, right in my_pc.QUIZ}

    class Fake:
        """A pretend Qwen: he thinks this many parts, a bit of time each, and then he answers."""
        def __init__(self, parts): self.parts, self.closed, self.seen = parts, 0, []

        def _options(self, *a): return {}

        def _call(self, **k):
            try:
                for _ in range(self.parts):
                    time.sleep(0.01)
                    yield {"message": {"thinking": "hmm ", "content": ""}}
                yield {"message": {"thinking": None, "content": "x"}}
            finally:
                self.closed += 1

        def chat_json(self, messages, *a, **k):
            self.seen.append(messages[1]["content"])
            return json.dumps({"pick": sorted(know[messages[1]["content"].split("\n")[0].removeprefix("Question: ")])})
    with contextlib.redirect_stdout(io.StringIO()):
        forever, short, none = (my_pc.Thinker(Fake(n), Fake(0), 0.05) for n in (10 ** 6, 2, 0))
        t = time.time()
        scores = [my_pc.quiz(x, "x")[0] for x in (forever, short, none)]
        took = time.time() - t
    check("he thinks forever: he's cut off, Ollama stops too, and he still picks", scores[0] == 12 and forever.cut == 12 and forever.thinks.closed == 12 and took < 5, (scores, forever.cut, took))
    check("...with what he thought so far", all("hmm hmm" in x and "Decide now" in x for x in forever.quick.seen))
    check("done early: nobody waits. And it sees if he didn't think at all", (short.cut, short.thought, none.thought) == (0, 12, 0), (short.cut, short.thought, none.thought))
    picks = [set(r) for _, _, r in my_pc.QUIZ]
    seen = my_pc.show({"thinking off": picks, "thinking on": [{3}, None] + picks[2:]})
    check("you see every question, and what he picked when it was wrong", seen.count("✅") == 10 and seen.count("❌") == 2 and "off picked" not in seen
          and 'thinking on picked: "the soda machine is broken again"' in seen and "thinking on picked: no answer" in seen and "<- right" in seen, seen)
    check("its right answers are on their lists", all(r <= set(range(1, len(x) + 1)) for _, x, r in my_pc.QUIZ))

    import room

    class Ollama:
        def __init__(self, on): self.on, self.off = list(on), []

        def ps(self): return {"models": [{"model": x} for x in self.on]}

        def stop(self, name): self.on.remove(name), self.off.append(name)
    full = Ollama(["qwen3.5:9b", "someone-elses:7b"])
    empty = lambda o: (lambda: 0.9e9 if "qwen3.5:9b" in o.on else 7e9)
    check("Qwen fills the card: he's taken off before Winter starts, and nobody else", room.make({"qwen3.5:9b", ""}, full, empty(full), stop=full.stop) and full.off == ["qwen3.5:9b"] and full.on == ["someone-elses:7b"], full.off)
    fine, other = Ollama(["qwen3.5:9b"]), Ollama(["someone-elses:7b"])
    check("...there's room, there's no card, or it isn't him: nothing happens", not room.make({"qwen3.5:9b"}, fine, lambda: 4e9, stop=fine.stop) and not room.make({"qwen3.5:9b"}, fine, lambda: None, stop=fine.stop)
          and not room.make({"qwen3.5:9b"}, other, lambda: 1e9, stop=other.stop) and not fine.off + other.off)
    check("...and no Ollama is no crash", room.make({"x"}, object(), lambda: 0) is False)
    text = (ROOT / "decision-model-branch/start.py").read_text(encoding="utf-8")
    check("...and it happens before anything is loaded", 0 < text.find("room.make(") < text.find("winter.main()"))

    gone = [b[0] for b in BREAKS if b[3] not in (ROOT / b[1]).read_text(encoding="utf-8")]
    check("every line in breaks.py is still in the code", not gone, gone)
    text = (ROOT / "CONTEXT.md").read_text(encoding="utf-8")
    named = set(re.findall(r"`((?:[\w.-]+/)*[\w.-]+\.(?:py|md|txt|sh))`", text)) | set(re.findall(r"(?:python|bash) ((?:[\w.-]+/)*[\w.-]+\.(?:py|sh))", text))
    lost = [n for n in sorted(named) if not (ROOT / n).exists() and n not in ("facts.txt",)]
    check("every file that CONTEXT.md names is really there", named and not lost, lost)
    check("AGENTS.md and CLAUDE.md send an AI to CONTEXT.md", all("CONTEXT.md" in (ROOT / f).read_text(encoding="utf-8") for f in ("AGENTS.md", "CLAUDE.md")))
    need = (ROOT / "requirements.txt").read_text() + (ROOT / "requirements-engine.txt").read_text()
    check("the packages she needs are in the install lists", all(p in need for p in ("prompt_toolkit", "transformers", "lancedb", "ladybug", "ollama", "sentence-transformers", "torch", "requests")))
    print(f"\n{len(GOOD)} passed, {len(BAD)} failed")
    sys.exit(bool(BAD))


if __name__ == "__main__":
    main()
