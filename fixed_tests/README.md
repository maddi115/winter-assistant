# Fixed tests

Known right answers, scored **by type**, so Winter never grades herself.

| File | What it does |
|---|---|
| `label_answers.py` | you give the real answers, one key each |
| `score_chat.py` | is Winter right about you? |
| `score_coding.py` | writes code for 15 tasks, runs it, scores it |
| `scoreboard.py` | every saved run side by side |
| `coding_tasks.py` | the 15 tasks |

## What the scores mean

- **right**: correct
- **healed**: broke once, got the exact error, fixed it (the instant potion)
- **caught / missed**: not answered, but she knows it. Safe.
- **SILENT WRONG**: sounded right and wasn't. The worst one. Get this to zero first.
- **look**: she chatted freely instead of using your messages. Read it yourself.

## Coding types

- **write**: make a new function
- **fix**: find the bug
- **edit**: change one thing, leave the rest alone
- **files**: more than one file
- **rules**: several rules at once

## The slow regeneration rule

1. Run the tests before a change.
2. Make the change.
3. Run them again.
4. If it says **WORSE**, don't keep it, even if the total went up.

Never put these questions or tasks into prompts, templates or training data.
With 3 tasks per type, a change of 1 can be luck. Look for the same change twice.
