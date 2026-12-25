# Winter: the engine

*Updated 2026-12-24, v10.1. Read [NEVER_FORGET.md](../NEVER_FORGET.md) and [how-the-architecture-works.md](../how-the-architecture-works.md) before changing anything.*

```bash
python decision-model-branch/start.py
```

Want to start her with one word? Run this once in Ubuntu. From then on you type `winter`, in any folder:

```bash
echo "alias winter='(cd ~/winter-assistant && source venv/bin/activate && python decision-model-branch/start.py)'" >> ~/.bashrc && source ~/.bashrc
```

**The AI only picks numbers. It never writes.** Every word on screen is a real message, a real count, or a fixed line from the code.

## How a message travels

```
your message
   │
   S0 "so do you like tea or something" is "do you like tea"
   │
   S1 route ── saved fact ──────→ T3 ─────────────────→ S6 show
   │      ├─── about Winter ────→ her real facts ─────→ S6
   │      ├─── count / look up ─→ a tool (K1 to K13) → T7 → S6
   │      └─── just talking ────→ C1 hello? then one of your hellos → S6
   │                              C2 anything else: Qwen picks a line that
   │                                 brings up nothing new. None? H2 looks once more
   about Maddi
   │
   S2 find   your whole stack (E1 to E5) ◄──┐
   E6 pile   every part fills the bar       │ it's close, or it
   S3 read   keep the best 6                │ doesn't make sense:
   S4 truth against truth, A vs B ──────────┤ look a NEW way
   │                                        │ (3 rounds at most)
   one wins, or 3 rounds are done           │
   │                                        │
   S5 pick   MiniMax and Qwen ───── none ───┘
   P5 both   the same line? done. Else the bar decides
   │
   H4 check  half a sentence, or it says nothing? out, and the rest fights again
   H1 heal   a cut-off sentence gets its other half
   │
   T1 T2 T5 T6   the steering wheel (2 tries)
   │                       └─ nothing got through: H3 writes down why
   S6 show   real lines joined with: and / but / if you mean
```

"Do you like coffee?" is yes against no, "coffee or tea?" is coffee against tea (`E7`). "Anything else?" uses the same pile, without what you already saw.

## The chat window

| You do | What happens |
|---|---|
| type `/` | A menu with everything you can do. Arrows move, Tab fills in |
| Ctrl+O, or `/details` | Opens everything behind the last answer |
| `/picker` | A menu: who picks? Arrows and Enter. You also put in a key there, hidden |
| `/backup` | A menu: one zip with your chats and her memory. You choose where: USB stick, drive or folder |
| `/stack` | What every part of your stack found for the last answer |
| `/prompts` | Prompts she made from your ideas. Then `copy`, `better` or `no` |
| `/morning` | What she did, and what she wants to ask you |
| `/auto`, or `/quit` | She goes on by herself in this window. Enter brings you back |
| `/close`, or Ctrl+C twice | Everything stops |

- While she works, one line moves. It disappears into the answer.
- The answer comes first. Everything about it is one small line: `✓ proven`, `○ best pick` or `✗ not sure`.
- She starts quietly, but problems are always shown. `--plain` shows every line while she starts.
- It needs `prompt_toolkit`. Without it you get a plain line to type on, and the rest is the same.

## The pink bar

While she works it's one moving line. `/details` shows the whole bar, with how every step ended.

| Sign | Means |
|---|---|
| ✓ | done |
| – | wasn't needed |
| ✗ | it went wrong here |

While two answers fight, you see A and B fill up. That never makes her slower. A short demo: `python decision-model-branch/pink.py`

## Small talk

| Address | What happens |
|---|---|
| `C1` | A hello gets one of your real hellos, thanks gets a "no problem", a meow gets a meow. Rules pick, so it's instant |
| `C2` | Anything else: a line may not bring up something new. "Thanks for the big lamp bob" is no reply to "mow" |

- She also uses your one-word messages ("hi", "lol"). Winter's importer leaves those out, so they come from the chat file. Their address looks like `0x01@5430`: file 01, line 5430.
- `that's wrong` on one hello counts for every hello.
- A question she can't know gets your own "idk", never a guess.
- If someone sounds like they want to hurt themselves, she shows where to get help. Never a line from a chat.

## Your notes

```bash
python test_stack/setup_brain.py --only-notes --notes PATH/to/your/notes
```

You do this once. After that she reads new and changed notes herself, before her own time starts.

- She only reads. She never changes, moves or deletes a note.
- A folder or file with **private** in its name is never opened. Pieces that look like a password, key or card number are left out.
- Notes fight against your messages, and the best one wins. On screen it says "My note plans.txt says", never "I said", because a note can be something you copied.
- A line in a list is always shown with the line above it: `under "things i hate": cold soup`.
- A note has no date you said it on, so it never answers "in july".
- Yes against no uses only your messages. If none of them says yes or no, your notes can answer too.
- A saved AI chat or code in your notes is never used as your words.
- `notes` shows the topics and the doubles. `k10 coffee` finds every line about coffee.

## Facts: what's true right now

| You type | What happens |
|---|---|
| `remember my favorite yogurt is greek yogurt` | Saved. A new value closes the old one |
| `what's your favorite yogurt?` | Answered right from there |
| `facts`, `facts old` | All of them, now or before |
| `forget my favorite yogurt` | Not true anymore, but not lost |

You can also put them in a note called `facts.txt`, one per line: `favorite yogurt = greek yogurt`. Facts are never guessed from a chat.

## The step log

Everything she tries is in one small file, `trails/question_pick_history.db` (it was `log.db` before v8, and nothing in it is lost). It keeps addresses, not the words of your messages. Your questions to her are in there, so it stays on your computer.

| Type | What opens |
|---|---|
| `log` | This chat |
| `LOG:0012:03` | One question, with every step: ✓ pass, ✗ fail, – says nothing about right or wrong |
| `LOG:0012:03:S4` | One step of it |
| `own` | Her own time, the same way |

`that's right` and `that's wrong` are written next to that answer. Fixed rules decide pass or fail, never an AI.

## How she learns

| Address | What happens |
|---|---|
| `L1` | You corrected a question. A question that's **nearly the same** gets a hint from it: 2 points up for a line you called right, 2 down for a wrong one. It's never called proven |
| `L2` | Past wins: Qwen sees 1 or 2 right answers to other questions before he picks. Off until the truth test shows it helps |
| `L3` | Homework: questions that went wrong are tried again in autonomous mode, but only if something changed since the last try |

What she finds with homework is on the morning page, with one question: is that right? Your **yes** makes it the answer from then on. `homework` shows everything she tried.

## Your ideas

`ideas` lists the chat messages that look like an idea, each with its date and address. `k12 app` finds the ones about an app. Rules find them, so she misses some and picks a wrong one now and then.

It only uses your chat messages, **not your notes**.

## Typing an address

| You type | You get |
|---|---|
| `k4` or `k3 coffee` | that tool runs |
| `0x01:124C` or `0x01@5430` | that message, with what was typed around it |
| `s4` | what that part does, and its file |

`K!` works too, for when Shift was still down.

## Healing

| Address | What happens |
|---|---|
| `H1` | "the only yogurt i eat is" was cut off, so what you typed right after it is there too: "greek yogurt 0% fat" |
| `H2` | No line fits as a reply: she looks once more, in another way |
| `H3` | Still not sure: she saves why, in the trail |
| `H4` | She checks her own answer first. Half a sentence, or a line that says nothing, goes out. Then the rest fights again |

`H1` reads your real chat file. That way it also finds one-word messages, which Winter doesn't keep.

## Every address

| Address | File | Job | Done by |
|---|---|---|---|
| `S0` | `S0_question.py` | What's the question in what you typed? | rules |
| `S1` | `S1_route.py` | What kind of message is this? | rules, Qwen picks a tool number if no rule fits |
| `E1` to `E5` | `stack/` | Your stack: vector, gradient, 60/40, PageRank, Hopscotch, cabinet, stasis | your code |
| `E6` | `stack/E6_pile.py` | One pile, and the evidence bar | rules |
| `E7` | `stack/E7_sides.py` | Yes against no, cats against dogs | your rules |
| `S2` | `S2_find.py` | Search: your whole stack, then a new way each round | searches |
| `S3` | `S3_rank.py` | Keep the best 6 | reranker + the wheel |
| `S4` | `S4_bar.py` | Truth against truth | rules |
| `S5` | `S5_pick.py` | Which lines answer it? | the pickers, numbers only |
| `S6` | `S6_show.py` | Join the real lines, show the fight and the trail | rules |
| `C1` | `talk/C1_kinds.py` | A hello gets a hello | rules |
| `C2` | `talk/C2_nothing_new.py` | A reply may not bring up something new | rules |
| `H1` | `healing/H1_finish.py` | Finish a cut-off sentence | rules |
| `H2` | `healing/H2_look_again.py` | Look once more | searches |
| `H3` | `healing/H3_why.py` | Save why she wasn't sure | rules |
| `H4` | `healing/H4_check.py` | Is it a good answer? | rules, a picker if there's doubt |
| `J1` | `judge/J1_numbers.py` | The numbers behind each address | rules |
| `J2` | `judge/J2_judge.py` | One % for each address | math |
| `J3` | `judge/J3_practice.py` | Practice at night | math |
| `J4` | `judge/J4_decide.py` | Sure, or ask Qwen? | rules |
| `P1` to `P6` | `picker/` | Who picks: MiniMax, Span-02, your own service, two together | rules, or the online picker |
| `K1` | `toolbox/K1_chats.py` | What we talk about most | counted |
| `K2` | `toolbox/K2_folder.py` | What's in this folder | looked up |
| `K3` | `toolbox/K3_count.py` | How many times you said something | counted |
| `K4` | `toolbox/K4_topics.py` | What you talk about most | counted |
| `K5` | `toolbox/K5_day.py` | What you said on a day | looked up |
| `K6` | `toolbox/K6_pc.py` | How the PC is doing | measured |
| `K7` | `toolbox/K7_math.py` | Math | calculator |
| `K8` | `toolbox/K8_clock.py` | Time, date, days until | clock |
| `K9` | `toolbox/K9_diary.py` | What she did on her own | her diary |

`T` is in `truth-steering-wheel/`, `A` in `autonomous/`, `R` in `truth-test/`. All of them are in `addresses.txt`.

## The fight (S4)

Lines that say the same thing are one stack. Each stack fills its own bar:

| Points | For |
|---|---|
| up to 5 | how well its best line answers |
| +1 | vector and gradient both found it |
| +1 | it's in the top 3 of your 60/40 ranker |
| +1 | your graph or your cabinet found it too |
| +1 | you wrote it down in a note |
| +1 | you said it on other days too |
| +1 | it won again after looking a new way |
| -2 | it's about someone else, and you asked about yourself |
| -2 | a newer message says the opposite (and that message joins the fight) |

A winner needs 7 points and a lead of 2, or 8 points if your stasis gate says the results don't agree. The bar is **not** a % chance of being right.

After [the truth test](../truth-test/README.md) she also shows what a bar really meant: "with a bar this full, the answer was right 21 of 23 times".

## What you did, and what you never talked about (v8)

- "what did you buy?" also finds "i **bought** ...". She knows the forms of common verbs, and only counts lines where **you** did it.
- "in july": the wheel checks the date. Qwen can't see dates, so he's only asked "what did you buy?".
- You never used a word at all? Then only a really good line counts. Else it's "not sure".

## Who picks

MiniMax M3, Span-02 or your own service, together with Qwen or alone. They only pick numbers. See [`picker/`](picker/README.md), and type `/picker` or `k13`.

## The tiny judge

[`judge/`](judge/README.md) puts the lines in order with 8 numbers for each address. It never sees your words. It's off until the truth test shows it clearly helps, and you say yes.

## The switches

`settings.json` says what's on. Only the truth test writes it. When she ran the test by herself, she asks you first. Without that file it's: your whole stack, 3 rounds, 1 vote, the self-check, and your notes are in the fight. A part of your stack is never switched off by itself.

## Other files

| File | Job |
|---|---|
| `start.py` | The chat |
| `engine.py` | Runs the steps in order |
| `only_picks.py` | Stops anything that asks the AI for words |
| `pink.py` | The pink bar |
| `tui/look.py` | Colors, boxes, and folding an answer |
| `tui/live.py` | The moving line |
| `tui/keys.py` | The input box, the `/` menu, the chat list |
| `tui/window.py` | The chat window |
| `tui/quiet.py` | The quiet start |
| `settings.py` | What's switched on |
| `words.py` | Counts words the same way everywhere |
| `steplog.py`, `trails/` | The step log (stays on this PC) |
| `trail.py` | Shows the path of an answer |
| `deeds.py` | "buy" also finds "i bought" |
| `facts.py` | What's true right now |
| `ideas.py` | Which messages look like an idea |
| `tidy.py` | Cleans up the main folder. It only moves, and `--undo` puts everything back |
| `test_engine.py`, `test_pile.py`, `test_tui.py` | Check all of this |

## Add a tool

1. Copy a small one, like `toolbox/K8_clock.py`, to `K14_name.py`.
2. Fill in `ADDRESS`, `SAYS`, `NEEDS`, `match` and `run`. If it needs something, `TRY` is an example. It may only read.
3. Add it to `TOOLS` in `toolbox/box.py` and to `addresses.txt`.
4. Run `python decision-model-branch/test_engine.py`.

## Checklist

- ✅ Part 1: the steering wheel
- ✅ Part 2: the 6 steps, the loop, truth against truth, 9 tools, the trail
- ✅ Part 4: her own time
- ⏸️ Part 3: code with Dory. Stopped: local coding isn't good enough
- ✅ Build 1: healing, the pink bar, the truth test, learned points
- ✅ v5: the new look, autonomous mode, the morning page
- 🟡 The truth test on your PC. She runs it herself now
- ✅ v6: your notes, facts, the step log
- ✅ v7: homework, corrections that help similar questions, past wins, the idea list

- 🟡 v8: "buy" finds "bought", things you never talked about, the tiny judge (off), where a miss went wrong
- 🟡 v9: MiniMax and Span-02 can pick, the pick history
- 🟡 v10: your whole stack in the evidence bar, two pickers together, the self-check, yes against no, `/picker` with arrows, the prompter, the clean up

## Not solved yet

| Problem | What it is |
|---|---|
| Do your notes make answers better? | The truth test only shows they don't get in the way. Its questions come from your messages |
| What is each part of your stack worth? | The truth test switches them off one at a time now |
| Are two pickers better than one? | `python truth-test/run.py --online` tests it |
| Which line is the *best* answer? | The truth test knows the clear ones. For the rest, your corrections decide |
| Small talk that isn't a hello, thanks and so on | Qwen picks, and a real line can still be a funny fit. `that's wrong` teaches her |
