# Winter's own time

She picks one small job, checks it, writes it in her diary, and rests.

## Autonomous mode

Type `/auto` in the chat, or just quit it. She goes on in the same window:

1. **New notes**, if you changed any. Only the new pieces go through the model
2. **The truth test**, if it wasn't done yet or the engine changed. It stops when you're back, and goes on from there next time
3. **Homework:** questions that went wrong, tried again
4. **Her own jobs**, one every 20 minutes

| You do | What happens |
|---|---|
| Enter | Back in the same chat, with her morning page on top |
| Ctrl+C | She stops and sleeps |
| Close the window | Everything in it stops |
| Type to Winter in another window | The test pauses until you're away again |
| Play a game | She waits |

If the test shows that something clearly helps, she **asks** before it's switched on: yes or no.

## Start and stop

```bash
python autonomous/night.py
python autonomous/start.py
python autonomous/stop.py
python autonomous/start.py --once
```

`night.py` is autonomous mode without opening the chat first. `start.py` does only her jobs, and waits until you're away for 10 minutes. `--once` does one job right now. `--every 30` changes the minutes between jobs, `--jobs 4` the most jobs in a day.

What she found is shown the next time you open her: `python decision-model-branch/start.py`

## One round

```
A1 wake      are you away? is the PC free?
A2 choose    one job, by real numbers: curious, bored, energy
A3 do        with a time limit
A4 check     every quote goes through the steering wheel
A5 diary     only what got through
```

While she works you see one moving line.

## Her jobs

| Job | What she does |
|---|---|
| `prompter` | Takes an idea you really had, finds your other lines about it, and puts them in a form you can paste into Claude or ChatGPT |
| `curious` | Truth against truth: finds two messages where you said the opposite, and asks which is true now |
| `this_day` | Something you said on this day, months or years ago |
| `connect` | Two memories from very different times that share a rare thing |
| `patterns` | What you talk about more, less, or stopped talking about |
| `ideas` | Old ideas from your chat messages. Not from your notes |
| `checkup` | Is anything about herself broken or out of date? |

When you answer her question with `1` or `2`, it goes in the answer key. So she really learns from it.

## The prompter

A prompt is a fixed form with your own lines in it, word for word. Qwen only picks numbers: which idea, and which lines belong to it. She never sends a prompt anywhere.

| You type | What happens |
|---|---|
| `copy` | It's on your clipboard |
| `better` | Another form for the same idea |
| `no` | Not this one again |
| `prompts` | All of them. `prompt 2` opens one |

Forms you copy often come first the next time. They're plain text files in `forms/`: change them, or add your own with `title:`, `words:` and a place for `{lines}`. All prompts are also in `her_space/prompts.md`.

## What she can't do

These aren't promises, they're blocked in `cage.py`:

1. Write, change or delete anything outside `her_space/`
2. Go online. She can only talk to Ollama
3. Start other programs, except the one that reads the graphics card
4. Open the cage again

`night.py` and homework aren't in the cage, because they have to start programs and load the search models. Homework only writes in `her_space/`.

It covers everything Python does. It can't see inside compiled libraries, so everything is loaded before the cage closes, and her jobs only read.

## What stops her

- You type something to Winter: she stops, even in the middle of a job
- `stop.py`, or Ctrl+C
- A job takes longer than 3 minutes
- A game or another Winter program is using the PC: she waits
- 8 jobs in a day

## Good to know

- Everything she tries is in her own step log. Type `own` in the chat to see it.
- Nothing she writes is made up. A note is real messages, real counts and fixed words.
- She never brings up illness, death, pain and other hard things by herself. You can still ask about them.
- She only works while her window is open. Closing it stops her.
- `her_space/` stays on this PC. `diary.md` is the one for you to read.
- To make her forget her own time, delete `her_space/`.
