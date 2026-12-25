# Why did one pick take 39.5 seconds?

**2026-12-24. Answer: Qwen didn't fit on the graphics card.**

## How

`python checks/my_pc.py`, twice, on an 8 GB card (RTX 3050). Before the second time, Winter was closed and Qwen was taken off the card with `ollama stop qwen3.5:9b`, so he loaded fresh.

## Results

| | How much of Qwen was on the card | One pick |
|---|---|---|
| First time | 72% | 39.5 s |
| Loaded fresh, with Winter closed | **100%** | **0.5 s** |

Everything else was fine both times: all 69,763 addresses showed the right words, and the graph, the cabinet and the notes were there.

## What it means

- What doesn't fit on the card runs on the processor, and that's much slower
- Winter's two small models (they read and rank the messages) use the same card. One of them is loaded before Qwen, so he gets what's left

## What it doesn't prove

- How long a pick takes while Winter is open. We only measured with her closed
- Why it was as slow as 39.5 s. A whole answer in Winter took 5.1 s that same day

## What went wrong after it

The PC check left all of Qwen on the card. Winter was started 2 minutes later, her small models didn't fit (`CUDA out of memory`), and she started without her messages. Since v11 the check takes him off when it's done, and Winter takes him off before she starts if there's too little room (`decision-model-branch/room.py`).

## Not built yet

Moving the two small models to the processor, so Qwen has the card for himself. It needs a speed test first: searching could get slower.
