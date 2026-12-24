#!/usr/bin/env python
"""Put in your MiniMax or Span-02 key. You type it hidden, and it only goes in a file on this PC (.env, not on GitHub).

The easy way is /picker in the chat. This does the same without the chat:

  python decision-model-branch/add_key.py minimax
  python decision-model-branch/add_key.py span
  python decision-model-branch/add_key.py minimax --delete
"""
import argparse
import getpass
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import paths                                                     # noqa: F401  first: it makes everything else findable
import S5_pick
from picker import P1_choose
from picker.P1_choose import Trouble

TEST = ("what did viewer1 buy?", ["i want tacos", "i bought a red lamp yesterday", "nice stream"])       # made up, not yours


def write(name, key, file=None):
    """Adds, changes or removes one line in .env. The rest of that file stays the same. Only you can read it."""
    file, var = file or P1_choose.KEYS, P1_choose.SERVICES[name].KEY
    old = file.read_text(encoding="utf-8").splitlines() if file.exists() else []
    lines = [x for x in old if x.partition("=")[0].strip() != var] + ([f"{var}={key}"] if key else [])
    new = file.with_name(file.name + ".new")
    with os.fdopen(os.open(new, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + ("\n" if lines else ""))
    os.replace(new, file)


def clean(key):
    """The key without spaces around it, or "" if it can't be one."""
    key = key.strip().strip("\"'")
    return key if len(key) >= 16 and key.isascii() and key.isprintable() and " " not in key else ""


def about(s):
    """What goes online, before you say yes."""
    return (f"{s.NAME} will pick which of your lines answers a question.\nIt only gives numbers back, it never writes.\n\n"
            "  Goes online   your message, and the few chat lines to pick from.\n"
            "                @names are swapped. A picked line can go twice, to check it\n" + ("                Also the words of a message that may need a tool\n" if "tool" in s.JOBS else "") +
            "  Never         your notes, private topics, passwords\n"
            f"  At most       ${P1_choose.LIMIT:.2f} a day, then Qwen picks")


def remove(name, keys=None, choice=None):
    write(name, "", keys)
    if P1_choose.chosen(choice) == name:
        P1_choose.choose("", choice)
    return f"The {P1_choose.SERVICES[name].NAME} key is gone from this PC. Qwen picks."


def put_in(name, key, more=None, service=None, keys=None, choice=None):
    """Tries the key with a made-up question. Only if that works, it's saved: (did it work, what to say)"""
    s, key = service or P1_choose.SERVICES[name], clean(key)
    if not key:
        return False, "That doesn't look like a key. Nothing is saved."
    p = P1_choose.Picker(None, name, strict=True, key=key, service=s)
    try:
        what = json.loads(p.chat_json([{"role": "system", "content": "viewer1 wrote these chat lines. Which ones answer the question?\npick: the numbers. Reply ONLY as JSON: {\"pick\": [2]}"},
                                       {"role": "user", "content": f"Question: {TEST[0]}\n\n" + "\n".join(f"[{n}] {x}" for n, x in enumerate(TEST[1], 1))}], S5_pick.SHAPE))["pick"]
    except P1_choose.Unclear:
        return False, f"🛑 {s.NAME} didn't answer with a number. Maybe it's a model that thinks first. Those are slow and cost more, so take one that doesn't. The key isn't saved."
    except Trouble as e:
        return False, f"🛑 {s.NAME}: {e}. The key isn't saved."
    write(name, key, keys)
    P1_choose.choose(name, choice, **({"other": more} if more else {}))
    return True, f"✅ It works: it picked {what} ({'right' if what[:1] == [2] else 'that should be 2, so watch it'}), {p.last['tokens']} tokens, ${p.last['cost']:.6f}."


def main(argv=None, ask=input, hidden=getpass.getpass, keys=None, choice=None, service=None):
    ap = argparse.ArgumentParser(description="Put in a key for the online picker")
    ap.add_argument("name", choices=["minimax", "span"], nargs="?", default="minimax", help="your own service: use /picker in the chat")
    ap.add_argument("--delete", action="store_true", help="remove the key from this PC")
    a = ap.parse_args(argv)
    s = service or P1_choose.SERVICES[a.name]
    if a.delete:
        print(remove(a.name, keys, choice))
        return 0
    print("\n" + about(s) + "\n")
    if ask("Is that OK? yes or no: ").strip().lower() not in ("yes", "y"):
        print("OK, nothing changed.")
        return 1
    key = clean(hidden("Paste the key and press Enter (you won't see it): "))
    if not key:
        print("That doesn't look like a key. Nothing is saved.")
        return 1
    print("Trying it with a made-up question...")
    ok, said = put_in(a.name, key, None, s, keys, choice)
    print(said)
    if ok:
        print(f"From now on {s.NAME} and Qwen both pick, and the evidence bar decides. Change it in the chat: /picker")
    return 0 if ok else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (KeyboardInterrupt, EOFError):
        sys.exit("\nNothing changed.")
