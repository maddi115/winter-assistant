# Graph memory (Winter's 5th result)

Winter's answer stays the same. Under it (after the cabinet block) you get a 🕸️ graph block
in violet → cyan, so you can compare it with the other results.

## How it works, step by step

1. **Read** your messages from the evidence table (and localjev's cabinet drawers). Read only.
2. **Facts**: each thing you said about yourself becomes a Fact. The same thing said again = one fact, `support` goes up.
   Questions, private topics and messages not about you are skipped.
3. **Things**: the words a fact is about (camera, sushi, coliseum). Cabinet drawers become topics.
4. **Links** (rules, no AI):
   - `SUPPORTED_BY` fact → your real message (the proof)
   - `ABOUT` fact → thing
   - `RELATED` thing ↔ thing (said together)
   - `REPLACES` newer fact → older fact, when the newer one says it changed ("switched", "now", "anymore"...)
   - `CONTRADICTS` same thing, opposite feeling, nothing says it changed
5. **Time**: old facts are never deleted. They get `valid_to` = when the new fact was said.
   "i used to..." facts are marked as past.
6. **Salience**: said often + over many days = more central. High salience + still true = ★ core.
7. **Asking**: the router picks a plan (current / history / yes_no / related), spreading activation
   finds the facts that light up, then hops follow REPLACES to the latest (or older) version.
8. **Verify**: every chosen fact is checked: proof? latest? said enough times? any conflict?
9. **Verdict**: ✓ ok · ~ weak · ⚡ conflict · ⌛ past · ✗ idk (with the missing link named).

## Files

| File | What it does |
|---|---|
| `graph_memory/graph_schema.py` | node + link types |
| `graph_memory/graph_store.py` | opens / writes / queries the LadybugDB file |
| `graph_memory/graph_extract.py` | messages + cabinet → facts + things |
| `graph_memory/graph_links.py` | merge, REPLACES, CONTRADICTS, support, salience |
| `graph_memory/graph_router.py` | question → plan |
| `graph_memory/graph_walk.py` | seeds, spreading activation, hops |
| `graph_memory/graph_verify.py` | checks per fact |
| `graph_memory/graph_block.py` | the 🕸️ block (GraphMemory) |
| `tools/graph_build.py` | build / rebuild the graph |
| `tools/graph_inspect.py` | look inside the graph |
| `tools/graph_compare.py` | all results side by side + a table |
| `tests/test_graph_memory.py` | offline tests |
| `tests/graph_questions.txt` | MuSiQue-style test questions |

## Settings (config.json)

| Key | Default | Meaning |
|---|---|---|
| `graph_path` | `graph_db/winter.lbdb` | the graph file (gitignored, rebuildable) |
| `graph_match_min` | 0.6 | meaning match needed when the question's words aren't in the graph |
| `graph_min_support` | 2 | said fewer times → "weak" |
| `graph_max_hops` | 4 | longest path when connecting two things |
| `graph_replace_sim` | 0.50 | how similar a newer fact must be to replace an older one |
| `graph_merge_sim` | 0.92 | near-duplicates above this merge into one fact |
| `graph_core_min` | 0.7 | salience needed for ★ core |

## Rebuild after importing new chats

```
python tools/graph_build.py
```

## Ideas borrowed

- Synapse (2026): episodic Messages vs semantic Facts, spreading activation
- Graphiti / Zep: never delete old facts, keep when they stopped being true
- BMAM (2026): salience protects core identity facts
- HippoRAG: personalized PageRank for multi-hop
