"""/backup: one zip with everything that isn't on GitHub. Arrows and Enter choose where it goes.

It only looks at the names of your drives and at your Documents, Downloads and Desktop folders. It opens no file in them.
last_backup.json remembers the day and the place. It stays off GitHub.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import backup
from paths import ENGINE
from tui import keys, look

FOOT = "↑↓ move · Enter choose · Esc close"
LAST = ENGINE / "last_backup.json"
ONLINE = re.compile(r"onedrive|dropbox|google ?drive|icloud|my ?drive", re.I)
# For PowerShell: everything on one line and no double quotes, so nothing gets lost on the way from Ubuntu to Windows
UTF8 = "[Console]::OutputEncoding=[Text.Encoding]::UTF8;"
ASK = """$f=[Environment];@{home=$f::GetFolderPath('UserProfile');docs=$f::GetFolderPath('MyDocuments');desk=$f::GetFolderPath('Desktop');sys=$f::GetEnvironmentVariable('SystemDrive');drives=@([IO.DriveInfo]::GetDrives()|Where-Object{$_.IsReady}|ForEach-Object{@{at=$_.Name;name=$_.VolumeLabel;free=$_.AvailableFreeSpace;kind=[string]$_.DriveType}})}|ConvertTo-Json -Compress -Depth 4"""


@dataclass
class Place:
    title: str
    path: str                                                # for Ubuntu, or "" if only Windows can get there
    about: str = ""
    windows: str = ""                                        # like E:\\
    safe: bool = False                                       # not on this PC, so it helps when this PC dies


# ---------------------------------------------------------------- Windows
def powershell(script, wait=25):
    """What Windows says, or "" if there's no Windows here."""
    exe = shutil.which("powershell.exe") or "/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe"
    try:
        r = subprocess.run([exe, "-NoProfile", "-NonInteractive", "-Command", UTF8 + script],
                           stdin=subprocess.DEVNULL, capture_output=True, timeout=wait)
        return r.stdout.decode("utf-8", "replace").strip() if r.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def to_linux(path, mnt="/mnt"):
    """D:\\my stuff -> /mnt/d/my stuff"""
    m = re.fullmatch(r"([A-Za-z]):(?:[\\/]+(.*))?", path.strip().strip("\"'"), re.S)
    return f"{mnt}/{m[1].lower()}/{(m[2] or '').replace(chr(92), '/')}".rstrip("/") if m else ""


def there(path):
    try:
        return bool(path) and Path(path).is_dir() and os.access(path, os.W_OK)
    except OSError:                                          # a stick that was pulled out
        return False


def room(free):
    return f"{free / 1e9:,.0f} GB free" if free >= 1e9 else f"{free / 1e6:,.0f} MB free"


def from_windows(said, mnt="/mnt", mounted=os.path.ismount):
    """[Place] out of what Windows says"""
    try:
        d = json.loads(said)
        drives = d.get("drives") or []
        drives = [drives] if isinstance(drives, dict) else drives
    except (ValueError, AttributeError):
        return []
    out, system = [], (d.get("sys") or "C:").upper()[:2]
    for x in drives:
        at, name = str(x.get("at", "")), str(x.get("name") or "")
        if not re.match(r"[A-Za-z]:", at) or at.upper().startswith(system) or x.get("kind") not in ("Removable", "Fixed", "Network"):
            continue
        here, online = to_linux(at, mnt), bool(ONLINE.search(name))
        stick = x["kind"] == "Removable"
        about = "goes online" if online else "a USB stick or card" if stick else "another drive" if x["kind"] == "Fixed" else "on your network"
        out.append(Place(f"{at[:2]} {name}".strip(), here if mounted(here) and there(here) else "", f"{about}, {room(x.get('free') or 0)}", at, stick and not online))
    home = d.get("home") or ""
    for title, path in (("Documents", d.get("docs")), ("Downloads", home and home + "\\Downloads"), ("Desktop", d.get("desk"))):
        here = to_linux(path or "", mnt)
        if there(here):
            out.append(Place(title, here, "goes online with OneDrive" if ONLINE.search(path) else "on this PC", path))
    return sorted(out, key=lambda p: not p.safe)


def sticks(roots=("/media", "/run/media")):
    """USB sticks on Linux without Windows."""
    out = []
    for r in roots:
        for p in sorted(Path(r).glob("*/*")) if Path(r).is_dir() else []:
            if os.path.ismount(p) and there(p):
                out.append(Place(p.name, str(p), f"a USB stick or drive, {room(shutil.disk_usage(p).free)}", "", True))
    return out


def last(file=None):
    try:
        d = json.loads(Path(file or LAST).read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def places():
    return from_windows(powershell(ASK)) + sticks() + [Place("Ubuntu home folder", str(Path.home()), "on this PC")]


def ago(day):
    try:
        n = (date.today() - date.fromisoformat(day)).days
    except (TypeError, ValueError):
        return ""
    return "today" if n <= 0 else "yesterday" if n == 1 else f"{n} days ago"


# ---------------------------------------------------------------- choosing
def find(text):
    """(the Place you typed, or None, and why not)"""
    text = text.strip().strip("\"'")
    path = to_linux(text) or str(Path(text).expanduser())
    if not Path(path).is_absolute():
        return None, "Type the whole path, like D:\\backups or /home/you/backups."
    if not there(path):
        return None, f"That folder isn't there, or I may not write in it: {text}"
    return Place(text, path, "goes online" if ONLINE.search(path) else ""), ""


def run(menu=None, line=None, say=print, find_all=None, do=None, file=None):
    """The whole menu. Gives what to show at the end, or "" if you closed it."""
    menu, line, file = menu or keys.menu, line or keys.line, Path(file or LAST)
    say(look.under(look.soft("Looking where it can go...")))
    all_, was = list((find_all or places)()), last(file)
    if was.get("to") and was["to"] not in [p.windows or p.path for p in all_] and there(was["to"]):
        all_.insert(0, Place(was["to"], was["to"], "goes online" if ONLINE.search(was["to"]) else "the folder you typed"))
    now = lambda p: "● last time" if was.get("to") == (p.windows or p.path) else ""
    rows = [(p.title, p.about + (", still there if this PC breaks" if p.safe else ""), now(p)) for p in all_] + [("Another folder", "type where", "")]
    when = ago(was.get("day"))
    at = next((n for n, r in enumerate(rows) if r[2]), 0)
    at, _ = menu("Where does the backup go?", f"the last one was {when}" if when else "you have no backup yet", rows, at, FOOT)
    if at is None:
        return ""
    if at < len(all_):
        return to(all_[at], line, say, do, file)
    text = line("Which folder?", "like D:\\backups   Enter = go   Esc = no")
    return typed(text, line, say, do, file) if (text or "").strip() else ""


def typed(text, line=None, say=print, do=None, file=None):
    """/backup D:\\backups"""
    place, why = find(text)
    return to(place, line or keys.line, say, do, file) if place else why


def to(place, line, say, do=None, file=None):
    if place.path and Path(place.path).resolve().is_relative_to(backup.ROOT):
        return "Not in Winter's own folder: your chats could end up on GitHub, and they'd be gone together with her."
    if ONLINE.search(place.about) or "goes online" in place.about:
        yes = line("That folder goes online, and your real chats are in the backup", "type yes to do it anyway   Esc = no") if keys.THERE else ""
        if (yes or "").strip().lower() not in ("yes", "y"):
            return "OK, I didn't make one. A USB stick is the safest place."
    try:
        out, names, size, missing = (do or make)(place, say)
    except KeyboardInterrupt:
        return "Stopped. Nothing was saved, and an older backup is still there."
    except backup.Stopped as e:
        return f"🛑 {e}"
    try:
        Path(file or LAST).write_text(json.dumps({"day": f"{date.today()}", "to": place.windows or place.path}), encoding="utf-8")
    except OSError:
        pass                                                 # the backup is what counts
    lines = [f"✅ Your backup is on {place.title}." if place.safe else f"✅ Your backup is in {place.title}.", look.soft(f"{out}   {names:,} files, {size / 1e6:,.0f} MB")]
    lines += [f"⚠️  not in it: {m}" for m in dict.fromkeys(missing)]
    lines += ["Not in it, on purpose: your keys, your Twitch login and your notes."]
    lines += ["Eject the stick in Windows before you pull it out." if place.windows else "Eject the stick before you pull it out."] if place.safe else \
             ["Copy it to a USB stick too. If this PC dies, this one is gone with it."] if "on this PC" in place.about else []
    return "\n".join(lines + ["Your real chats are in it. Never put it on GitHub."])


# ---------------------------------------------------------------- making it
def make(place, say=print):
    """(where it is, how many files, how big, what's missing)"""
    seen = [-1]

    def far(done, all_):
        n = int(100 * done / all_) if all_ else 100
        if n != seen[0]:
            seen[0] = n
            print("\r" + look.soft(f"  ⎿  Making the backup... {n}%   (Ctrl+C stops it)"), end="", flush=True)
    try:
        if place.path:
            out, missing = backup.make(to=place.path, said=far)
            print("\r\033[2K" + look.soft("  ⎿  Checking it..."), end="", flush=True)
            return (str(out), *checked(out, missing))
        with tempfile.TemporaryDirectory(dir="/var/tmp") as temp:  # a stick Ubuntu can't see: Windows copies it
            out, missing = backup.make(to=temp, said=far)
            print("\r\033[2K" + look.soft("  ⎿  Checking it, and copying it to the stick..."), end="", flush=True)
            back = checked(out, missing)
            return (by_windows(out, place.windows), *back)
    finally:
        print("\r\033[2K", end="", flush=True)


def checked(out, missing):
    names, bad, lack, leak = backup.look(out)
    if bad or leak:
        Path(out).unlink(missing_ok=True)
        raise backup.Stopped("The zip came out broken, so I took it away." if bad else "There was a key in it, so I took it away. Tell Claude.")
    return len(names), out.stat().st_size, missing + lack


def by_windows(file, drive, ask=powershell):
    """Windows copies it to a drive that Ubuntu can't reach, and says what arrived."""
    try:
        source = subprocess.run(["wslpath", "-w", str(file)], capture_output=True, text=True, timeout=10).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        source = ""
    q = lambda x: "'" + str(x).replace("'", "''") + "'"
    target = drive.rstrip("\\/") + "\\" + Path(file).name
    print_ = hashlib.sha256()
    with open(file, "rb") as f:
        while part := f.read(1 << 20):
            print_.update(part)
    new = q(target + ".unfinished")
    gone = f"if(Test-Path -LiteralPath {new}){{Remove-Item -LiteralPath {new}}}"
    try:
        said = ask(f"$ErrorActionPreference='Stop';try{{Copy-Item -LiteralPath {q(source)} -Destination {new};"
                   f"if((Get-FileHash -LiteralPath {new} -Algorithm SHA256).Hash -eq '{print_.hexdigest()}'){{Move-Item -LiteralPath {new} -Destination {q(target)} -Force;'OK'}}"
                   f"else{{{gone};'BAD'}}}}catch{{{gone};'BAD'}}", 3600) if source else ""
    except KeyboardInterrupt:
        ask(gone, 25)                                        # no half copy stays on the stick
        raise
    if not said.endswith("OK"):
        raise backup.Stopped(f"I couldn't copy it to {drive[:2]}. Is the stick still in, and is there room? A FAT32 stick can't hold one file over 4 GB. An older backup there is still OK.")
    return target
