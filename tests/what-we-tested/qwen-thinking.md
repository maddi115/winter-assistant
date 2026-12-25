# Does Qwen pick better if he may think first?

**2026-12-24. Answer: no. Thinking stays off.**

## Why we asked

Thinking has been off since the first version of Winter (`"think": false` in `config.json`). Nobody had tested if that was right.

## How

- 12 made-up questions, each with 4 made-up chat lines. For 2 of them, no line was marked as right
- Qwen gets the same instructions as in Winter, and picks a number
- Once with thinking off, once with thinking on
- `qwen3.5:9b` on an 8 GB graphics card (RTX 3050), with Winter closed

Run it yourself: `python checks/my_pc.py --think` (20 seconds to think), `--think 10` (10 seconds), `--think 0` (no thinking, takes a few seconds). The questions are in `checks/my_pc.py`.

## Results

| Test | Right | One pick | No answer |
|---|---|---|---|
| Thinking off (all 4 runs the same) | **11 of 12** | **0.4 s** | 0 |
| Thinking, no time limit | 10 of 12 | 46.2 s | 1 |
| Thinking, 20 seconds at most (first run) | 11 of 12 | 20.3 s | 0 |
| Thinking, 20 seconds at most (second run) | 11 of 12 | 20.0 s | 0 |

With the time limit he was cut off 10 of 12 times, and then had to pick. In the second run we saw every pick: thinking on and off picked the same on all 12.

**The one he missed:** "do you have a pet?" He picked "i want a cat one day". The test wanted "none of them fits". That's strict: it's a pretty good answer.

## What it means

- Off is just as good here, and about 50 times faster
- The time limit works: he stops, and still picks
- He got "do you like olives?" right, with the line "i had olives before and it tasted awful". So he can pick that kind of line. The open bug in `CONTEXT.md` (she says "not sure" to a line like that) is probably in the steps around him, not in his pick

## What it doesn't prove

- It's 12 questions, and they were easy for him. 1 more or less is luck
- They're made up. It says nothing sure about real chats
- Not tested: really hard questions, and picking a tool
