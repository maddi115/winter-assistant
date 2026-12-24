"""Checkup: looks if anything about herself is broken or out of date, and tells you how to fix it. She doesn't fix it herself."""
import re
import shutil

import words
from T3_fact import running

NAME, EVERY = "checkup", 24


def look(world):
    return ["a checkup"]


def do(world, found):
    from jobs import Note
    bad, good = [], []
    right, total, wrong = world.book.verify()
    (good if not wrong else bad).append(f"{right:,} of {total:,} addresses open the right words" + (". Run test_stack/setup_brain.py again" if wrong else ""))
    key = world.wheel.key
    if len(key):
        lost = [e["question"] for e in key.data.values() for addr, said in e["right"]
                if " ".join((world.wheel.sources.line(addr).words or "").split()).lower() != " ".join(said.split()).lower()]
        (bad if lost else good).append(f"{words.count(len(lost), 'correction')} of yours {'points' if len(lost) == 1 else 'point'} to a line that changed" if lost
                                       else f"all {words.count(len(key), 'correction')} of yours still fit")
    for name, (need, _) in running(world.config).items():
        value, _problem = world.wheel.sources.fact("system.txt", name)
        if value and need.lower() not in value.lower():
            bad.append(f"memory/system.txt says {value}, but I really run {need}")
    free = shutil.disk_usage(world.space if world.space.exists() else world.space.parent).free / 1e9
    (bad if free < 10 else good).append(f"{free:.0f} GB free on the disk")
    same = [re.sub(r"\d[\d,]*", "#", x) for x in bad]
    return Note("My checkup: " + ("all good" if not bad else words.count(len(bad), "thing") + " to look at"), [f"⚠️ {x}" for x in bad] + [f"✓ {x}" for x in good], used=same)
