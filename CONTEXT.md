# CONTEXT: everything you need to run Winter and go on with her

*Updated 2026-12-26, v19: old ideas wait for a yes, workflows as text, three filters before anything is made, a stricter health check, and she knows what's old (the engine of v10.1, "grounded baseline"). For a new AI, a new PC, or Maddi alone.*

| You are | Go to |
|---|---|
| Maddi, and the PC is new or broken | part 2 |
| Maddi, and something doesn't work | part 5 |
| an AI that takes over | read all of this, most of all parts 6 and 7 |

**Maddi: paste this to a new AI,** together with this file or the link to the repo:

> You're taking over my project Winter. Read CONTEXT.md, NEVER_FORGET.md and how-the-architecture-works.md before you say anything. Don't code yet. First tell me in short, simple steps what Winter is, what's broken, and what you'd do next.

---

## 1. What Winter is

- A local AI chat that answers **as Maddi**, only with Maddi's own words from chat messages and notes.
- Maddi's own **stack** searches: vector, gradient, 60/40, stasis, cabinet, PageRank, Hopscotch, and the transport model.
- Everything it finds fills an **evidence bar**. The two best answers fight. Then Qwen (on this PC) and MiniMax (online) **pick a number**.
- **Nothing is generated.** An AI that's asked for anything but numbers stops the program (`decision-model-branch/only_picks.py`).
- When nobody's there, she tests herself, retries questions and makes prompts from ideas (`/auto`).

| Read | For |
|---|---|
| `NEVER_FORGET.md` | the rules |
| `how-the-architecture-works.md` | how a question travels, the bar, the folder map |
| `decision-model-branch/addresses.txt` | every part has an address, like `S4` or `E6`: its file and its job |
| `decision-model-branch/README.md` | the chat, the tools and the settings |
| `truth-test/README.md` and `autonomous/README.md` | the test, and her own time |
| `tests/what-we-tested/README.md` | every test in words: what we asked, what came out, what we decided |
| `test_stack/FINDINGS.md` | the problems so far, and what fixed them |

`main.py` is the stack with the transport model by itself. `decision-model-branch/start.py` is the full Winter, and that's the one you use.

---

## 2. Set her up from zero

**You need:** Ubuntu, Xubuntu, Linux Mint, or Ubuntu inside Windows (WSL). She was built on an NVIDIA card with 8 GB. Keep about 25 GB of disk free. All commands go in the Ubuntu terminal.

### A. You have a backup zip (the easy way)

Everything is in it, also the code. Put the zip in your home folder, change DATE, then:

```bash
sudo apt update && sudo apt install -y python3 python3-venv python3-pip curl git
python3 -m zipfile -e ~/winter_backup_DATE.zip ~/winter-assistant
cd ~/winter-assistant && python3 backup.py --restore && bash setup.sh
```

### B. You only have GitHub and your chat file

```bash
sudo apt update && sudo apt install -y python3 python3-venv python3-pip curl git
git clone https://github.com/maddi115/winter-assistant ~/winter-assistant
cd ~/winter-assistant && bash setup.sh
```

First do what `setup.sh` says is left (see below). Then give her your messages:

```bash
source venv/bin/activate
python tools/import_chats.py PATH/chat_messages.csv --source twitch
python tools/graph_build.py
python test_stack/setup_brain.py --messages PATH/chat_messages.csv
```

1. The first reads your messages into her memory
2. The second builds the graph
3. The third gives every message its address

The CSV needs a column for the words (`body_full`, `body`, `text` or `message`), who (`login` or `user`), when (`time`) and where (`channel`). Your names in it have to be in `owner_handles` in `config.json`. Leave the CSV where it is: every answer is checked against the real file.

### What `setup.sh` can't do for you

It tells you at the end what's left. Usually that's Ollama:

```bash
curl -fsSL https://ollama.com/install.sh | sh
ollama pull qwen3.5:9b
```

Then run `bash setup.sh` again, until nothing is left.

### After that

**Your word to start her** (once):

```bash
echo "alias winter='(cd ~/winter-assistant && source venv/bin/activate && python decision-model-branch/start.py)'" >> ~/.bashrc && source ~/.bashrc
```

| What | How |
|---|---|
| MiniMax key | start her, type `/picker`, and put it in there, hidden. Without it only Qwen picks |
| Your notes | `python test_stack/setup_brain.py --only-notes --notes "PATH/to/your/notes"`. Folders with "private" in the name are never opened |
| The cabinet | made by Maddi's other project, localjev, in `~/localjev/twitch/facts`. Without it she works, with one part of the stack less |

---

## 3. Every day

| Type | What happens |
|---|---|
| `winter` | she starts |
| `/details` | everything behind the last answer: the bars, who picked, what every part found |
| `that's right` or `that's wrong` | she remembers it for that question |
| `/picker` | who picks: Qwen, MiniMax, Span-02, or your own service |
| `/auto` | her own time. Leave it on at night. Enter brings you back |
| `/morning` | what she did |
| `k13` | the last picks, and what they cost. The limit is $0.50 a day |
| `/backup` | one zip with your chats and her memory. You choose where: USB stick, drive or folder |
| `/close` | everything stops |

**Make a backup every week:** put a USB stick in, type `/backup` in Winter, and choose the stick.

Winter doesn't start anymore? Then from the terminal, and it goes in your home folder:

```bash
cd ~/winter-assistant && source venv/bin/activate && python backup.py
```

GitHub only has the code. These are **not on GitHub, on purpose**:

- your chat file, her memory (`storage/`) and the graph (`graph_db/`)
- the addresses (`test_stack/brain_data/`) and your corrections (`truth-steering-wheel/answer_key/`)
- the step log (`decision-model-branch/trails/`), her diary (`autonomous/her_space/`) and the test results
- your keys and logins

The backup has all of it, except your keys, your Twitch login and the words of your notes. **Never put the backup on GitHub, and never send it to anyone.**

---

## 4. Does it work?

```bash
python checks/check_all.py
```

Every test. No AI, no internet, about 5 minutes. **Good:** it ends with `✅ Everything works`.

```bash
python checks/my_pc.py
```

Your PC: the card, Ollama, every address against your real files, the graph, the clipboard. It says how to fix what's wrong. `--think` tests if Qwen picks better when he may think for 20 seconds first (then he's cut off and has to pick). It didn't help, so it stays off (`think` in `config.json`): `tests/what-we-tested/qwen-thinking.md`.

```bash
python truth-test/run.py
```

The real score: `main.py` against the engine (`decision-model-branch/start.py`), on questions made from the real messages. Close Winter first. Ctrl+C is fine: run it again and it goes on where it was.

```bash
python checks/break_it.py --fresh
python checks/break_it.py S0_question
```

These test the tests. They break things on purpose in a copy, and a test has to notice. All the breaks are in `checks/breaks.py`.

---

## 5. When something breaks

| You see | Do this |
|---|---|
| `Ollama connection failed` | `ollama serve` in another window |
| `CUDA out of memory` when she starts, and "This is the normal Winter" | `/close`, then `ollama stop qwen3.5:9b`, then start her again. Since v11 she does that by herself (`decision-model-branch/room.py`). Still there? Close games and other AI programs |
| every answer times out, or is very slow | something else is on the graphics card. Close games, other AI programs and the truth test. `nvidia-smi` shows them |
| `No module named ...` | `source venv/bin/activate`, then `bash setup.sh` |
| `Winter has no messages loaded yet` | part 2B, all three commands |
| `No addresses yet` | part 2B, only the third command |
| something about huggingface.co, or a small model isn't there | `bash setup.sh` with internet. After that it isn't needed anymore |
| `loaded the wrong way (mean pooling)` | `WINTER_ALLOW_DOWNLOAD=1 python tools/reembed.py --dry-run` |
| `Graph disabled` | `python tools/graph_build.py` |
| the chat file moved | `python test_stack/setup_brain.py --messages NEW_PATH/chat_messages.csv` |
| MiniMax doesn't pick | `/details` says why. No credits, no internet, the daily limit, or something private: then Qwen picks alone |
| the truth test won't start | Winter is still open. Type `/close` |
| the clean up of the folders went wrong | `python decision-model-branch/tidy.py --undo` |
| a switch from the truth test made her worse | `python truth-test/run.py --undo` |
| you're lost after a change | `git log --oneline` shows the commits with 🍄. Those worked |

---

## 6. For the AI that takes over

### How to work with Maddi

- **Short steps, simple words, lists and tables.** Never a wall of text.
- "Dont code yet" means plan only. Give a **checklist**, wait for the go, then build all of it.
- Maddi pastes commands. Keep them in **one terminal: Ubuntu**, and end with the ones to try it.
- No git commands unless asked. Commits go on `main`, with 🍄, 35 words or less, and no "co-authored by" lines.
- Hand over code as one `cat` command to paste in one go. No zips, and not a patch for every small thing.
- End results with what's **real**, what's **not broken**, and what's **not proven**.
- Before Winter reads any new file or folder on the PC: **say so first, and wait for a yes.**
- Maddi doesn't label test questions by hand. Rules or the local model do that.
- Never put real names, real chat lines or anything personal in code, tests or documents. Make it up.
- It has to be cheap to run.

### What must stay true

1. **Nothing is generated.** Not one sentence, not even to make an answer nicer. One exception, chosen by Maddi: `wither-storm/` may write titles, summaries, insights, ideas and actions in its own folder. Every one of them has to stand on real lines.
2. **Truth against truth.** If it doesn't make sense, look again in a new way. Nobody wins? "Not sure".
3. **The whole stack is used.** Ask before you leave a part out. That went wrong once.
4. **Messages and notes are only read.**
5. **Only this goes online:** the question and at most 6 chat lines, with @names swapped. Never notes, private topics, keys or passwords. At night nothing goes online. One exception, chosen by Maddi: `/witherstorm` sends the notes Maddi selects to MiniMax, in full, and Maddi's own chat messages if chosen (Qwen first takes out health, faith, family and friends on the PC, @names swapped). Never the private folder, passwords, keys, or what `wither-storm/preliminary-filters/F1_private.py` keeps home.
6. Past chats with Winter aren't evidence. They hold her own answers, so she'd be quoting herself.

### How the code is built

- **Maddi's own code** (`main.py`, `core/`, `retrieval/`, `graph_memory/`, `transport/`, `storage/`, `adapters/`, `tools/`) isn't changed by the engine. The engine calls it.
- Every step is one small file with an address. A new one needs a line in `decision-model-branch/addresses.txt`, or the tests fail.
- A part that breaks may never cost the answer. The next simpler way takes over.
- **You change something?** Write a test for it, run `python checks/check_all.py`, and add a break to `checks/breaks.py`. A test that doesn't notice its break is no test.
- Try a new rule on thousands of real-looking messages first. That's how many mistakes were found.

---

## 7. Where we are

### Scores: truth test, 100 questions, on Maddi's PC

| Version | Right | Wrong | Not sure |
|---|---|---|---|
| `main.py`: the stack with the transport model | 46 | 9 | 10 |
| the engine, v7.1 | 53 | 4 | 9 |
| the engine, v8 | **64** | **1** | 6 |
| the engine, v10.1 | not tested yet | | |

The rest of the 100 can't be judged by the rules.

### Not proven

- That v10.1 is better than v8. It was only tested with stand-in models before Maddi got it.
- That two pickers beat one. `python truth-test/run.py --online` tests that, for a few cents.
- What each part of the stack is worth. The truth test shows it.
- The bar isn't a % chance. In an earlier test, an answer with a nearly full bar was right 10 of 17 times.
- Span-02 and "your own service" were never tried with a real key.

### Open bug

**"Do you like X?" when the message was "i had X before and it tasted awful".** The answer should be no. She says "not sure". Look at two places:

1. `decision-model-branch/stack/E7_sides.py`, `opinion()`: it reads "X tasted awful", but not "X ... **it** tasted awful". So there's no "no" side.
2. `decision-model-branch/healing/H4_check.py`: after that, the self-check most likely called the right line "about something else" and threw it out.

### New in v12 to v19: `wither-storm/`

`/witherstorm` learns from files and chat messages Maddi chooses, and writes short insights (`what_I_learned/insights/`). Weak ideas of her own go on a thrown-out list with the reason. That never touches a note or a chat. Read `wither-storm/PLEASE_READ.md` and `wither-storm/how-the-storm-works.md`. Since v18 every line first goes through `wither-storm/preliminary-filters/` (private, your words, worth an idea), and `wither-storm/L11_age.py` knows what's old. Since v19 nothing is made from old lines until Maddi says yes in Still true?, and `L12_workflows.py` writes workflows as text. How they'll run one day, step by step: `wither-storm/workflows/README.md`. Only step 0 is built. Not proven yet: test 1 to 4 on Maddi's own notes, and if the insights are any good: Maddi rates them in the menu. The storm itself (tentacles, judge, nights, morning page) is built too. 13 tentacles stay locked until she beats plain search (test 4). Test 5 (made-up lines): 40 of 40. Test 6: v19 stopped all 9 places and made nothing, because the lines were old or had something newer. Next: Still true?, then Workflows and test 6 again.

### What's next

1. ⬜ Run the truth test on v10.1
2. ⬜ Fix the open bug, with a test that uses made-up lines
3. ⬜ See which part of the stack helps, and if misses are "never found" or "picked wrong"

### Maddi still has to decide

- May MiniMax also do her homework at night, for at most $0.05 a night? Now only Qwen does.
- May the prompter use the notes too? Now it only uses the chats.

### Tried, and stopped

- **Coding with the local model:** not good enough on this card.
- **Dory:** did well in one small coding test, but it was very slow and fought with Winter for the graphics card.
- **The tiny judge** (`decision-model-branch/judge/`): built, but off until the truth test says it helps.

### If there's no online AI at all

Winter keeps working. She needs no internet: Qwen picks alone.
