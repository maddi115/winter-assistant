# How the workflows folder works

**This is the plan. The only part that's built is step 0:** `L12_workflows.py` writes 3 workflows at most, as text. Nothing runs yet.

It works like n8n: blocks in a row, and every block hands its items to the next one. But it's stricter.

| | n8n | Winter |
|---|---|---|
| Who makes it | you drag the blocks | she picks blocks from a fixed list, code checks every one |
| Blocks | hundreds, and you can write code in one | 12, and none that runs code |
| Turning it on | you click Publish | 3 good tries first, then only you |
| Before something goes out | only if you add a yes-or-no block | always, code puts it there |
| An error | it stops, unless you set it to go on | it always stops |

## The two folders

```
wither-storm/workflows/               the code, on GitHub
├── README.md                         this page
├── N1_shape.py                       is the file right? No AI
├── N2_blocks.py                      the 12 blocks: what goes in, what comes out
├── N3_run.py                         does the blocks one by one
├── N4_try.py                         a dry run: shows what it would do
├── N5_yes.py                         asks you yes or no
├── N6_clock.py                       starts what's on, only while Winter is open
└── test_workflows.py

wither-storm/what_I_learned/workflows/     hers, never on GitHub
├── ALL.txt                           all of them, to read
├── draft/                            she made it, or you changed it
├── trying/                           1 or 2 good tries
├── ready/                            3 good tries, waiting for you
├── on/                               you turned it on
├── off/                              you turned it off, or it failed 3 times
└── runs/                             one page for every run
```

A workflow is one file, and it's in one folder at a time. **The folder says what it may do.** Only what's in `on/` can start by itself. Nothing is deleted, only moved.

## The 12 blocks

| Kind | Block | What it does | AI? |
|---|---|---|---|
| when | `when.you` | you start it from the menu | no |
| when | `when.time` | a day and a time, while Winter is open | no |
| when | `when.new_note` | there's something new in a folder you picked | no |
| get | `get.my_lines` | lines about one subject that got through the 3 filters | no |
| get | `get.my_folder` | the text files in one folder you picked. Only reading | no |
| ai | `ai.pick` | picks some of the items, by number, or none | picks |
| ai | `ai.sort` | puts every item in a group that you named | picks |
| ai | `ai.draft` | writes one short text. It always says "an AI wrote this" | writes |
| check | `check.rule` | a number, a date or a word, by code | no |
| check | `check.you` | you say yes or no | no |
| do | `do.show` | shows it in Winter | no |
| do | `do.save` | makes a new file in `what_I_learned/workflows/`. Never over an old one | no |

**There's no block that sends, posts, pays, deletes, logs in, runs code or starts another workflow.** She can't use what isn't there. A new block is only added when you ask for it.

Needs a workflow something else? It stays in `draft/`, and says which block is missing. So you see what's worth building next.

## One workflow file

Made up, not from your notes:

```json
{
  "name": "Rainy day soup list",
  "why": "The soup stand sells out when it rains.",
  "from": ["0x01:0A10", "0x01:0B24"],
  "steps": [
    {"id": 1, "block": "when.time", "set": {"day": "friday", "at": "09:00"}},
    {"id": 2, "block": "get.my_lines", "set": {"subject": "soup", "most": 20}},
    {"id": 3, "block": "ai.pick", "set": {"question": "Which ones are about rain?", "most": 5}},
    {"id": 4, "block": "check.you", "set": {}},
    {"id": 5, "block": "do.save", "set": {"name": "rainy day list"}}
  ]
}
```

## What goes from block to block

Always a list of items, and every item is the same: `{"text", "from", "day", "ai"}`.

- `from` is the address or the file and the line. **An item without one is stopped.**
- `ai` is yes when an AI wrote the text. It stays yes until the end.
- A block never changes the text of an item. It passes it on, leaves it out, or makes a new one.

## The rules for the file

Code checks these, no AI. One is wrong? Then it stays in `draft/`, with the reason.

1. 3 to 8 steps, in one row. No loops, no side roads
2. Exactly one `when`, and it's first. A `do` is last
3. Only blocks from the list, and only settings that block knows
4. At least 2 real lines of yours, from 2 days or notes, and not all of them old
5. At most 2 `ai` blocks
6. `check.you` comes right before every `do.save`. Is it missing? Code puts it in
7. Nothing private in it, and never the `private` folder
8. A folder is one that **you** picked. She can't fill one in herself

## From draft to on

```
draft → try 1 → try 2 → try 3 → ready → you turn it on → on
  ↑                                                       │
  └── you say "wrong", or anything in the file changes ───┘
```

- **A try** really reads and picks, but it doesn't save. It shows what it would do, and you say right or wrong.
- One "wrong" = back to `draft/`, and the count starts again at 0.
- Every file has a fingerprint. One letter is different? Then it isn't on anymore.
- **She can never turn one on.** Only the menu can, and only you use the menu.

## While it runs

- One at a time, one block after the other.
- **An error stops it.** It never guesses and never skips a block.
- MiniMax is too busy? 2 more tries, then it stops. Reading may be tried again, a `do` never.
- 3 runs in a row with an error: it goes to `off/`, and the morning page says so.
- You don't answer `check.you` within a day? That's a no.
- The PC goes off in the middle? That run is over. It doesn't go on by itself.
- It missed its time because Winter was closed? It waits for the next time.
- The same item is never saved twice.

## The limits

| | At most |
|---|---|
| Workflows that are on | 5 |
| Runs of one workflow | 4 a day |
| Items in one run | 50 |
| Time for one run | 10 minutes |
| MiniMax for one run | $0.01 |
| MiniMax for all workflows | $0.05 a day, inside the $0.50 |

At a limit it stops, and says which one.

## Who may do what

The same two programs as the rest of the storm:

- `worker.py` opens your files, and Linux stops it from writing outside her two folders. It never gets the key.
- `storm.py` has the key and counts the money. It never opens your files.
- What goes to MiniMax goes past the same filters and is in the same log. Did you not start it yourself? Then only Qwen, so nothing goes online.
- Text in a note is never an order. "Turn this on" in a note does nothing.

## One page for every run

```
Rainy day soup list · Fri Jul 10 2026, 9:00 AM · done · $0.0004
1 when.time      started
2 get.my_lines   20 items
3 ai.pick        20 in, 3 out    Qwen
4 check.you      yes, 9:04 AM
5 do.save        rainy day list.txt, 3 items
```

It also has every item with its address, and why an item was left out.

## In what order it gets built

A step is only done when its test is right. Then the next one.

| Step | What | Done when |
|---|---|---|
| 0 ☑ | workflows as text | built. Not proven: are they any good? |
| 1 ☐ | the file and its rules, `N1` and `N2` | 30 wrong files on purpose, all 30 stopped with the right reason |
| 2 ☐ | running, without AI, `N3` | it saves nothing without a yes, and stops at every planted error |
| 3 ☐ | dry runs and the 3 tries, `N4` and `N5` | a changed file can't be on |
| 4 ☐ | the `ai` blocks | the limits hold, and planted private lines never go online |
| 5 ☐ | the clock, `N6` | nothing starts when Winter is closed, or when it isn't in `on/` |
| 6 ☐ | a block that sends something | only if you ask for it, one at a time |

**First step 0 has to be good.** Are the text workflows weak? Then a program that runs them doesn't help.

**Why not n8n or Node-RED now?** They have blocks that run code and send things, and they'd need their own way to your files. That's hard to keep this strict. The file is simple on purpose, so it can still be moved to one of them later.
