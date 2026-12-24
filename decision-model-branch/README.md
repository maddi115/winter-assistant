# Winter: the engine

*Updated 2026-12-23, v4. Read [NEVER_FORGET.md](../NEVER_FORGET.md) before changing anything.*

```bash
python decision-model-branch/start.py
```

**The AI only picks numbers. It never writes.** Every word on screen is a real message, a real count, or a fixed line from the code.

## How a message travels

```
your message
   │
   S1 route ── saved fact ──────→ T3 ─────────────────→ S6 show
   │      ├─── about Winter ────→ her real facts ─────→ S6
   │      ├─── count / look up ─→ a tool (K1 to K9) → T7 → S6
   │      └─── just talking ────→ C1 hello? then one of your hellos → S6
   │                              C2 anything else: Qwen picks a line that
   │                                 brings up nothing new. None? H2 looks once more
   about Maddi
   │
   S2 find   ◄──────────────────────────────┐
   S3 rank   keep the best 6                │ it's close, or it
   S4 truth against truth, A vs B ──────────┤ doesn't make sense:
   │                                        │ look a NEW way
   one wins, or 3 rounds are done           │ (3 rounds at most)
   │                                        │
   S5 pick   Qwen picks numbers ── none ────┘
   │
   H1 heal   a cut-off sentence gets its other half
   │
   T1 T2 T5 T6   the steering wheel (2 tries)
   │                       └─ nothing got through: H3 writes down why
   S6 show   real lines joined with: and / but / if you mean
```

Yes / no questions, "coffee or tea?" and "anything else?" still use Winter's own rules.

## The chat window

| You do | What happens |
|---|---|
| type `/` | A menu with everything you can do. Arrows move, Tab fills in |
| Ctrl+O, or `/details` | Opens everything behind the last answer |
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
| `C2` | Anything else: a line may not bring up something new. "Thanks for giving $4k jon" is no reply to "mow" |

- She also uses your one-word messages ("hi", "lol"). Winter's importer leaves those out, so they come from the chat file. Their address looks like `0x01@5430`: file 01, line 5430.
- `that's wrong` on one hello counts for every hello.
- A question she can't know gets your own "idk", never a guess.
- If someone sounds like they want to hurt themselves, she shows where to get help. Never a line from a chat.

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

`H1` reads your real chat file. That way it also finds one-word messages, which Winter doesn't keep.

## Every address

| Address | File | Job | Done by |
|---|---|---|---|
| `S1` | `S1_route.py` | What kind of message is this? | rules, Qwen picks a tool number if no rule fits |
| `S2` | `S2_find.py` | Search, a new way each round | searches |
| `S3` | `S3_rank.py` | Keep the best 6 | reranker + the wheel |
| `S4` | `S4_bar.py` | Truth against truth | rules |
| `S5` | `S5_pick.py` | Which lines answer it? | Qwen, numbers only |
| `S6` | `S6_show.py` | Join the real lines, show the fight and the trail | rules |
| `C1` | `talk/C1_kinds.py` | A hello gets a hello | rules |
| `C2` | `talk/C2_nothing_new.py` | A reply may not bring up something new | rules |
| `H1` | `healing/H1_finish.py` | Finish a cut-off sentence | rules |
| `H2` | `healing/H2_look_again.py` | Look once more | searches |
| `H3` | `healing/H3_why.py` | Save why she wasn't sure | rules |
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
| +2 | a second kind of search found it |
| +1 or 2 | you said it on other days too |
| +2 | it won again after looking a new way |
| -2 | a newer message says the opposite (and that message joins the fight) |

A winner needs 7 points and a lead of 2. These numbers are my first guess, so the bar is **not** a % chance of being right.

After [the truth test](../truth-test/README.md) she also shows what a bar really meant: "with a bar this full, the answer was right 21 of 23 times". If the points learned from your messages clearly win, they replace my guesses, and then the bar is a real %.

## The switches

`settings.json` says what's on. Only the truth test writes it. When she ran the test by herself, she asks you first. Without that file, everything is how I built it: 3 rounds, 1 vote, no probability stasis, my first guesses.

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
| `trail.py`, `trails/` | The path of every answer (stays on this PC) |
| `test_engine.py`, `test_tui.py` | Check all of this |

## Add a tool

1. Copy a small one, like `toolbox/K8_clock.py`, to `K10_name.py`.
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
- ⬜ Next: your notes, then the idea catcher and homework

## Not solved yet

| Problem | What it is |
|---|---|
| Is this better than old Winter? | The truth test will show it |
| Which line is the *best* answer? | The truth test knows the clear ones. For the rest, your corrections decide |
| Small talk that isn't a hello, thanks and so on | Qwen picks, and a real line can still be a funny fit. `that's wrong` teaches her |
