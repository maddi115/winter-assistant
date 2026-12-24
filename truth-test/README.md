# The truth test

`main.py` against `start.py`, on about 125 questions made from **your own messages**. Qwen judges nothing, and you don't label anything.

| Name | What it is |
|---|---|
| `main.py` | your stack with your transport model |
| `start.py` | your stack with the evidence bar and the pickers |

```bash
python truth-test/run.py
python truth-test/run.py --all
```

`--all` also tests the small switches, and takes longer. At night she does that one.

You don't have to start it: in autonomous mode she runs it by herself, and shows the score on her morning page.

If you do start it yourself, close Winter's chat first, because they both need the graphics card. Stop any time with Ctrl+C: run it again and it goes on where it was.

## Where the right answers come from

Rules find lines where you were very clear, and turn them into questions.

| You wrote | The question | Right answer |
|---|---|---|
| "i hate soda" | what do you think about soda? | that line |
| "i bought a camera" | what did you buy? | that line |
| the same, in July | what did you buy in july 2025? | only lines from July |
| "i hate soda" | do you like soda? | a line that says no |
| nothing about opera, ever | what do you think about opera? | "not sure" |

See them all: `python truth-test/run.py --show`

## What it tests

One thing is changed at a time:

- `main.py` against `start.py`
- **every part of your stack switched off once:** gradient, 60/40, PageRank, Hopscotch, cabinet, stasis, and the "is it about you" check. Without Qwen, so it's only about your stack
- your whole stack against only a part of it, like in v9
- with and without the evidence shown to Qwen
- with and without the self-check
- with Qwen or without him, and Qwen 9B against 4B

With `--all` also: 1 round, 3 votes, stasis for every line, learned points, one source counts once, past wins, the tiny judge, without the v8 fixes, and your notes too.

## The four boxes

| Box | Means |
|---|---|
| RIGHT | the first line she showed clearly answers it |
| can't tell | it could be right, but no rule can see that ("just had some tacos") |
| wrong | surely wrong: another month, or about something else |
| not sure | she said so herself |

**For a sharper answer:** attach `truth-test/results/sheet.txt` to your chat with Claude. It has the "can't tell" lines from your messages, without saying who found them. Lines from your notes are never on it. You get marks back, like `1a 4b`:

```bash
python truth-test/run.py --marks "1a 4b"
```

## Where it went wrong

For every question that `start.py` missed, the table says where the right line got stuck: never found, read but not in her best 6, or in her best 6 but not picked. So you know what to fix: the search, the order or the pick.

## The online picker

`python truth-test/run.py --online` also tests every online picker you put a key in for: alone, and together with Qwen. The questions and the best 6 chat lines go there, never your notes. She never does this by herself at night.

## What stays on

Only what **clearly** helps. A small lead can be luck, so it doesn't count.

- `main.py` against `start.py`: luck may only make a gap like that 1 time in 20.
- The switches: 1 time in 180 or less, because there are many of them.
- A switch that wasn't tested stays how it is.
- The 3 rounds and every part of your stack always stay on. She only tells you what the test said, and you decide.

Did she run it by herself? Then nothing is switched until you say **yes** on the morning page.

The result is in `decision-model-branch/settings.json`. To go back:

```bash
python truth-test/run.py --undo
```

## Files

| Address | File | Job |
|---|---|---|
| `R1` | `R1_make.py` | Makes the questions |
| `R2` | `R2_run.py` | Every version answers them |
| `R3` | `R3_score.py` | The score, and could it be luck? |
| `R4` | `R4_learn.py` | Learns the points |
| `R5` | `R5_sheet.py` | The blind sheet |
| `R6` | `R6_ask.py` | Keeps the score, and asks you before switching |
| | `saved.py` | Remembers what the models already said |
| | `run.py` | Runs it all |
| | `test_truth_test.py` | Checks the test itself |
| | `results/` | Your scores and lines. Stays on this PC |

## Good to know

- It can only prove **big** differences. With 100 questions, it finds a version that's 20 better about 7 times in 10. Smaller gains mostly stay "can be luck".
- The learned points are always checked on questions they never saw.
- Your corrections aren't used here. That would be cheating.
- The rules make the questions, so this isn't perfect. But it's the same for every version, so comparing them is fair.
