# Test stack

An experiment on top of Winter. A part only stays if a test shows it helps.

*Last updated: 2026-12-24, v10.1*

| Sign | Means |
|---|---|
| ✅ | works |
| 🟡 | built, but not proven yet |
| ⬜ | not built yet |
| ⏸️ | on the bench: local coding isn't good enough |
| ➖ | not needed now, and why |
| ❌ | tested, didn't help, dropped |

## Start

| Command | What it does |
|---|---|
| `python decision-model-branch/start.py` | Talk to Winter |
| `/auto` in the chat, or `python autonomous/night.py` | Autonomous mode: the truth test, then her own jobs |
| `python truth-test/run.py` | `main.py` against `start.py`, and every part of your stack, while you watch |
| `python test_stack/setup_brain.py` | Gives every message its address. Run it again after importing new messages |
| `python test_stack/setup_brain.py --only-notes --notes FOLDER` | Shows her your notes. Once is enough |
| `python main.py` | Your stack with your transport model, by itself |

<details><summary>Older tests and demos</summary>

| Command | What it does |
|---|---|
| `python decision-model-branch/pink.py` | The pink bar, a short demo |
| `python test_stack/ask_brain.py "your question"` | Ask only the brain |
| `python test_stack/ask_brain.py read 0x01:1A2F` | Open one memory in its real file |
| `python test_stack/test_code.py --show` | Coding test, with and without the rule checker |
| `python test_stack/test_answers.py` | Chat test, with and without the answer checker |
| `python test_stack/test_brain.py` | Which brain parts help? *Has the shaky judge* |
| `python test_stack/joined/test_joined.py` | Does joining help? *Has the shaky judge* |
| `python fixed_tests/scoreboard.py` | Every score of the first tests |

</details>

---

## Where we are

### Built

- ✅ **The steering wheel:** compares every answer to the real source
- ✅ **The engine:** 6 steps, truth against truth, 9 tools
- ✅ **Her own time:** 5 jobs, a cage, a diary
- ✅ **Build 1:** healing, the pink bar that stays, the truth test
- ✅ **v4:** small talk that fits, and every address works when you type it
- ✅ **v5:** autonomous mode, the morning page, and a calm new look
- ✅ **v6:** your notes, "true right now" facts, and the step log
- ✅ **v7:** homework, one correction helps similar questions, past wins, the idea list
- ✅ **v8:** "buy" finds "bought", things you never talked about, the tiny judge (off)
- ✅ **v9:** MiniMax and Span-02 can pick, the pick history
- ✅ **v10.1:** she reads what you type the way people type (`S0`): "so do you like tea or something", "thoughts on tea", "what about tea"
- 🟡 **v10:** your whole stack in the evidence bar, two pickers together, the self-check, yes against no, the prompter. *Works, but the truth test on your PC has to show if it's better*

### Next

- 🟡 **The truth test on your PC.** She runs it herself in autonomous mode, and asks you what stays on
- ⬜ **Build 2: her productive time**
  - ✅ Homework: tries again what she failed, but only if something changed
  - 🟡 Idea catcher and topic book. *From your chat messages. Your notes only if you say yes*
  - ✅ One morning page
  - ✅ Starts when you close the chat
  - ✅ A correction helps similar questions too
  - ✅ Your notes, and the notes sorter. She only lists, she never moves a file
- ⬜ **Build 3: train the reranker with LoRA.** *Only if the truth test says it's the weak part*

---

## Core stack

1. ✅ **Typed IR + constrained output.** Qwen can only answer with numbers. Anything else is stopped (`only_picks.py`)
2. ➖ **Rust verifier.** The steering wheel does this job, and it's fast enough
3. ⬜ **LoRA fine-tuning.** Build 3, on the small reranker. The 9B barely fits on your card
4. 🟡 **Router + templates.** Works: rules first, then Qwen picks a tool. *No cache of answers, she's fast enough without it*
5. 🟡 **Prefix caching.** The fixed instructions come first, the question last. *Never measured*
6. 🟡 **Schema slicer + evidence packer.** The packer works. *No slicer: nothing writes database queries*
7. ✅ **Code-written answers.** The transport model carries your real words
8. 🟡 **Qwen 4B as the main model.** The truth test compares him with the 9B
9. ✅ **LadybugDB.** Holds the graph. LanceDB does the vector search
10. ➖ **CocoIndex.** Your chat file rarely changes
11. ✅ **SQLite.** Holds the address of every message
12. ➖ **Qwen 9B as the fallback.** He's the main model. A bigger one doesn't fit

---

## Self-healing (the regeneration potion)

### Instant potion, during one answer

1. ✅ **Says what broke.** The wheel says NO MATCH, with the reason
2. ✅ **Code fixes it if that's safe.** A cut-off sentence gets its other half (`H1`)
3. ✅ **If not, Qwen tries again, once.** He picks from other lines (`H2`, and the loop). He never writes
4. ➖ **The 9B tries.** He already is the 9B
5. ✅ **Still wrong: stop and say so.** "Not sure", with the reason

### Slow regeneration, over time

1. ✅ **Log every failure.** Every "not sure" is saved with why (`H3`)
2. 🟡 **Check that the fix really works.** The truth test does it for the switches. *Homework (Build 2) will do it for single questions*
3. 🟡 **Turn it into an example.** Your corrections go in the answer key. *They only help the same question for now*
4. ✅ **Only change Winter if the test gets better.** The truth test switches on what clearly helped, and nothing else

---

## Protection

- ✅ Questions can't change your data. Everything new only reads
- ✅ Winter can't edit her own checks. In her own time she's in a cage
- ✅ Every answer is compared to the real file
- ✅ Private topics, passwords and card numbers are skipped
- ✅ Your addresses, corrections, trails, diary and scores stay off GitHub
- 🟡 A test set, token logs and your corrections. *The test and the corrections work. No token log: he only answers with a few numbers*
- ⬜ Make the GitHub repos private. *Only you can do this*

---

## Coding

1. ⏸️ File finder
2. ⏸️ Run and check. *Works in the coding test*
3. ⏸️ Git checkpoint
4. ⏸️ Big online model. *Works in the coding test*
5. ⏸️ Rule checker. *Works in the coding test: 13 to 14 of 15*
6. ⏸️ **Dory.** 15 of 15 with 2 loops and thinking, but it took 20 minutes. One run. Remove her: `python test_stack/dory/remove_dory.py`

---

## Ideas borrowed from Dory

They work without her:

1. ✅ **Look twice, not ten times.** 3 rounds at most
2. ✅ **Spend more only on hard questions.** She only loops if it's close
3. ✅ **Only fix what's broken.** Healing adds the missing half and leaves the rest alone
4. ➖ **Tell her which round it is.** The code counts, so Qwen doesn't need to know
5. 🟡 **Careful Winter teaches fast Winter.** What you marked as right is used right away next time. *Homework (Build 2) adds more*

---

## Answers

1. ✅ **Answer checker.** It grew into the steering wheel
2. ✅ **Pink bar.** Stays on screen, shows every step, and A and B fill up while they fight
3. ✅ **Small talk.** A hello gets one of your real hellos, by rules (`C1`)
4. 🟡 **Other talk.** Qwen picks a line that brings up nothing new (`C2`). *He can still pick a funny one*

---

## Addresses

1. ✅ **Address book.** One small file with every address, file and line. Never your words or IPs
2. ✅ **Messages.** Each one has an address like `0x01:1A2F`, and it stays the same when you import again
3. ✅ **Every step has one too.** `S0` to `S6`, and `T`, `K`, `H`, `C`, `A` and `R`. They're all in `addresses.txt`
4. ✅ **`read 0x01:1A2F`** opens it in the real file, with what was said around it
5. ✅ **Typing one works.** `k4` runs that tool (`K!` is `K1`), `s4` says what that part does
6. ✅ **One-word messages have one too:** `0x01@5430` is line 5430 of file 01
7. ✅ **Address test.** Opens every address and checks the words, each time you set up the brain
8. ✅ **Notes** have them too, and keep them when a note is renamed or moved
9. ✅ **Links between notes and messages.** Rules find rare words they share
10. ✅ **The step log:** `LOG:0012:03:S4` is session 12, question 3, step S4. `OWN:` is her own time
11. ✅ **One source, one address.** Facts, notes, messages and the log all point to the same address book

---

## Search

These numbers come from an older test with a shaky judge, so they're hints, not proof.

| Part | Status | What that test said |
|---|---|---|
| Vector search (meaning) | ✅ | The base. Not enough alone |
| Reranker | ✅ | Helped the most: +22 |
| Moments (what was said around it) | 🟡 | Helped: +6 |
| Graph | 🟡 | Weak alone. Together: couldn't tell |
| Graph tune-up (far apart counts less) | 🟡 | Couldn't tell |
| Gradient search (rare words) | 🟡 | Couldn't tell |
| Time search ("in july") | 🟡 | Couldn't tell. The truth test has its own questions for it |
| 3 votes | 🟡 | Helped once: +8. The truth test tries it again |
| Probability stasis | 🟡 | Couldn't tell. Your gate counts for the bar now, and the truth test switches it off once |
| Cabinet (localjev) | 🟡 | Couldn't tell. On the pile from round 1 now |
| Your 60/40 ranker | 🟡 | Wasn't in the engine before v10. On public chats it put a right line first in 44% of the questions, against 30% without it |
| Saved facts (`memory.txt`) | ✅ | Not tested. They're exact, so they go first |
| Your notes | 🟡 | In the fight since v6. Saved AI chats and code are left out since v10 |
| Skipping the reranker when both databases agree | ❌ | Lost right answers |
| Local AI as a judge | ❌ | 12 of 24, a coin flip |

**Already in Winter:** a graph built by rules, PageRank that spreads through the links, and busy words that count less.

---

## How the best line wins

1. ✅ **Pull.** Every search brings its own list, a new way each round
2. ✅ **Pool.** One list, no repeats, and it remembers who found what
3. 🟡 **Probability stasis.** Your gate: if the best 5 don't agree, a line needs 1 point more. *StasisScore for every line is off until the truth test says it helps*
4. ✅ **Shortlist.** The reranker reads the best of every part of your stack, 26 lines, and the best 6 go on
5. ✅ **Truth against truth.** The two best go head to head, each with its own evidence
6. ✅ **Loop.** It's close, or it doesn't make sense: look again, in a new way
7. ✅ **Pick.** MiniMax and Qwen pick numbers. If they don't agree, the evidence bar decides. One answer far ahead? Then nobody is asked
8. ✅ **Show.** Your exact words, with the address, file and line, and what's behind it

**From the joined version (v3.6), still used:**

- ✅ "Maddi or Winter?" is the first check
- ✅ Your own verdict rules decide yes or no. Since v10 every yes line fights every no line
- ✅ The same checks on every line, no matter who found it
- ✅ Fairer scores: right, wrong and not sure, each on its own. *In the truth test*
- ➖ The 30 new questions. *The truth test makes its own*

---

## Brain map

**1. ✅ Brainstem**<br>
Keeps you alive and awake.<br>
*Winter: your PC, Ollama and the engine*

↓

**2. ✅ Thalamus**<br>
The switchboard. Sends each signal to the right place.<br>
*Winter: `S1` route*

↓

**3. ✅ Sensory cortex**<br>
Turns sights and sounds into meaning.<br>
*Winter: the embedding model*

↓

**4. ✅ Amygdala**<br>
Flags what's dangerous or emotional.<br>
*Winter: the private topics filter*<br>
*➖ No importance flag: strong feelings aren't more true*

↓

**5. ✅ Hippocampus**<br>
Forms memories, and brings back a whole one from a small clue.<br>
*Winter: LanceDB, addresses, and `H1`, which finds the other half of a sentence*

↓

**6. ✅ Temporal lobe**<br>
Stores facts and how they connect.<br>
*Winter: the Ladybug graph*

↓

**7. ✅ Corpus callosum**<br>
The cable joining the two halves.<br>
*Winter: one address for both databases*

↓

**8. ✅ Anterior cingulate**<br>
Notices when things don't match.<br>
*Winter: truth against truth (`S4`) and the steering wheel*

↓

**9. ✅ Prefrontal cortex**<br>
Plans, focuses and stops bad ideas.<br>
*Winter: the loop and the reranker*

↓

**10. ✅ Basal ganglia**<br>
Picks one action and builds habits.<br>
*Winter: Qwen picks a number*<br>
*➖ No habits: he'd have to write code*

↓

**11. ✅ Language areas**<br>
Understand and form words.<br>
*Winter: your own real words. Nothing is generated*

↓

**12. ✅ Motor cortex**<br>
Turns decisions into movement.<br>
*Winter: `S6` show, and 9 tools*

↓

**13. 🟡 Cerebellum**<br>
Fixes small errors and gets smoother with practice.<br>
*Winter: healing, your corrections, and points learned from your messages*

↓

**14. ✅ Hypothalamus**<br>
Controls hunger, temperature and sleep.<br>
*Winter: energy, boredom and rest, in her own time*

---

## Her own time

- ✅ One command wakes her, one stops her, even in the middle of a job
- ✅ She waits while you're talking to her
- ✅ Curiosity, boredom and energy come from real numbers. Rules pick the job
- ✅ Seven jobs: curious, the prompter, this day, connect, patterns, ideas, checkup
- ✅ She goes first when you open her: one question at a time, never the same one twice
- ✅ Your answer to her question goes in the answer key
- ✅ Diary: what she did, why, how long it took, and every address she used
- ✅ Every quote goes through the wheel before it's in there
- ✅ She can only write in her own folder. No internet, no other programs, no changing her own code
- ✅ Private topics are never brought up. Neither are illness, death and other hard things
- ✅ **Autonomous mode:** `/auto` or quit, and Enter brings you back in the same chat
- ✅ She runs the truth test by herself, pauses it for you, and asks before switching anything
- ✅ Only real opposites: "plain yogurt" isn't the opposite of "this yogurt"
- ✅ Tested: the proof test, the cage test and the stop test
- 🟡 Limits. *Every job has a time limit. No token limit: he only picks numbers*
- ✅ Morning page: the test, her notes, and one question
- ⬜ You say which notes were interesting, and the boring jobs happen less

---

## Learning

1. ✅ **Learn the points.** What each piece of evidence is worth, learned from your messages. *🟡 The truth test decides if it's used*
2. ✅ **The step log.** Pass or fail for every step, with your verdict next to it. *Learning from it is next*
3. 🟡 **One source counts once.** A switch in the truth test
4. ⏸️ **Skill memory.** It was for code
5. ✅ **Learning from mistakes.** That's the homework. She only tries again if something changed
   - 🟡 **Past wins.** Qwen sees 1 or 2 right answers first. A switch in the truth test
6. ➖ **Stronger with use.** Wrong answers would get stronger too
7. ➖ **Sleep summaries.** He'd have to write them
8. ⏸️ **Learning from surprise.** It was for code

---

## Not now

Memvara, HyperCrux, HelixDB, Turso, Materialize, Minigraf and PageIndex: they overlap with what's here. A small SQLite file passed the same facts test as Memvara, 20 of 20.

GraphRAG, LightRAG, RAPTOR, Mem0, Zep, A-MEM, kNN-LM, RETRO and Hopfield memory. They need an AI to read everything first, need a specially trained model, or add nothing new at this size.

---

## Older notes

- Every score so far: `FINDINGS.md`
- Which folder does what: `ARCHITECTURE.md`
- The rules: `../NEVER_FORGET.md`
