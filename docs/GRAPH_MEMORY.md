# Graph memory (Winter's 5th result)

Winter's answer stays exactly the same. Under it (after the cabinet block) you get a 🕸️ block
in a blue dither (deep blue → cyan, like the cabinet's red-orange) that **stacks** evidence: every piece is numbered and labelled with how it relates
to the others. Nothing is ever hidden, replaced or deleted. No AI anywhere in the graph.

## Building it (`python tools/graph_build.py`)

1. **Read** the evidence table (yours + everyone's lines) and localjev's cabinet. Read only.
2. **Episodes**
   - every non-private message you sent
   - viewers' messages within `graph_context_sec` of yours (the conversation around you)
   - **Sessions**: a channel's chat split wherever it goes quiet for `graph_session_gap_min`
   - **People**: one per viewer
   - **Replies**: your message right after a viewer's (within `graph_reply_sec`) that asked something,
     said your name, or shares a word with yours → `REPLIED_TO`
3. **Facts**: your lines about yourself (not questions, not private, not pastes, not lines that say
   your own name). The same thing said again = one fact, "said 3x on 2 days".
   - **lasting vs moment**: "im eating right now" is a moment; "i always drink black coffee" / "i love hiking" is lasting
   - **slots** (patterns): "my camera is X", "i switched my camera to X", "i got a new X" (one value at a time,
     ONLY for real slot words: camera, phone, job, car, bike, setup...; "my body is..." never becomes a slot);
     "i play X", "i drink X", "i work at X" (many at once, they just stack)
   - **typed links** (patterns): `shot_with` ("i shot/filmed the game with my a7iv", "took pics of X with Y" -
     never "took a taxi with..."), `from` ("photos from the game"), `used_for`, `at` ("i was at the coliseum",
     "i went to the punk bar" - never "i went to take a nap")
   - **reactions**: "XDDD IM DYING", "EWW WTF" - kept as evidence, never ★ core
4. **Labels between facts** (never verdicts):
   - `SAID_LATER`: same one-value slot with a new value, or a change word ("switched", "anymore", "stopped",
     "these days", "i stopped / stopped using", "i quit / quit drinking", "i used to"... but NOT "now"/"new",
     "a cop stopped me", "got used to", "quit the idea") right next to the same thing between two lasting
     facts. Both facts stay.
   - `OPPOSITE_FEELING`: "i love X" vs "i hate X", only when both lines are mostly about the same things
5. **Save** to `graph_db/winter.lbdb` (one LadybugDB file, rebuildable).

## Asking it (every question)

1. **Seeds**: the question's words that are Things, viewers it names (viewer1), facts that mean the same.
2. **Spread**: spreading activation over every link (facts, things, typed links, messages, people, sessions, replies).
3. **Stack**: your facts that touch the question's words, ranked (habits and repeats up, reactions like
   "XDDD" down); facts joined by "said later" stay together, newest first ("used to / before" questions:
   oldest first). Viewer messages only when the question names a viewer. A channel name in the question
   ("helga", "plax") keeps only facts from that channel's chat.
4. **Hopscotch** (questions with 2+ real words): jump fact → fact on purpose, every jump with a reason
   (said later/earlier, typed link, same session, same specific thing, opposite feeling). Each jump must
   cover new question words (or be a strong link), every jump costs a bit, the best 5 paths are kept each
   step, at most 3 jumps. A "same thing" jump only goes through a question word, or a word said together
   with one 2+ times ("same coffee" for a drink question, never "same white" from "black and white flashes").
   Long rambling lines rank lower and never start a path. The best path is shown first:
   `hop [1] —same session→ [2] · covers break ✓ coffee ✓ fast ✓`
5. **Labels** on each piece: lasting / moment · said 3x on 2 days · camera = a7iv (newest) · said later than [2] ·
   opposite feeling to [3] · shot_with: game → a7iv · answering viewer1 [6] · you replied [2] · same session as [1].
6. **Proof**: every piece has its message (or comes from the cabinet).
7. **Private**: a question about a private topic (config `private_topics`) returns nothing.

`GraphMemory.evidence(question)` returns the same stack as data, for wiring into something later.
It is NOT fed into Winter's answer.

## Files

| File | What it does |
|---|---|
| `graph_memory/graph_schema.py` | node + link types |
| `graph_memory/graph_store.py` | opens / writes / queries the LadybugDB file |
| `graph_memory/graph_extract.py` | episodes, sessions, replies, facts, slots, typed links, moments |
| `graph_memory/graph_links.py` | merge, SAID_LATER, OPPOSITE_FEELING, salience, builds everything |
| `graph_memory/graph_router.py` | question type (only decides the order) |
| `graph_memory/graph_walk.py` | seeds, spreading activation, stacking, labels, channel names |
| `graph_memory/graph_hop.py` | hopscotch: readable fact → fact paths |
| `graph_memory/graph_verify.py` | proof, slot timelines, replies |
| `graph_memory/graph_block.py` | the 🕸️ block (GraphMemory) |
| `tools/graph_build.py` | build / rebuild the graph |
| `tools/graph_inspect.py` | look inside: a word, --stats, --changes, --slots, --links, --viewer NAME |
| `tools/graph_compare.py` | all results side by side + a table |
| `tests/test_graph_memory.py` | offline tests |
| `tests/graph_questions.txt` | test questions (replace with ones from your real chats) |

## Settings (config.json)

| Key | Default | Meaning |
|---|---|---|
| `graph_path` | `graph_db/winter.lbdb` | the graph file (gitignored, rebuildable) |
| `graph_stack` | 6 | how many pieces the block stacks (+ linked ones kept next to them) |
| `graph_match_min` | 0.6 | meaning match needed when the question's words aren't in the graph |
| `graph_later_sim` | 0.50 | how similar two facts must be for a change-word SAID_LATER label |
| `graph_merge_sim` | 0.92 | near-duplicates above this merge into one fact |
| `graph_core_min` | 0.7 | salience needed for ★ core |
| `graph_session_gap_min` | 30 | quiet this many minutes = new session |
| `graph_context_sec` | 300 | viewers' lines kept within this many seconds of yours |
| `graph_reply_sec` | 180 | your line within this many seconds after a viewer's = a reply |

## Rebuild after importing new chats

```
python tools/graph_build.py
```

## Ideas borrowed

- Synapse (2026): episodic Messages vs semantic Facts, spreading activation
- Graphiti / Zep: never delete old facts, keep the timeline
- BMAM (2026): salience protects core identity facts
- HippoRAG: personalized PageRank for multi-hop
- beam search over a graph (hopscotch): explicit paths instead of only spreading
