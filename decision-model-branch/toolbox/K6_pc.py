"""K6 - how the PC is doing: graphics card, memory, disk. Measured right now."""
import re
import shutil
import subprocess
from pathlib import Path

ADDRESS, NEEDS = "K6", False
SAYS = "how the computer is doing right now: graphics card, memory, disk space"

THING = re.compile(r"\b(?:gpu|vram|graphics card|disk|hard drive|drive|ssd|ram|pc|computer|storage)\b")
HOW = re.compile(r"\b(?:how (?:much|full|hot|is|are|busy)|hows|free|left|space|usage|using|temps?|temperature|status|check|running out)\b")
ASK = ["--query-gpu=name,memory.used,memory.total,utilization.gpu,temperature.gpu", "--format=csv,noheader,nounits"]


def match(q, text, before):
    if re.search(r"\b(?:did|happened|was|were|bought|buy|want|like|think|feel)\b", q):
        return None
    room = re.search(r"\bhow much (?:free )?(?:space|room|storage)\b.*\b(?:left|free|have|got)\b", q)
    return "" if room or THING.search(q) and HOW.search(q) else None


def smi():
    return shutil.which("nvidia-smi") or next((p for p in ("/usr/lib/wsl/lib/nvidia-smi", "/usr/bin/nvidia-smi") if Path(p).exists()), None)


def gpu():
    """{"name", "used", "total" (MB), "busy" (%), "hot" (°C)} or None"""
    exe = smi()
    if not exe:
        return None
    try:
        out = subprocess.run([exe, *ASK], capture_output=True, text=True, timeout=15).stdout.strip().splitlines()[0]
        name, *n = [x.strip() for x in out.split(",")]
        used, total, busy, hot = (int(float(x)) for x in n)
        return {"name": name, "used": used, "total": total, "busy": busy, "hot": hot}
    except Exception:
        return None


def run(kit, about):
    from toolbox.box import Out
    bar = lambda used, total: "█" * round(12 * used / total) + "░" * (12 - round(12 * used / total))
    lines, g = [], gpu()
    if g:
        lines.append(f"Graphics card  {bar(g['used'], g['total'])}  {g['used'] / 1024:.1f} of {g['total'] / 1024:.1f} GB used, {g['busy']}% busy, {g['hot']}°C  ({g['name']})")
    else:
        lines.append("Graphics card  I can't see it from here.")
    try:
        mem = {k: int(v.split()[0]) for k, v in (x.split(":", 1) for x in Path("/proc/meminfo").read_text().splitlines() if ":" in x)}
        total, used = mem["MemTotal"], mem["MemTotal"] - mem["MemAvailable"]
        lines.append(f"Memory         {bar(used, total)}  {used / 1024 ** 2:.1f} of {total / 1024 ** 2:.1f} GB used")
    except (OSError, KeyError, ValueError):
        pass
    d = shutil.disk_usage(kit.root)
    lines.append(f"Disk           {bar(d.used, d.total)}  {d.free / 1e9:.0f} GB free of {d.total / 1e9:.0f} GB")
    return Out(tuple(lines), source="measured right now")
