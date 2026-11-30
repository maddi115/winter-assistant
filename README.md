# Winter Assistant - agentWinter

**agentWinter** is Maddi's local AI. It talks **as Maddi**, in first person.
Questions about Maddi are answered with **Maddi's real words** (with citations).
The AI never writes those answers. It only picks numbers.

## What you see on screen

| Color | What it is |
|---|---|
| **green** | your own words: the main answer, `[1] [2] [3]` (see "How a message is answered") |
| **pink** | memory vessels: exact facts from `memory/memory.txt` / `system.txt` |
| **rainbow** | the AI's own words: general chat, or a rare `✨` one-line summary of your quotes |
| **red-orange dither** 🗄️ | cabinet: facts localjev learned from your chats, scored by stasis |
| **blue dither** 🕸️ | graph memory: your exact lines linked by topic, time and session (no AI) |
| 🔍 line | the numbers behind the green answer |
| **neon red dither** | vector search (by meaning), its own top 3 under the 🔍 line |
| **purple gradient** | gradient search (by rare words), its own top 3 under the 🔍 line |
| **light orange dither** | probability stasis gate, the 5 it checked + pass/fail under the 🔍 line |

## The 6 ways Winter finds things

| # | Method | Finds | Shown as |
|---|---|---|---|
| 1 | Memory vessels | exact facts by keyword ("whats your name") | pink |
| 2 | Vector search | your messages by **meaning** (Qwen3 embeddings) | part of green |
| 3 | Gradient search | your messages by **rare words** (from maddis-rag) | part of green |
| 4 | Hybrid RAG | your past **Winter chats** (recent + by meaning) | feeds rainbow chat |
| 5 | Cabinet | localjev's fact drawers (words + meaning) | 🗄️ block |
| 6 | Graph | linked facts (spreading + hopscotch paths) | 🕸️ block |

**Green = 2 + 3, merged, checked by probability stasis, then carried into the answer by the transport model.**
Stasis (from maddis-probability-stasisv2) doesn't search by itself: it reranks the merged list
(0.6 meaning + 0.4 keywords) and gates the top 5 (stability + confidence). Fail → "idk".
`[1] [2] [3]` are the best 1-3 quotes from that ONE merged list, not one per search.

**The transport model** (`transport/`) is what turns those results into the green answer, AI last:
1. **Pack** the top results into numbered "vessels" (your exact text + source + date).
2. **Pick:** a clear winner → the algorithm picks it, no AI (route `algo`).
   A close call → the AI only picks NUMBERS (`[1,3]`), 3 votes, majority wins (route `ai_pick`). Split votes → "idk".
3. **Verdict:** for yes/no questions, rules read your feelings and actions ("I love it" = yes, "ew" = no,
   both = "changed my mind", newest wins). The AI never decides yes or no.
4. **Opener:** a short line picked by those rules ("For sure.", "Nah.", "Here's what I've said:").
5. **Render:** opener + your quotes pasted in exactly, with `[1] twitch · date`, and 🧵 the lines around them.
6. **Check:** anything the AI wrote is checked so it can't invent a like, memory or fact about you.

## How a message is answered

1. **Exact fact?** ("what's your name?") → answered from `memory/memory.txt`. No AI.
2. **About Maddi?** ("do you like burritos?") → the **Evidence-Transport-Model**:
   1. Search your messages twice: by meaning (LanceDB + Qwen3 embeddings) and by rare words (gradient search).
   2. Merge both lists by rank, then rerank (meaning + keywords).
   3. **Stasis gate**: if the results don't agree → "idk" in your voice.
   4. **Clear winner?** → answer with no AI.
   5. **Close call?** → the AI picks numbers (`[1,3]`), 3 times. Majority wins. If the votes split → "idk".
   6. Rules decide yes / no / unclear: feelings ("I love it"), actions ("I fell off my bike"),
      "do you have X" needs "my X", "X or Y?" compares both. Newest message wins if you changed your mind.
   7. Your exact words are pasted in, with citations like `[1] twitch · 2025-06-12`.
   8. **Threads:** the messages right before and after each quote (same channel, within 3 minutes)
      are shown under it, so short quotes like "and my family too" make sense.
3. **Anything else** (small talk, how-to, ideas) → the AI chats normally, as you (rainbow).
   Hybrid RAG gives it memory of your past Winter chats.

Under every answer about you (display only, never saved, never read by the answer):
- the 🔍 line: `embeddings → vector N · gradient N · both N → stasis stability ✓ · confidence ✓ → route`
- what vector, gradient and stasis each found by themselves
- 🗄️ the cabinet block (only when a drawer clearly matches)
- 🕸️ the graph block (see `docs/GRAPH_MEMORY.md`)

## Flow of the green answer

```
question
 → classify (rules: yes/no, list, compare; slang → normal; private? → stop)
 → embed the question (Qwen3, 1024 numbers)                core/embedder.py
 → vector search: top 20 by meaning                        storage/evidence_store.py
 → gradient search: top 20 by rare words                   retrieval/gradient.py
 → merge by rank + rerank 0.6 meaning / 0.4 keywords       retrieval/evidence_search.py
 → filter: only things you said about yourself, about the thing asked
 → probability stasis gate on the top 5 → pass or "idk"    retrieval/stasis.py
 → pick: clear winner = algorithm; close call = AI picks numbers (3 votes)
 → verdict (yes/no questions): rules read the feeling → opener
 → green answer: opener + your exact quotes [1] [2] [3] + 🧵 the lines around them
```

## Quick start

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

ollama pull qwen3.5:4b

# import your messages (only text, author, source and date are kept)
python tools/import_chats.py path/to/chat_messages.csv --source twitch

python main.py
```

First run on a new PC (embedding model not downloaded yet):
`WINTER_ALLOW_DOWNLOAD=1 python main.py`

## Test it

```bash
python tests/test_transport_offline.py        # no Ollama needed
python tools/ask.py "do you like burritos?"   # shows the route + stasis scores
python tools/ask.py --file questions.txt      # your 30-question test
```

`tools/ask.py` prints how each answer was made (`fact`, `algo`, `ai_pick`, `idk_*`, `general`)
and how many needed no AI at all.

```bash
python tools/search_parts.py "do you like coffee?"   # each search part BY ITSELF, step by step
python retrieval/cabinet_system.py "do you like coffee?"   # how every cabinet drawer scored
python tests/test_cabinet_system.py
python tests/test_graph_memory.py

python tools/graph_build.py                          # (re)build the graph after importing chats
python graph_memory/graph_block.py "do you drink coffee?"
python tools/graph_inspect.py --stats                # also: --slots --links --changes, or a word
python tools/graph_compare.py --file tests/graph_questions.txt --no-ai
```

`search_parts.py` shows the raw steps BEFORE Winter's filters, so it lists junk the green answer skips.

## Settings (`config.json`)

| Key | What it does |
|---|---|
| `model_name` | Ollama model (`qwen3.5:4b`; try `qwen3.5:0.8b` or `qwen3:8b`) |
| `transport_mode` | `algo` = no AI, `pick` = AI picks numbers, `write` = AI writes a short line too |
| `votes` | Picker votes on close calls (3; set 1 for strong models) |
| `stability_min`, `confidence_min` | Stasis gate. **Tune these with your 30-question test** |
| `owner_handles` | Your usernames. Only their messages can be spoken as "I" |
| `persona_name`, `agent_label` | Who the AI speaks as, and its honest label |
| `debug` | `true` prints route, stability, confidence and votes after each answer |
| `show_pipeline` | `false` hides the 🔍 line |
| `show_retrieval` | `false` hides what vector / gradient / stasis each found |
| `private_topics` | words never quoted or answered (also kept out of the graph) |
| `cabinet_*` | cabinet path and match thresholds |
| `graph_*` | graph memory settings (see `docs/GRAPH_MEMORY.md`) |

## Folders

```
core/        config, embedder, Ollama client, general chat (persona)
storage/     LanceDB conversations + evidence store (JSONL fallback)
retrieval/   gradient search, stasis gate, evidence search, chat-memory RAG, cabinet (localjev)
transport/   classify, packer, picker, verdict, checker, renderer, templates, engine
graph_memory/ graph memory: extract, links, walk, hopscotch, block (one LadybugDB file in graph_db/)
adapters/    decides who answers each message, and shows the extra blocks
tools/       import_chats.py, ask.py, stress.py, search_parts.py, graph_build/inspect/compare.py
tests/       offline tests (transport, cabinet, graph)
docs/        GRAPH_MEMORY.md (graph in detail); the other docs are older notes
```

Borrowed from Maddi's other repos:
gradient search and the first transport model (maddis-rag);
stasis scoring, the gate thresholds and the 60/40 rerank (maddis-probability-stasisv2);
the cabinet's fact drawers and red-orange dither (localjev).

## License

MIT
