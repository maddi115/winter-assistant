# What we tested, in words

Every test gets its own file: what we asked, what came out, and what we decided. The code of the tests is somewhere else, and every file says where.

| When | Test | What came out | File |
|---|---|---|---|
| 2026-12-24 | Does Qwen pick better if he may think first? | No. Same picks, about 50 times slower. Thinking stays off | [qwen-thinking.md](qwen-thinking.md) |
| 2026-12-24 | Why did one pick take 39.5 seconds? | He didn't fit on the graphics card. Alone on it: 0.5 seconds | [qwen-speed.md](qwen-speed.md) |

The scores of the truth test (your real questions) are in `CONTEXT.md`, part 7.

**A new test?** Copy the parts of `qwen-thinking.md`: the question, how, the results, what it means, what it doesn't prove. Add a line to the table. Only made-up lines in here, never real chats.
