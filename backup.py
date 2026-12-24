#!/usr/bin/env python3
"""One zip with everything that isn't on GitHub, so a broken PC doesn't take Winter with it.

  python backup.py                      makes winter_backup_DATE.zip in your home folder
  python backup.py --to FOLDER          ...or in another folder
  python backup.py --look FILE.zip      what's in it, and is the zip healthy?

On a new PC (the zip has the code in it too, so GitHub isn't needed):
  python3 -m zipfile -e winter_backup_DATE.zip ~/winter-assistant
  cd ~/winter-assistant && python3 backup.py --restore && bash setup.sh

IN IT:      Winter's folder, your chat files, her memory, the graph, the cabinet, your corrections, the step log, her diary, her settings.
NOT IN IT:  your keys, your Twitch login, and the words of your notes. Only the file names of your notes are in it, for their addresses.
It only reads. The one thing it writes is the zip. Close Winter first, so nothing changes while it copies.

The zip holds your real chats, also the private columns of the chat file. Never put it on GitHub, and never send it to anyone.
"""
import argparse
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BOX = "from_backup"                                         # in the zip: what came from outside Winter's folder
SKIP_FOLDERS = {"venv", "env", ".venv", ".git", "__pycache__", "notes_db", BOX, "node_modules"}
SKIP_FILES = {"twitch_token.json", "twitch_chatters.json", "notes_vectors.db", "active"}
BOOK = Path("test_stack") / "brain_data" / "addresses.db"
MUST = ["main.py", "config.json", "storage/evidence.lance", str(BOOK)]


def secret(name):
    return name in SKIP_FILES or name == ".env" or name.startswith(".env.") or name.endswith((".pem", ".key"))


def from_winter(root, avoid=None):
    for folder, inside, files in os.walk(root):
        inside[:] = sorted(d for d in inside if d not in SKIP_FOLDERS)
        for f in sorted(files):
            p = Path(folder) / f
            if not secret(f) and not f.endswith(("-wal", "-shm", ".pyc")) and not f.startswith("winter_backup_") and p != avoid and p.is_file() and not p.is_symlink():
                yield p


def config(root):
    try:
        return json.loads((root / "config.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def chat_files(root):
    """The chat files she reads, as the address book knows them."""
    if not (root / BOOK).exists():
        return []
    db = sqlite3.connect(f"file:{root / BOOK}?mode=ro", uri=True)
    try:
        return [Path(p) for p in json.loads((db.execute("SELECT value FROM settings WHERE key='messages'").fetchone() or ["[]"])[0])]
    finally:
        db.close()


def put(z, path, name, temp):
    """A database is copied by SQLite itself, so it's whole, also if something was still being written."""
    if path.suffix == ".db":
        try:
            copy = Path(temp) / "copy.db"
            copy.unlink(missing_ok=True)
            a, b = sqlite3.connect(f"file:{path}?mode=ro", uri=True), sqlite3.connect(copy)
            with b:
                a.backup(b)
            a.close(), b.close()
            z.write(copy, name)
            return
        except sqlite3.Error:
            pass                                             # not SQLite: copied like any other file
    z.write(path, name)


def make(root=ROOT, to=None, cabinet=None):
    """Returns (the zip, what's missing)."""
    to = Path(to or Path.home()).expanduser()
    if not to.is_dir():
        sys.exit(f"🛑 That folder isn't there: {to}")
    out = to / f"winter_backup_{datetime.now():%Y-%m-%d}.zip"
    new = out.with_suffix(".unfinished")                     # yesterday's zip stays whole until this one is done
    cabinet = Path(cabinet or config(root).get("cabinet_path") or "~/localjev/twitch/facts").expanduser()
    missing, where = [m for m in MUST if not (root / m).exists()], {"chats": {}, "cabinet": "", "made": f"{datetime.now():%Y-%m-%d %H:%M}"}
    with tempfile.TemporaryDirectory() as temp, zipfile.ZipFile(new, "w", zipfile.ZIP_DEFLATED, compresslevel=3, strict_timestamps=False) as z:
        for p in from_winter(root, new):
            put(z, p, p.relative_to(root).as_posix(), temp)
        for n, p in enumerate(chat_files(root), 1):
            if p.is_file():
                name = f"{BOX}/chats/{n}_{p.name}"
                z.write(p, name)
                where["chats"][str(p)] = name
            else:
                missing.append(f"your chat file {p}")
        if not where["chats"]:
            missing.append("a chat file")
        if cabinet.is_dir():
            where["cabinet"] = f"{BOX}/cabinet"
            for p in from_winter(cabinet):
                put(z, p, f"{BOX}/cabinet/{p.relative_to(cabinet).as_posix()}", temp)
        else:
            missing.append(f"the cabinet {cabinet}")
        z.writestr(f"{BOX}/where.json", json.dumps(where, indent=1))
        z.writestr(f"{BOX}/.gitignore", "*\n")               # your chats never end up on GitHub by accident
    if zipfile.ZipFile(new).testzip():
        sys.exit("🛑 The zip came out broken. Is the disk full? Nothing old was replaced.")
    new.replace(out)
    return out, missing


def restore(root=ROOT):
    """Puts what came from outside Winter's folder in its place. Never overwrites anything."""
    box = root / BOX
    if not (box / "where.json").exists():
        sys.exit("🛑 There's no from_backup/ folder here. First unpack your backup zip into Winter's folder.")
    where, said = json.loads((box / "where.json").read_text(encoding="utf-8")), []
    if where["chats"] and (root / BOOK).exists():
        db = sqlite3.connect(root / BOOK)
        with db:
            now = {old: old if Path(old).is_file() else str((root / name).resolve()) for old, name in where["chats"].items()}
            for old, new in now.items():
                db.execute("UPDATE files SET path=? WHERE path=?", (new, old))
            listed = json.loads((db.execute("SELECT value FROM settings WHERE key='messages'").fetchone() or ["[]"])[0])
            db.execute("INSERT OR REPLACE INTO settings VALUES('messages', ?)", (json.dumps([now.get(p, p) for p in listed]),))
        db.close()
        said += [f"✅ your chat file: {p}" for p in now.values()]
    if where["cabinet"]:
        to = Path(config(root).get("cabinet_path") or "~/localjev/twitch/facts").expanduser()
        if to.exists():
            said.append(f"✅ the cabinet was there already: {to}")
        else:
            shutil.copytree(root / where["cabinet"], to)
            said.append(f"✅ the cabinet: {to}")
    return said


def look(file):
    with zipfile.ZipFile(file) as z:
        names = z.namelist()
        bad = z.testzip()
        lack = [m for m in MUST if not any(n == m or n.startswith(m + "/") for n in names)]
        chats = [n for n in names if n.startswith(f"{BOX}/chats/")]
        lack += [] if chats else ["a chat file"]
        leak = [n for n in names if secret(n.rsplit("/", 1)[-1])]
    return names, bad, lack, leak


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--to")
    ap.add_argument("--look", metavar="ZIP")
    ap.add_argument("--restore", action="store_true")
    args = ap.parse_args()
    if args.restore:
        print("\n".join(restore()) + "\n\nYour keys and notes weren't in the backup. Key: /picker in Winter. Notes: see CONTEXT.md, part 2.")
        return
    if args.look:
        out, missing = Path(args.look), []
    else:
        print("Making the backup. Close Winter first if she's open. This can take a few minutes...")
        out, missing = make(to=args.to)
    names, bad, lack, leak = look(out)
    print(f"{'🛑' if bad or leak else '✅'} {out}\n   {len(names):,} files, {out.stat().st_size / 1e6:,.0f} MB")
    for m in dict.fromkeys(missing + lack):
        print(f"⚠️  not in it: {m}")
    if bad or leak:
        sys.exit(f"🛑 Don't use this one. Broken: {bad or 'nothing'}. Private keys in it: {', '.join(leak) or 'none'}")
    print("Now copy it to a USB stick or another PC. On the same PC it doesn't help if that PC dies.\nIt has your real chats in it: never put it on GitHub.")


if __name__ == "__main__":
    main()
