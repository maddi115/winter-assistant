# Test stack (experimental)

This is an experiment, not the final Winter stack. A part stays only if the fixed tests show it helps.

**Status:** ✅ working · 🟡 partly there · ⬜ not built yet

*Last updated: 2026-12-23*

---

## Core stack

1. 🟡 **Typed IR + constrained output:** the model picks from fixed actions, so it can't write a broken format.
   - *Now: only the quote picker is limited to a fixed format.*
2. ⬜ **Rust verifier:** blocks bad actions and says exactly what broke. It also limits search depth and result size.
3. ⬜ **LoRA fine-tuning:** teaches Qwen your format using checked examples.
4. 🟡 **Router + templates:** known questions use little or no AI. Results are cached by IR, schema version and data version.
   - *Now: the router and reply templates work. No cache yet.*
5. ⬜ **Prefix caching:** fixed instructions first, question last.
6. 🟡 **Schema slicer + evidence packer:** sends only the facts needed, with source IDs.
   - *Now: the evidence packer works. No schema slicer yet.*
7. ✅ **Code-written answers:** built from real records by the transport model.
8. ⬜ **Qwen3.5-4B:** the main model, with thinking off.
   - *Now: the 9B is doing this job.*
9. ✅ **LadybugDB or Relate:** one graph store, with built-in vector search.
   - *Now: LadybugDB holds the graph. LanceDB does the vector search.*
10. ⬜ **CocoIndex:** keeps the data fresh.
11. ⬜ **SQLite or DuckDB:** exact lookups, if needed.
12. 🟡 **Qwen3.5-9B:** the fallback.
    - *Now: it's the main model, so there is no fallback yet.*

---

## Self-healing (the regeneration potion)

### Instant potion, during one task

1. 🟡 The verifier reports what broke.
   - *Now: running the code gives the exact error, in the coding test only.*
2. ⬜ Code fixes it if that's safe.
3. 🟡 If not, Qwen repairs only the broken part, once.
   - *Now: works in the coding test only.*
4. ⬜ If it still fails, the 9B tries.
5. 🟡 If that fails, stop and say so.
   - *Now: works in the coding test only.*

### Slow regeneration, over time

1. 🟡 Log every failure.
   - *Now: failures in the fixed tests are saved.*
2. ⬜ Confirm the fix really works.
3. ⬜ Turn it into a template, test or training example.
4. 🟡 Update Winter only if her test results improve.
   - *Now: the scoreboard says BETTER, SAME or WORSE. You decide.*

---

## Protection

- 🟡 Questions can't change your data. Writes go through their own checked path.
  - *Now: your messages are only added by the import tool. No checked path yet.*
- ⬜ Winter can't edit her own verifier.
- ✅ Answers are checked against the evidence.
- 🟡 A test set, token logs and your corrections catch the hidden mistakes.
  - *Now: the test set works. Tokens are only counted in the coding test.*

---

## Added for coding

1. ⬜ **File finder:** sends only the files that matter.
2. 🟡 **Run and check:** real errors trigger the instant potion.
   - *Now: works in the coding test only.*
3. ⬜ **Git checkpoint:** if healing fails, she undoes the change.
4. 🟡 **Big online model:** the last try after the 9B, before she stops.
   - *Now: the coding test can use OpenRouter. Winter can't yet.*
5. ⬜ **Rule checker:** turns each rule in your request into a small test before she says "done".
   - *New idea, from the first test results.*

---

## Build order

1. 🟡 Test set and logging
2. 🟡 Database schema and data loading
3. ⬜ IR, verifier and Qwen3.5-4B
4. 🟡 Instant potion and 9B fallback
5. 🟡 Coding parts **← we are here**
6. 🟡 Prefix caching, router, templates and slicer
7. ⬜ CocoIndex
8. ⬜ Fine-tuning and slow regeneration

We're doing the coding parts early. Self-healing needs real errors, and running code gives us those.

---

## Test results

| Date | Model | Test | Right | Healed | Silent wrong | Tokens per right answer |
|---|---|---|---|---|---|---|
| 2026-12-23 | Qwen3.5-9B | Coding | 12/15 | 0 | 3 | 383 |

**What we learned:** the potion never ran. All 3 wrong answers passed the checks the model could see, so there was no error to send back. That's why the rule checker is next. Two of the 3 tasks also had unclear wording that needs fixing.
