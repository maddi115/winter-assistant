"""L3 - homework: questions she failed, tried again when nobody's waiting. Only if something changed since the last try.

What counts as changed: her engine, the switches, your messages, your notes or your corrections. Otherwise it would go wrong the same way.
What she finds isn't proven. She shows it on the morning page and asks: is this right?
"""
import json
from datetime import datetime
from pathlib import Path

import S4_bar
import steplog
from T5_answer_key import same_question
from transport import classify

FILE = "homework.json"
MOST = 15                          # questions in one night


def read(space):
    try:
        d = json.loads((Path(space) / FILE).read_text(encoding="utf-8"))
        return {"tried": dict(d["tried"]), "last": dict(d["last"])}
    except (OSError, ValueError, KeyError, TypeError):
        return {"tried": {}, "last": {}}


def _write(space, d):
    new = Path(space) / (FILE + ".new")
    new.parent.mkdir(parents=True, exist_ok=True)
    new.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    new.replace(Path(space) / FILE)


def due(log, key, version, space, private=lambda q: False):
    """The questions that went wrong and that are worth another try, newest first."""
    out, seen, tried = [], set(), read(space)["tried"]
    for question, passed, you in log.last_tries():
        name = same_question(question)
        if name in seen:
            continue                                         # only how it went the last time
        seen.add(name)
        if passed != steplog.FAIL and you != "wrong":
            continue
        if key.right(question) or tried.get(name, {}).get("version") == version or classify.is_followup(question) or private(question):
            continue
        out.append(question)
    return out[:MOST]


def sure_enough(engine, res):
    """Is this worth your time? A thin best guess isn't."""
    if not res.used_ids or res.route == "private":
        return False
    return not engine.fights or engine.fights[-1].says in (S4_bar.WINS, S4_bar.TIE)


def do(engine, questions, version, space, log, write, tell=lambda n, q: None):
    """Tries them one by one, and saves after each one. write(question, picks, words on screen) puts a find in her diary. Returns how many she found."""
    d = read(space)
    d["last"] = {"time": f"{datetime.now():%Y-%m-%d %H:%M}", "tried": 0, "found": 0}
    for n, q in enumerate(questions, 1):
        tell(n, q)
        res = engine.answer(q)
        found = sure_enough(engine, res)
        picks = [engine.pick(r) for r in res.used_ids] if found else []
        log.version = version
        log.save(q, "maddi", steplog.of_engine(engine.path, engine), "" if found else engine.why or "thin", 0.0, [p.addr for p in picks])
        d["tried"][same_question(q)] = {"question": q, "version": version, "found": found, "time": d["last"]["time"]}
        d["last"]["tried"] += 1
        if found:
            d["last"]["found"] += 1
            write(q, picks, res.text)
        _write(space, d)
    return d["last"]["found"]
