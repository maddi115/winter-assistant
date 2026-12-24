# The tiny judge

It gets 8 numbers for each address, **never your words**, and gives every address a %. Off until the truth test shows it clearly helps and you say yes.

| Address | File | Job |
|---|---|---|
| `J1` | `J1_numbers.py` | The numbers behind each address |
| `J2` | `J2_judge.py` | One % for each address |
| `J3` | `J3_practice.py` | Practice, with the questions of the truth test |
| `J4` | `J4_decide.py` | Sure: done. Not sure: Qwen picks from the best 6 |

- It only puts lines in order. When to say "not sure" stays with `S4`.
- The steering wheel still checks every line.
- Before any practice it does exactly what the small reading model says. If it breaks, that order counts too.
- The % is its share of the votes among the lines she read. The right line may not be one of them.
