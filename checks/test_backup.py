#!/usr/bin/env python
"""Checks backup.py, breaks.py and the papers for the next AI. Only made-up messages.   python checks/test_backup.py"""
import json
import re
import shutil
import sqlite3
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "checks")]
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
