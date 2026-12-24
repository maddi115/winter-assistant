# The truth steering wheel

Winter suggests an answer. The wheel compares it to the real source. **There is no AI in here.**

## Start

```bash
python decision-model-branch/start.py
```

That's everything together. `python truth-steering-wheel/chat.py` is only the wheel, without the engine. `python main.py` is still the normal Winter. Nothing of hers is changed.

## What you can type

| Type | What happens |
|---|---|
| `that's wrong` | She stops using that line for that question, and offers others |
| `wrong 2` | Only line [2] is wrong |
| a number, or an address like `0x01:0C35` | That one is the right answer |
| `none` | None of the lines she offered are right |
| `that's right` | She answers with that line next time |
| `undo` | Takes back your last correction |

See them all, or remove one:

```bash
python truth-steering-wheel/T5_answer_key.py
python truth-steering-wheel/T5_answer_key.py --remove 2
```

## What the wheel says

| On screen | Meaning |
|---|---|
| ✅ proven | You told her this is the right one, it's a saved fact that matches, or a tool counted it |
| 🟡 best pick, not proven | The words are really yours, but nothing proves it's the best answer |
| ↩ steered away | A line was thrown out, and it says why |
| 🛑 not sure | Nothing got through |

## Files

| File | Job |
|---|---|
| `T0_wheel.py` | Runs the checks and steers. 2 tries, then "not sure" |
| `T1_quote.py` | Are these really the words in the chat file? |
| `T2_date.py` | Is it from the time the question asked about? |
| `T3_fact.py` | Is a saved fact still what `memory.txt` or `config.json` says? |
| `T5_answer_key.py` | Did you already correct this one? |
| `T6_private.py` | Is anything private showing? |
| `T7_tool.py` | Is this really what the tool said? |
| `marks.py` | The 3 things a check can say |
| `sources.py` | Opens the real files. It only reads |
| `chat.py` | Winter with the wheel on |
| `test_wheel.py` | Checks the wheel itself |

There is no `T4`: that was for code, and local coding is on the bench.

## Rules

1. Real words are never enough to be "proven". They prove you said it, not that it answers the question.
2. `CAN'T CHECK` is never treated as a match.
3. A check that breaks counts as `CAN'T CHECK`.
4. Your correction beats a date. Private beats everything.
5. Your corrections stay in `answer_key/` on this computer. GitHub never gets them.

## Good to know

- A corrected question has to be the same question. "yo what games do u play" and "what games do you play?" are the same. "What do you play?" is not.
- When Winter's own search finds nothing, she can still say "I've never said that". That's her old line, and it only means she didn't find it.
- To remove all of this, delete the `truth-steering-wheel` folder.
