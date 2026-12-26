"""W2 - her own graph, a LadybugDB in storm_data/storm.lbdb. Not Winter's graph_db: that one is never opened here.

  File -HAS-> Line -IN-> Topic      Check -FROM-> Line      Line -PROVES-> Check      Line -AGAINST-> Check

It's made again from storm.db after every run. Rules only, no AI. The storm's tentacles walk through the tunnels in it:

  Line -TUNNEL (near, far or old)-> Line
"""
import json
import shutil
from pathlib import Path

import L4_bank
import W12_tunnels

NAME = "storm.lbdb"
TABLES = ["CREATE NODE TABLE File(id STRING, day STRING, PRIMARY KEY(id))", "CREATE NODE TABLE Line(id INT64, no INT64, text STRING, day STRING, PRIMARY KEY(id))",
          "CREATE NODE TABLE Topic(id INT64, title STRING, PRIMARY KEY(id))", "CREATE NODE TABLE Fact(id INT64, question STRING, status STRING, PRIMARY KEY(id))",
          "CREATE REL TABLE HAS(FROM File TO Line)", "CREATE REL TABLE IN_TOPIC(FROM Line TO Topic)", "CREATE REL TABLE CHECKS(FROM Fact TO Topic)", "CREATE REL TABLE CAME_FROM(FROM Fact TO Line)",
          "CREATE REL TABLE PROVES(FROM Line TO Fact)", "CREATE REL TABLE AGAINST(FROM Line TO Fact)", "CREATE REL TABLE TUNNEL(FROM Line TO Line, kind STRING, strong DOUBLE, why STRING)"]


def build(bank, place):
    """(things, links). The new graph is made next to the last one, and only then takes its place."""
    import ladybug as lb
    new, at = place.mine(place.data / ("new_" + NAME)), place.mine(place.data / NAME)
    _away(new)
    db = lb.Database(str(new))
    c = lb.Connection(db)
    for t in TABLES:
        c.execute(t)
    things = links = 0

    def thing(sql, rows):
        nonlocal things
        for r in rows:
            c.execute(sql, r)
            things += 1

    def link(a, b, name, rows):
        nonlocal links
        for x, y in rows:
            c.execute(f"MATCH (a:{a} {{id: $x}}), (b:{b} {{id: $y}}) CREATE (a)-[:{name}]->(b)", {"x": x, "y": y})
            links += 1
    lines = bank.all("SELECT * FROM lines WHERE state IN ('kept', 'proof', 'saved')")
    topics = [t for t in bank.topics() if t["title"]]
    checks = [k for t in topics for k in bank.checks(t["id"])]
    thing("CREATE (:File {id: $id, day: $day})", [{"id": f, "day": d} for f, d in {r["file"]: r["day"] for r in lines}.items()])
    thing("CREATE (:Line {id: $id, no: $no, text: $text, day: $day})", [{k: r[k] for k in ("id", "no", "text", "day")} for r in lines])
    thing("CREATE (:Topic {id: $id, title: $title})", [{"id": t["id"], "title": t["title"]} for t in topics])
    thing("CREATE (:Fact {id: $id, question: $question, status: $status})", [{"id": k["id"], "question": k["question"], "status": L4_bank.status(k)} for k in checks])
    link("File", "Line", "HAS", [(r["file"], r["id"]) for r in lines])
    link("Line", "Topic", "IN_TOPIC", [(r["id"], r["topic"]) for r in lines if r["topic"] in {t["id"] for t in topics}])
    link("Fact", "Topic", "CHECKS", [(k["id"], k["topic"]) for k in checks])
    link("Fact", "Line", "CAME_FROM", [(k["id"], k["line"]) for k in checks])
    link("Line", "Fact", "PROVES", [(i, k["id"]) for k in checks for i in json.loads(k["proof"])])
    link("Line", "Fact", "AGAINST", [(i, k["id"]) for k in checks for i in json.loads(k["against"])])
    dug = W12_tunnels.dig(bank, W12_tunnels.material(bank))
    if dug:
        import pandas as pd
        tunnels = pd.DataFrame(dug, columns=["from", "to", "kind", "strong", "why"])  # noqa: F841 (COPY reads it by name)
        c.execute("COPY TUNNEL FROM tunnels")
        links += len(dug)
    c.close()
    db.close()
    _away(at)
    for f in place.data.glob("new_" + NAME + "*"):
        f.replace(place.mine(f.with_name(f.name[4:])))
    return things, links


def _away(path):
    """Only ever her own graph, inside storm_data."""
    for f in Path(path).parent.glob(Path(path).name + "*"):
        shutil.rmtree(f) if f.is_dir() else f.unlink()
