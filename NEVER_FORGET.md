# NEVER FORGET

The rules Winter is built on. Read this before changing anything.

## In Maddi's words

> stacked source of truth should always be vs stacked source of truth and if the answer doesnt make sense do another
> recursive loop it until the best source of truths with their stacked evidence behind it go head to head VS.
> nothing should be generated if anything the ai should just pick and use the evidence transport model we made and then
> connect the sentences together like 'if's 'ands' like that when referencing the source of truth and tool calling is cool too

## Whose stack is it?

**It's Maddi's stack: vector, gradient, the 60/40 ranker, probability stasis, the cabinet, the graph and the transport model.**
It's the core of Winter. Every answer starts there, and all of its results together are the evidence.
Never call it old. Never leave a part of it out without asking. `how-the-architecture-works.md` shows how it all fits.

## The rules

**1. Truth against truth.**
Never one answer alone. The two best answers go head to head, each with its own stack of evidence behind it.

**2. If it doesn't make sense, loop again.**
Look a new way each time, until one stack clearly wins. If neither wins, show both, or say "not sure". Never guess.

**3. Nothing is generated.**
The AI only picks numbers. Every word on screen is a real message, a real count, or a fixed line written in the code.

**4. The evidence transport model carries the answer.**
It brings the real words from the real file to the screen. The AI never touches them.

**5. Small words connect the truths.**
The real sentences are joined with a word from a short fixed list:

| Word | When |
|---|---|
| **and** | they go the same way |
| **but** | they say the opposite |
| **if you mean** *(date)* | both could be true, at different times |

Never "because" or "so". Those would claim a reason that Maddi never gave.

**6. Tools are sources of truth too.**
If something can be counted or looked up, a tool does it. The AI only picks which tool.

## How the code keeps these rules

| Rule | Where |
|---|---|
| The stack | `decision-model-branch/stack/`: it only calls Maddi's own code in `retrieval/`, `graph_memory/` and `transport/` |
| 1, 2 | `decision-model-branch/S4_bar.py`, `decision-model-branch/engine.py`, `decision-model-branch/picker/P5_both.py` and `decision-model-branch/healing/` |
| 3 | `decision-model-branch/only_picks.py`: if the AI is asked for anything but numbers, the program stops it |
| 4 | `truth-steering-wheel/T1_quote.py` |
| 5 | `decision-model-branch/S6_show.py` |
| 6 | `decision-model-branch/toolbox/` and `truth-steering-wheel/T7_tool.py` |
