"""Graph memory: Winter's 5th result.

Your messages become small dated Facts linked to Things (camera, sushi, coliseum),
with links like REPLACES (you changed your mind) and CONTRADICTS (you said both).
Stored in one LadybugDB file (graph_db/winter.lbdb). No LLM anywhere in here.

  graph_schema.py   node + link types
  graph_store.py    open / write / query the graph file
  graph_extract.py  messages + cabinet -> Facts + Things
  graph_links.py    merge duplicates, REPLACES, CONTRADICTS, support, salience
  graph_router.py   question -> plan (current / history / related)
  graph_walk.py     seeds + spreading activation + hops
  graph_verify.py   checks every hop
  graph_block.py    GraphMemory: the block shown under Winter's answer

Build:  python tools/graph_build.py
"""
