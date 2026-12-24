# Winter: which folder does what

*Last updated: 2026-12-23, v5*

Every layer sits on top of the one before it. None of them changes the one below, so you can always go back to `python main.py`.

## Ways to start

| Command | What you get |
|---|---|
| `python decision-model-branch/start.py` | **Winter with the engine.** This is the one to use |
| `python autonomous/night.py` | Autonomous mode. Same as `/auto` in the chat |
| `python truth-test/run.py` | The test: old Winter against the new engine |
| `python main.py` | The normal Winter, like always |

<details><summary>Older ones, still working</summary>

| Command | What you get |
|---|---|
| `python truth-steering-wheel/chat.py` | Joined Winter with only the wheel on top |
| `python test_stack/joined/chat.py` | Joined Winter: one answer from Winter and the brain |
| `python test_stack/winter.py` | Winter with the brain shown underneath |

</details>

## The folders

```
winter-assistant/
│
├── main.py  core/  retrieval/  transport/            Winter herself            ← not changed
│   graph_memory/  storage/  adapters/  tools/
│
├── NEVER_FORGET.md            your rules. Read this first
│
├── decision-model-branch/     THE ENGINE: decides step by step
│   ├── S1 to S6               route · find · rank · fight · pick · show
│   ├── talk/     C1 C2        a hello gets a hello · nothing new
│   ├── healing/  H1 to H3     finish a sentence · look again · remember why
│   ├── toolbox/  K1 to K9     count, look up, math, dates
│   ├── tui/                   how it looks: input box, moving line, folded answers
│   ├── pink.py                the pink bar
│   └── settings.py            what's switched on
│
├── truth-steering-wheel/      THE WHEEL: compares every answer to the real file
│   ├── T0 to T7               words · date · fact · your corrections · private · tool
│   └── answer_key/            your corrections               (stays on this PC)
│
├── autonomous/                HER OWN TIME
│   ├── night.py               autonomous mode: the truth test, then her jobs
│   ├── A1 to A5               good time? · choose · do · check · diary
│   ├── jobs/                  the 5 jobs
│   └── her_space/             the only place she can write    (stays on this PC)
│
├── truth-test/                THE TEST: is it really better?
│   ├── R1 to R6               make · run · score · learn · sheet · ask you
│   └── results/               your scores                    (stays on this PC)
│
├── test_stack/                where it started
│   ├── brain/                 the searches, the reranker, the addresses
│   ├── joined/                Winter + brain, one answer
│   ├── dory/                  Dory, on the bench
│   ├── brain_data/            your addresses                 (stays on this PC)
│   ├── TEST_STACK.md          the full checklist
│   └── FINDINGS.md            every score, and every problem found
│
└── fixed_tests/               v1: coding and chat tests
```

## Who uses who

```
 autonomous ─────┐
                 ├──→  decision-model-branch  ──→  truth-steering-wheel  ──→  test_stack  ──→  Winter
 truth-test ─────┘          (decides)                  (checks)               (searches)      (your data)
```

Every address is explained in `decision-model-branch/addresses.txt`.
