"""The shape of the graph: node types and link types.

Episodes (what happened, like the brain's episodic memory):
  Message   one chat line: yours or a viewer's, with time + channel
  Session   a stretch of chat in one channel with no gap over graph_session_gap_min
  Person    a viewer (author of messages near yours)

Semantic memory (what it means):
  Fact      something you said about yourself, linked to every message that said it
            slot/value: "my camera is the a7iv" -> slot camera, value a7iv
            lasting:    a statement/habit (False = a moment: "im eating right now")
  Thing     a word facts and messages are about (camera, valorant, coliseum)

Nothing is ever judged "no longer true". Links only LABEL evidence:
  SAID_LATER        newer fact -> older fact, same slot or same thing with a change word
  OPPOSITE_FEELING  "i love X" vs "i hate X"
  REL               typed link between things, proven by a fact: shot_with / from / used_for / at
  REPLIED_TO        your message -> the viewer message right before it that you answered
"""

NODES = {
    "Me": "id STRING, name STRING, PRIMARY KEY(id)",
    "Person": "id STRING, messages INT64, PRIMARY KEY(id)",
    "Session": "id STRING, channel STRING, started INT64, ended INT64, yours INT64, viewers INT64, PRIMARY KEY(id)",
    "Message": "id INT64, text STRING, author STRING, is_owner BOOLEAN, channel STRING, said_at INT64, PRIMARY KEY(id)",
    "Fact": ("id INT64, text STRING, source STRING, slot STRING, value STRING, slot_kind STRING, "
             "lasting BOOLEAN, polarity INT64, past BOOLEAN, said_at INT64, last_said INT64, "
             "support INT64, days INT64, stasis DOUBLE, salience DOUBLE, core BOOLEAN, habit BOOLEAN, "
             "reaction BOOLEAN, PRIMARY KEY(id)"),
    "Thing": "id STRING, kind STRING, df INT64, PRIMARY KEY(id)",
}

RELS = {
    "HAS_FACT": "FROM Me TO Fact",
    "SUPPORTED_BY": "FROM Fact TO Message",            # the proof
    "IN_SESSION": "FROM Message TO Session",
    "SAID_BY": "FROM Message TO Person",               # viewer messages only
    "MENTIONS": "FROM Message TO Thing",
    "REPLIED_TO": "FROM Message TO Message, secs INT64",
    "ABOUT": "FROM Fact TO Thing, weight DOUBLE",       # weight = how rare the word is
    "RELATED": "FROM Thing TO Thing, weight DOUBLE",    # said together this many times
    "REL": "FROM Thing TO Thing, kind STRING, fact INT64, said_at INT64",
    "SAID_LATER": "FROM Fact TO Fact, reason STRING",
    "OPPOSITE_FEELING": "FROM Fact TO Fact, reason STRING",
}

# columns per table, in order (used when writing with COPY)
COLUMNS = {name: [part.strip().split()[0] for part in spec.split(",") if "PRIMARY KEY" not in part]
           for name, spec in NODES.items()}
REL_COLUMNS = {name: [part.strip().split()[0] for part in spec.split(",")[1:]] if "," in spec else []
               for name, spec in RELS.items()}
