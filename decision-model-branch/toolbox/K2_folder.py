"""K2 - what's in Winter's folder. Only names, only inside winter-assistant, nothing is opened."""
import re
from pathlib import Path

ADDRESS, NEEDS = "K2", False
SAYS = "the folders and files of this project (winter-assistant)"

SKIP = {"venv", "env", "__pycache__", "node_modules", "answer_key", "brain_data", "trails", "her_space", "site-packages"}
WHAT = r"(?:directory|directories|folders?|file tree|project structure|file structure|project files|repo|codebase)"
ASK = re.compile(rf"\b(?:what|whats|show|list|see|print|how)\b.*\b{WHAT}\b|^(?:{WHAT}|ls|tree)$")
INSIDE = re.compile(r"\b(?:what is|whats|what's|what’s|what files are|show me what is|list|show me|show)\b.*?\b(?:in|inside|of)\b (?:the |our |your |my )?(?P<name>[\w. /-]+?)(?: folder| directory)?$")
FOLDERS, MOST = 30, 14


def match(q, text, before):
    if re.search(r"\b(?:did|happened|lost|was|were)\b", q):
        return None
    m = INSIDE.search(" ".join(text.lower().rstrip("?!. ").split()))
    if m and find(m["name"]):
        return m["name"].strip()
    return "" if ASK.search(q) else None


def find(name, root=None):
    """A real folder with this name inside the project, or None. Never anything outside it."""
    from paths import ROOT
    root = Path(root or ROOT).resolve()
    want = re.sub(r"[\s_-]+", "-", name.strip().lower().strip("/"))
    if not want:
        return None
    for p in sorted(folders(root, 2)):
        if re.sub(r"[\s_-]+", "-", p.name.lower()) == want or re.sub(r"[\s_-]+", "-", str(p.relative_to(root)).lower()) == want:
            return p
    return None


def folders(root, deep):
    out = []
    for p in root.iterdir():
        if p.is_dir() and not p.is_symlink() and not p.name.startswith(".") and p.name not in SKIP:
            out.append(p)
            if deep > 1:
                out += folders(p, deep - 1)
    return out


def inside(p):
    """How many files are in it, without counting hidden ones."""
    return sum(1 for x in p.iterdir() if not x.name.startswith(".") and x.name != "__pycache__")


def run(kit, about):
    from toolbox.box import Out
    root = Path(kit.root).resolve()
    top = find(about, root) if about else root
    if top is None:
        return Out((f'There\'s no folder called "{about}" in here.',), source="the real folder, right now")
    here = sorted((p for p in top.iterdir() if not p.name.startswith(".") and p.name not in SKIP),
                  key=lambda p: (p.is_file(), p.name.lower()))
    dirs, files = [p for p in here if p.is_dir()], [p for p in here if p.is_file()]
    lines = [f"{top.name}/"]
    for p in dirs[:FOLDERS]:
        lines.append(f"├── {p.name}/  ({inside(p)} inside)")
    if len(dirs) > FOLDERS:
        lines.append(f"├── ... and {len(dirs) - FOLDERS} more folders")
    for p in files[:MOST]:
        lines.append(f"├── {p.name}")
    if len(files) > MOST:
        lines.append(f"├── ... and {len(files) - MOST} more files")
    if not here:
        lines.append("(empty)")
    lines[-1] = lines[-1].replace("├", "└")
    return Out(tuple(lines), source=f"the real folder, right now ({len(dirs)} folders, {len(files)} files)")
