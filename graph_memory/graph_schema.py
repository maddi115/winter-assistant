"""The shape of the graph: node types and link types.

Two kinds of memory, like the brain (idea from Synapse, 2026):
  Message = episodic: exactly what you said, when, where
  Fact / Thing = semantic: what it means, what it's about

Time (idea from Graphiti): old facts are never deleted.
  said_at    when you first said it        (unix seconds, -1 = unknown)
  last_said  when you last said it again
  valid_from when it became true           (= said_at for now)
  valid_to   when it stopped being true    (-1 = still true)

Salience (idea from BMAM): core facts about you score high and are shown first.
"""

NODES = {
    "Me": "id STRING, name STRING, PRIMARY KEY(id)",
    "Channel": "id STRING, PRIMARY KEY(id)",
    "Message": "id INT64, text STRING, channel STRING, said_at INT64, PRIMARY KEY(id)",
    "Fact": ("id INT64, text STRING, source STRING, polarity INT64, past BOOLEAN, "
             "said_at INT64, last_said INT64, valid_from INT64, valid_to INT64, "
             "support INT64, days INT64, stasis DOUBLE, salience DOUBLE, core BOOLEAN, PRIMARY KEY(id)"),
    "Thing": "id STRING, kind STRING, df INT64, PRIMARY KEY(id)",
}

RELS = {
    "HAS_FACT": "FROM Me TO Fact",
    "SUPPORTED_BY": "FROM Fact TO Message",          # the proof
    "IN_CHANNEL": "FROM Message TO Channel",
    "ABOUT": "FROM Fact TO Thing, weight DOUBLE",     # weight = how rare the word is
    "RELATED": "FROM Thing TO Thing, weight DOUBLE",  # said together this many times
    "REPLACES": "FROM Fact TO Fact, reason STRING",   # newer -> older
    "CONTRADICTS": "FROM Fact TO Fact, reason STRING",
}

# columns per table, in order (used when writing with COPY)
COLUMNS = {name: [part.strip().split()[0] for part in spec.split(",") if "PRIMARY KEY" not in part]
           for name, spec in NODES.items()}
REL_COLUMNS = {name: [part.strip().split()[0] for part in spec.split(",")[1:]] if "," in spec else []
               for name, spec in RELS.items()}
