# How the architecture works

*Updated 2026-12-24, v10.1. Read this and [NEVER_FORGET.md](NEVER_FORGET.md) before changing anything.*

## In one minute

1. You ask something.
2. **Your whole stack searches.** Everything it finds goes on one pile.
3. Every part that found a line fills that line's **evidence bar**.
4. **Truth against truth:** the two best answers go head to head.
5. **MiniMax and Qwen both pick** from the pile. They can only give numbers.
6. She **checks her own answer**. Half a sentence, or a line that says nothing, goes out.
7. You see **your own real words**, joined with *and*, *but* or *if you mean*.

Nothing is written by an AI.

## Your stack

This is the core of Winter. All of it is your own code, and all of it is used for every question about you.

| Part | What it does | Your file | Called from |
|---|---|---|---|
| **vector** | finds lines that mean the same | `storage/evidence_store.py` | `stack/E1_search.py` |
| **gradient** | finds lines from the rarest word | `retrieval/gradient.py` | `stack/E1_search.py` |
| **60/40** | ranks both together: 60% meaning, 40% words | `retrieval/evidence_search.py` | `stack/E1_search.py` |
| **stasis** | do the best 5 agree with each other? | `retrieval/stasis.py` | `stack/E4_stasis.py` |
| **PageRank** | follows links in your graph | `graph_memory/graph_walk.py` | `stack/E2_graph.py` |
| **Hopscotch** | jumps from fact to fact | `graph_memory/graph_hop.py` | `stack/E2_graph.py` |
| **cabinet** | localjev's fact drawers: "games" leads to "valorant" | `retrieval/cabinet_system.py` | `stack/E3_cabinet.py` |
| **transport model** | brings your real words to the screen | `transport/` | `engine.py`, `S6_show.py` |
| **vessels** | exact facts, like your name | `memory/` | `S1_route.py` |

`stack/` is short for `decision-model-branch/stack/`. It only calls your code, it never changes it.

**One thing stays out on purpose:** your past chats with Winter. They hold her own answers, so she'd be quoting herself.

## The path of a question

```
 "so what do you think about coffee lol"
        │
   S0   what's the question in it? "what do you think about coffee"
   S1   what kind of message is this?
        │
        │   YOUR STACK
   E1   vector + gradient → 60/40 ─┐
   E2   PageRank + Hopscotch ──────┤
   E3   cabinet ───────────────────┼──→ E6  ONE PILE, each line with its evidence bar
   E4   stasis: do they agree? ────┤
   E5   is it about you? ──────────┘
        │
   S3   the small reading model reads the best ones, 6 stay
        │
   S4   TRUTH AGAINST TRUTH
        │      A ████████░░  "i drink black coffee every day"
        │      B █████░░░░░  "im drinking coffee right now"
        │
        ├── it's close? look again in a new way (3 rounds at most)
        │
   S5   MiniMax and Qwen pick a number from the same pile
   P5   the same line = the answer · different lines = the bar decides
        │
   H4   is it a good answer? half a sentence, or it says nothing → out, and the rest fights again
   H1   cut off? what you typed right after it is put behind it
        │
   T0   the steering wheel: is it really in your file, from the right time, and not private?
        │
   S6   your real words, joined with: and · but · if you mean (date)
```

Type `/details` after an answer to see all of this, with what every part of your stack found by itself.

## How she reads what you type

Nobody types like a form. `S0_question.py` finds the real question first. Rules only, no AI.

| You type | She reads |
|---|---|
| so do you like soda or something lol | do you like soda |
| thoughts on soda | what do you think about soda |
| fav drink | what is your favorite drink |
| soda vs tea | soda or tea? |
| what about tea *(right after "do you like soda")* | do you like tea |

- Is there no question in it? Then not one letter changes.
- What you typed is what gets saved. How she read it is in `/details`.
- "What about..." goes on with your last question, if that was at most 3 messages ago.

## The evidence bar

It goes from 0 to 10. The code is in `stack/E6_pile.py`.

| Points | For |
|---|---|
| up to 5 | how well the line answers (the small reading model) |
| +1 | vector **and** gradient found it |
| +1 | it's in the top 3 of your 60/40 ranker |
| +1 | your graph or your cabinet found it too |
| +1 | you wrote it down in a note |
| +1 | you said it on other days too |
| +1 | it won again after looking a new way |
| -2 | it's about someone else, and you asked about yourself |
| -2 | a newer message says the opposite |

- A line wins with **7 points** and a lead of **2**.
- Stasis says your best results don't agree? Then it needs **8**.
- "How's your hair?" is about your hair. So "i love your hair", what you typed to someone else, can't answer that at all.
- The bar isn't a % chance of being right. The truth test shows what a full bar really meant.

## Who picks

Type `/picker`, move with the arrows, press Enter.

| Both pick... | Then |
|---|---|
| the same line | that's the answer |
| different lines | those two go head to head, and the evidence bar decides |
| only one of them picks | it counts if the bar is at least half full |
| both say none | she looks again, in a new way |

They see the same lines with the same evidence, and never each other's pick.

**Goes online:** your message and at most 6 chat lines, with @names swapped. Picked lines can go a second time, to check them.
**Never:** your notes, private topics, passwords, keys. Is one of those on the pile? Then Qwen picks alone.
At most $0.50 a day. `k13` shows the history of every pick.

## Yes or no, cats or dogs

| You ask | What fights |
|---|---|
| do you like coffee? | every line that says yes, against every line that says no |
| cats or dogs? | your lines about cats, against your lines about dogs |
| anything else? | the same pile, without what you already saw |

Your own rules decide what a line says ("coffee is gross" is a no). The pickers only choose the lines. Did you change your mind? Then you see both, the newest one first.

## Which folder does what

```
winter-assistant/
├── NEVER_FORGET.md                    your rules
├── how-the-architecture-works.md      this file
├── CONTEXT.md                         how to run and rebuild all of it, for a new AI or a new PC
├── setup.sh · backup.py               set up a new PC · one zip with your data
├── checks/                            every test, and the break-it-on-purpose tool
├── main.py                            your stack with your transport model, by itself
│
├── YOUR STACK
│   ├── retrieval/       vector · gradient · 60/40 · stasis · cabinet
│   ├── graph_memory/    PageRank · Hopscotch
│   ├── transport/       your transport model
│   ├── memory/          vessels
│   └── core/ storage/ adapters/ ui/ utils/ tools/ tests/
│
├── decision-model-branch/       THE ENGINE. start.py is the chat
│   ├── stack/     E1 to E7      your stack on one pile, the bar, yes against no
│   ├── S0 to S6                 your question · route · find · read · fight · pick · show
│   ├── picker/    P1 to P6      MiniMax · Span-02 · your own service · both together · history
│   ├── healing/   H1 to H4      finish a sentence · look again · say why · check herself
│   ├── talk/      C1 C2         small talk
│   ├── toolbox/   K1 to K14     count and look things up
│   ├── learning/  L1 to L3      your corrections · homework
│   ├── judge/     J1 to J4      the tiny judge (off)
│   └── tui/                     how it looks
│
├── truth-steering-wheel/  T0 to T7    checks every line against the real file
├── autonomous/            A1 to A5    her own time, with jobs/ and forms/
├── wither-storm/                      she learns from files and chats you choose, and turns it into actions (/witherstorm)
│   └── preliminary-filters/  F1 to F3   private? your words? worth an idea?
├── truth-test/            R1 to R6    is it really better?
├── test_stack/                        addresses · notes · the small reading model
├── fixed_tests/
├── docs/                              GRAPH_MEMORY.md, and old/ with older notes
└── archive/                           what isn't used. Nothing is deleted
```

Every address (like `E6` or `S4`) is explained in `decision-model-branch/addresses.txt`. You can also type one in the chat.

## Her own time

Type `/auto`. She does this, one after the other:

1. Reads notes you changed
2. The truth test
3. Homework: questions that went wrong, tried again
4. Small jobs. One of them is **the prompter**: she takes an idea you really had, finds your other lines about it, and puts them in a fixed form you can paste into Claude or ChatGPT

In the morning you type `copy`, `better` or `no`. The forms are plain text files in `autonomous/forms/`, so you can change them or add your own. At night nothing goes online.

## The wither storm

Type `/witherstorm`, choose files or your chat messages, and she learns from them: exact lines → checks → proof in your other files → tools → one thing you can do. She also writes short insights, lets the storm link lines that are far apart into new ideas, and throws out her own weak ones. In the chat, `k14` opens what she learned.

This is the only place where an AI writes (titles, summaries, insights, ideas and actions). It's all in her own folder, every sentence needs a line of yours, and Winter's chat still only picks. Read `wither-storm/PLEASE_READ.md` first.

## Is it better?

`python truth-test/run.py` asks about 125 questions made from your own messages:

- `main.py` (your stack with your transport model) against `start.py` (your stack with the evidence bar)
- **every part of your stack switched off, one at a time**, to see what it's worth
- with and without the evidence shown, with and without the self-check

It can only prove big differences. A part of your stack is never switched off by itself: it's your stack, so only you decide that.

## If you change something

| You want to change | Look in |
|---|---|
| how she reads what you type | `decision-model-branch/S0_question.py` |
| what fills the bar | `decision-model-branch/stack/E6_pile.py` |
| when a line wins | the numbers on top of `decision-model-branch/S4_bar.py` |
| when two pickers disagree | `decision-model-branch/picker/P5_both.py` |
| what counts as a bad line | `decision-model-branch/healing/H4_check.py` |
| how she uses a part of your stack | `decision-model-branch/stack/E1` to `E5` |

Then run the checks. They use made-up messages, no AI and no downloads:

```bash
python decision-model-branch/test_pile.py
python decision-model-branch/test_engine.py
```
