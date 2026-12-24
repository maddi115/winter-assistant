"""R5 - the lines the rules can't judge, on a blind sheet. It doesn't say which version found which line.

Attach results/sheet.txt to your chat with Claude. He reads only those lines, and sends back the right ones, like:  1a 4b 7a
Then:  python truth-test/run.py --marks "1a 4b 7a"

This sheet leaves your PC, so a line from your notes never goes on it. The saved run doesn't hold their words either.
"""
import json
import random
import re
from dataclasses import asdict, replace
from pathlib import Path

import R1_make as make
import R3_score as score
from marks import Pick
import settings
from R2_run import RENAMED, Shown
from toolbox.box import from_message

SHEET, LAST = "sheet.txt", "last_run.json"


def open_lines(o):
    """[(question number, case, [rows])] for every line that was shown first and that no rule can judge for sure"""
    out = []
    for n, c in enumerate(o.cases, 1):
        if c.kind == make.NEVER:
            continue
        shown = [got[c.q] for got in (*o.results.values(), *o.points.values()) if c.q in got]
        rows = {s.first for s in shown if s.first is not None and not isinstance(s.first, Pick)} - c.right       # a Pick is a line from a note
        if c.kind == make.MONTH:                             # another month is surely wrong
            rows &= c.maybe
        if rows:
            rows = sorted(rows)
            random.Random(c.q).shuffle(rows)
            out.append((n, c, rows))
    return out


def tags(o):
    """{"3a": (question, row)}"""
    return {f"{n}{chr(97 + k)}": (c.q, r) for n, c, rows in open_lines(o) for k, r in enumerate(rows[:26])}


def sheet(o):
    out = ["Which lines answer the question about Maddi? The rules couldn't tell, and it doesn't say who found what.",
           "Send back the right ones, like: 1a 4b 7a", ""]
    for n, c, rows in open_lines(o):
        out.append(f"{n}. {c.q}")
        out += [f"   {n}{chr(97 + k)}  {' '.join(o.texts.get(r, '').split())[:260]}" for k, r in enumerate(rows[:26])]
        out.append("")
    return out


def apply(o, text):
    """The same run, with the marks of whoever read the sheet. Lines that weren't marked don't answer the question."""
    known, said = tags(o), set(re.findall(r"\b\d+[a-z]\b", text.lower()))
    strange = sorted(said - set(known))
    if strange:
        raise ValueError(f"These aren't on the sheet: {' '.join(strange)}. Is it the newest sheet?")
    good, read = {}, {q for q, _ in known.values()}
    for tag in said:
        q, row = known[tag]
        good.setdefault(q, set()).add(row)
    # every line of these questions was read now, so what isn't right is wrong
    judged = lambda c: replace(c, right=c.right | good.get(c.q, set()), maybe=frozenset()) if c.q in read else c
    return replace(o, cases=[judged(c) for c in o.cases], pool=[judged(c) for c in o.pool], judged=True)


# ---------- saved, so the marks can come later ----------
def save(o, folder):
    """Of a note only its address is kept, and if it's about the thing you were asked. That's all the score needs."""
    about = {c.q: c.group for c in [*o.pool, *o.cases]}
    place = lambda x, q: [x.addr, from_message(about.get(q, ""), x.words)] if isinstance(x, Pick) else x
    case = lambda c: [c.q, c.kind, c.group, sorted(c.right), None if c.maybe is None else sorted(c.maybe)]
    shown = lambda got: {q: [[place(r, q) for r in s.rows], place(s.first, q), s.asked, s.broke, s.bar, s.sure] for q, s in got.items()}
    Path(folder).mkdir(parents=True, exist_ok=True)
    (Path(folder) / LAST).write_text(json.dumps({
        "cases": [case(c) for c in o.cases], "pool": [case(c) for c in o.pool], "results": {k: shown(v) for k, v in o.results.items()},
        "points": {k: shown(v) for k, v in o.points.items()}, "texts": {str(k): v for k, v in o.texts.items() if not isinstance(k, Pick)}, "learned": list(o.learned),
        "marks": o.marks, "qwen": o.qwen, "broke": list(o.broke), "stopped": o.stopped, "judge": list(o.judge), "where": o.where,
        "parts": {k: shown(v) for k, v in o.parts.items()}, "learned_on": [c.q for c in o.learned_on], "now": asdict(o.now)}), encoding="utf-8")
    (Path(folder) / SHEET).write_text("\n".join(sheet(o)) + "\n", encoding="utf-8")


def load(folder):
    d = json.loads((Path(folder) / LAST).read_text(encoding="utf-8"))
    case = lambda x: make.Case(x[0], x[1], x[2], frozenset(x[3]), None if x[4] is None else frozenset(x[4]))
    about = {x[0]: x[2] for x in d["pool"] + d["cases"]}
    place = lambda x, q: Pick(x[0], about.get(q, "") if x[1] else "") if isinstance(x, list) else x
    shown = lambda got: {q: Shown(tuple(place(r, q) for r in s[0]), place(s[1], q), *s[2:]) for q, s in got.items()}
    pool, on = [case(c) for c in d["pool"]], set(d.get("learned_on") or ())
    return score.Outcome([case(c) for c in d["cases"]], {RENAMED.get(k, k): shown(v) for k, v in d["results"].items()}, {int(k): v for k, v in d["texts"].items()},
                         pool, {k: shown(v) for k, v in d["points"].items()}, tuple(d["learned"]),
                         tuple(tuple(x) for x in d["marks"]), d["qwen"], d["broke"], d["stopped"],
                         tuple(d.get("judge", ())), d.get("where", {}), now=settings.of(d.get("now") or {}),
                         parts={k: shown(v) for k, v in d.get("parts", {}).items()}, learned_on=[c for c in pool if c.q in on])
