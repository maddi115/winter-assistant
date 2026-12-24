# Who picks

**MiniMax M3**, **Span-02** or **your own service**, together with Qwen or alone. All of them only pick a number. The words on screen always come from your own file.

Type `/picker` in the chat. Move with the arrows, press Enter. No key yet? You paste it right there, hidden, and she tries it with a made-up question first.

| In the chat | What happens |
|---|---|
| `/picker` | The menu. `K` puts in, changes or removes a key |
| `/picker minimax` | MiniMax and Qwen pick together. Tab fills in the name |
| `/picker minimax alone` | Only MiniMax |
| `/picker qwen` | Everything stays on this PC |
| `k13` | The history of every pick and every check |

## Two pickers, one pile

They get the same lines with the same evidence, at the same time, and never see each other's pick.

| They pick | Then |
|---|---|
| the same line | that's the answer |
| different lines | the evidence bar decides |
| only one picks | it counts if the bar is at least half full |
| both say none | she looks again, in a new way |

If they didn't agree, the answer is checked once more (`H4`).

## Your own service

"Other" in the menu takes any service that works like OpenAI's: OpenRouter, Groq, DeepSeek, Mistral, or a model on this PC with LM Studio. You type the address, the model, the price and the key. Take a model that doesn't think first: those are slow and cost more.

## What goes online

Your message and the few chat lines she can pick from (6 at most for a question), with @names swapped for @a and @b. A picked line can go a second time, to check it. Also the words of a message that may need a tool (not with Span-02).

**Never:** your notes, private topics, passwords, keys. If one of those is on the pile, Qwen picks alone. Homework and autonomous mode always use Qwen.

A name without an @ isn't swapped. The services have their own rules about what they keep.

## If something goes wrong

No internet, no credits, or $0.50 used today (all services together): Qwen goes on alone, and `/details` says why. An answer that isn't a number is thrown away.

| Address | File | Job |
|---|---|---|
| `P1` | `P1_choose.py` | Who picks, and what never goes online |
| `P2` | `P2_minimax.py` | MiniMax M3 |
| `P3` | `P3_span.py` | Span-02 |
| `P4` | `P4_history.py` | The history: who, which address, tokens, cost |
| `P5` | `P5_both.py` | Two pickers together |
| `P6` | `P6_other.py` | Your own service |

Your keys are in `decision-model-branch/.env`, only on this PC. Without the chat: `python decision-model-branch/add_key.py minimax`, and `--delete` to remove it.
