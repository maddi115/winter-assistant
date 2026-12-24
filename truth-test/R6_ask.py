"""R6 - she ran the test by herself, so she asks you before anything is switched on or off.

results/night.json holds what came out. The chat shows it once, and /morning shows it again until you answered.
"""
import json
from dataclasses import asdict, replace
from pathlib import Path

import settings
from settings import Settings

RESULTS = Path(__file__).resolve().parent / "results"
NIGHT, BEFORE = "night.json", "settings_before.json"


def backup(file=None, results=RESULTS):
    """Keep the switches from before, so --undo can put them back."""
    file = file or settings.FILE
    results.mkdir(parents=True, exist_ok=True)
    if not (results / BEFORE).exists():
        (results / BEFORE).write_text(file.read_text(encoding="utf-8") if file.exists() else "", encoding="utf-8")


def _write(d, results):
    results.mkdir(parents=True, exist_ok=True)
    new = results / (NIGHT + ".new")
    new.write_text(json.dumps(d, indent=1), encoding="utf-8")
    new.replace(results / NIGHT)


def leave(new, names, scores, verdict, mark, file=None, results=RESULTS):
    """The test is done. new = the Settings that came out, names = what clearly helped, scores = (new engine right, old Winter right, questions)."""
    file = file or settings.FILE
    now = settings.load(file)
    change = replace(now, bars=()) != replace(new, bars=())
    if not change:                                           # nothing to decide. What a bar meant is only shown, so that's just kept
        backup(file, results)
        settings.save(new, "truth test, by herself", file)
    _write({"mark": mark, "scores": scores, "verdict": verdict, "names": names, "settings": asdict(new), "ask": change, "seen": False}, results)


def read(results=RESULTS):
    try:
        d = json.loads((results / NIGHT).read_text(encoding="utf-8"))
        return d if {"scores", "ask", "settings", "names", "verdict"} <= set(d) else None
    except (OSError, ValueError, TypeError):
        return None


def seen(results=RESULTS):
    d = read(results)
    if d:
        _write(d | {"seen": True}, results)


def question(d):
    return f"{', '.join(d['names'])}: clearly helped. Turn it on?" if d["names"] else "What was switched on before doesn't clearly help anymore. Turn it off?"


def answer(yes, file=None, results=RESULTS):
    """Your yes or no. Returns the new Settings, or None if nothing changed."""
    d, file = read(results), file or settings.FILE
    if not d or not d["ask"]:
        return None
    _write(d | {"ask": False, "seen": True}, results)
    if not yes:
        return None
    s = d["settings"]
    new = Settings(s["rounds"], s["votes"], s["stasis"], tuple(s["learned"]), tuple(tuple(b) for b in s["bars"]))
    backup(file, results)
    settings.save(new, "truth test, and you said yes", file)
    return new
