# Findings and comparisons

*Last updated: 2026-12-24, v10.1*

The scores below are from tests with a shaky judge, so they're hints. The truth test (`python truth-test/run.py`) replaces them: it uses rules instead of a judge.

## Problems found, and what fixed them

| Problem | Where it was | Fixed by |
|---|---|---|
| "how do you feel about soda?" got no answer | `brain/thalamus.py` took it for a how-to question, like "how do i boil eggs" | It counts as a question about you now |
| "how do you feel about pizza?" found "i feel you" | `brain/thalamus.py`: the word search used "feel" and "opinion" as the topic | Only "pizza" is searched now |
| "The only yogurt I eat is." | You sent it in two messages | `healing/H1_finish.py` puts the second one behind it |
| One-word messages can't be found ("kombucha") | Winter's importer leaves them out | `H1` reads them from your real chat file |
| "hello" got a line to someone else | Winter's importer leaves out one-word messages, so all your real hellos were missing | `talk/C1_kinds.py` takes them from the chat file |
| "bow wow" got a line that only had "wow" in it | Any line that shared one word could be a reply | `talk/C2_nothing_new.py`: a reply may not bring up something new |
| Typing `k4` was small talk | `S1_route.py` only knew whole sentences | A typed address runs the tool |
| "do you like soda or something" was soda against something | Winter's own rule for "this or that" takes every "or" as a choice. `S0_question.py` takes the loose words off first | "did you go to the beach or something" could even get "Something, for sure" |
| "**so** do you like soda" didn't use your stack | `brain/thalamus.py` only saw a question if it came first. With any word in front it was small talk | `S0` finds the question behind "so", "hey", "ok but" and 100 others |
| "do you like soda tho" was about "tho" | `answer_checker.py` takes the last word as the topic | `S0` takes "tho", "bro" and "lol" off the end |
| "whens your bday" got a hello | `talk/C1_kinds.py`: "bday" looked like a typo of "gday" | A message with a question word in it has no small talk typos |
| "how are you" searched all your messages | `S1_route.py`: every "you" was a question about you | It's small talk now |
| "on july 15" wasn't a date | `brain/thalamus.py` only knew whole months | It knows single days |
| "how many times did i say lol" missed most of them | It only counted what Winter keeps, and she leaves out one-word messages | The tools count every message in the file now |
| Long messages in a list were "not proven" | The tools cut them off in the middle | They show the whole message, or one whole sentence of it |
| "in july" could find nothing | It always meant the newest July, even if you said nothing in that one | Without a year, it's the last July you said something in |
| "always" was one of your topics | `words.py`: it was counted as "alway" | That form is on the list too |
| Every answer timed out | Dory and Winter were both on the graphics card | She tells you, and the truth test won't start then |

## The short version of the older tests

1. **Pulling from many searches and picking the best works.** The brain finds 63 right memories. The best single search finds 46.
2. **The 3-vote picker helps.** Adding it to the brain gives 71, the best score so far.
3. **The reranker matters most.** Without it, the brain drops from 63 to 41.
4. **The cabinet and stasis formula made no clear difference** in that small test. Since v10 your cabinet and your stasis gate are on anyway: it's your stack, and the truth test shows what each part is worth.
5. **Turning everything on isn't best.** The whole design together scored 63, below the brain with only 3 votes added (71).
6. **The judge is shaky,** so these are good hints, not proof.

---

## Memory: which setup finds the right messages?

40 questions, 3 memories each, so 120 is the top score.

| Setup | Right memories | Questions answered | First one right |
|---|---|---|---|
| **Brain + 3 votes** | **71** | not shown | not shown |
| Brain today (before v3.5) | 63 | 31 | 24 |
| Whole design together | 63 | **33** | **29** |
| Vector database alone | 46 | 30 | 17 |
| Winter's search today | 44 | 29 | 22 |
| Winter's full answer today | 41 | 28 | 25 |
| Graph database alone | 31 | 19 | 11 |

- **Winter's full answer is better than 41 looks.** She can answer with fewer than 3 memories, which lowers that column. On "first one right" she got 25, about the same as the brain's 24.
- **The whole design is best at getting the first one right** (29). It ties on total memories.

### Adding one part

| Part added to the brain | Score | Change | Decision |
|---|---|---|---|
| 3 votes | 71 | +8 | ✅ helps, on |
| Stasis merge | 65 | +2 | can't tell, off |
| Cabinet | 64 | +1 | can't tell, off |
| Stasis final | 61 | -2 | can't tell, off |

### Taking one part away

| Part removed | Score | Change | Decision |
|---|---|---|---|
| Reranker | 41 | -22 | ✅ keep |
| Context keys (moments) | 57 | -6 | ✅ keep |
| Graph vote | 60 | -3 | can't tell |
| Graph tune-up | 62 | -1 | can't tell |
| Time search | 63 | 0 | can't tell |
| Rare words | 64 | +1 | can't tell |

A change smaller than 5 is treated as luck.

### How the brain changed

| Version | Brain | Winter's search | Vector | Graph |
|---|---|---|---|---|
| v3.2 | 50 | 45 | 43 | 33 |
| v3.3 | 63 | 44 | 46 | 31 |
| v3.5, 3 votes on | 71 | 44 | 46 | 31 |

v3.2 to v3.3: the reranker now reads every question. The judge also got stricter, so v3.2 isn't a perfect match.

---

## Coding: 15 tasks

| Setup | Right | Silent wrong | Tokens per right answer |
|---|---|---|---|
| Qwen 9B | 12 | 3 | 383 |
| Qwen 4B | 11 | 2 | 543 |
| Qwen 9B, clearer wording | 13 | 1 | 454 |
| Qwen 9B + rule checker | **14** | **0** | 1430 |

The checker caught one silent mistake, but used about 3 times more tokens. One extra task could be luck.

## Chat: 50 questions

| Setup | Right |
|---|---|
| Winter | 49 |
| Winter + answer checker | 49 |

No difference. Only 5 of the 50 used your own answers, so this test is too easy.

## Dory

| Setup | Right | Silent wrong | Time for all 15 |
|---|---|---|---|
| Dory, 2 loops | 12 | 2 | 46s |
| **Dory, 2 loops + thinking** | **15** | **0** | 1217s (shared the GPU with Winter) |
| Dory, 4 loops + thinking | stopped, not needed | | |

Qwen's best alone is 13. One run each, so this needs a repeat before Dory gets the job.

Setup: The first build stopped after 48 minutes because an older compiler (g++ 9) crashed on one file. A newer one fixed it and kept the finished work.

---

## Joined Winter (v3.6), 30 new questions

**No score we can trust yet.** The new local judge agreed with your picks on 12 of 24 lines, the same as a coin flip. It said "i like kombucha more" isn't an opinion about kombucha.

- What the table said: first one right, Winter 3, joined 5, brain alone 11. Don't use these numbers.
- Real problem 1: the checks threw out good lines, like "i rather drink water" for what you drink when thirsty. Fixed in v3.6.2.
- Real problem 2: the reranker sometimes likes a line that only repeats the topic ("i wonder what happened over the weekend").
- Next: Claude judges from a blind sheet, which doesn't say who found each line.

---

## How much to trust the memory scores

- **The judge matched your answers on 11 of 22 lines.** Many of those were picked because they were hard, but it's still low.
- **It accepts some wrong lines.** It counted the same "looks great" line as an opinion on Linux and on Red Bull, and counted Waymo as an operating system.
- **The blind check is tiny.** You said yes to 1 of 2 lines only the brain found, and 0 of 5 that only Winter's search found.
- **3 votes was picked using these same 40 questions.** It needs to win again on new ones.

## What still fails

- "What games do you play?" still misses Valorant, even with the cabinet built. Claude guessed the cabinet would help most. That was wrong.
- "What did you eat in July 2025?" found nothing.

## What to do with this

1. Keep the reranker, context keys and 3 votes.
2. Leave the cabinet and stasis off. Find out why the cabinet missed Valorant before dropping it.
3. Fix the judge before trusting small differences.
4. Build v3.6: Winter's answer first, with the checker on top.
5. Test the winner on new questions.

---

## The log of the first tests

## Problems found, and what it was

| Date | What you saw | What it was |
|---|---|---|
| 2026-12-23 | "llama-server is open in another window", but nothing was | Newer Ollama versions run Qwen in a program called `llama-server`. She thought it was Dory. Fixed in v5.1 |
| 2026-12-23 | Reading the notes hung for 15 minutes, without a counter | For every note she looked on the disk if all the other notes were still there. A Windows drive is slow at that from Ubuntu. Now she looks once. Fixed in v6.1 |
| 2026-12-23 | Reading the notes got slower and slower at the end | Some files hold data or code: pieces of tens of thousands of characters without a space. The model got all of it. Now those are left out, and one piece is 2,000 characters at most. Fixed in v7.1 |
| 2026-12-24 | "Object of type Pick is not JSON serializable" at the end of the truth test | In one version your notes may answer too. When a note won, the blind sheet couldn't be saved. The score was already saved by then. Fixed in v7.2, and lines from your notes never go on that sheet |
| 2026-12-24 | "what did you buy?" got a line with "buy" in it, about someone else | She looked for the word "buy", and you typed "bought". Fixed in v8 |
| 2026-12-24 | "any projects u working on?" got a line that only said she's working on it | Nothing checked if a line says something. She does that herself now. Fixed in v10 |
| 2026-12-24 | Half sentences in an answer | Only a few kinds of cut-off sentences were known, and one without a second half was still shown. Fixed in v10 |
| 2026-12-24 | A saved AI chat from a note was used as your words | Notes were never checked for that. Fixed in v10 |
| 2026-12-24 | The engine used only a part of your stack | My mistake. The 60/40 ranker, Hopscotch, the "only about myself" check and your stasis gate were left out, and I hadn't told you. Since v10 all of it is on the pile |
| 2026-12-24 | 3 things you never talked about got a random line | The words of the question matched a little, and that was enough. Now a word you never used needs a really good line. Fixed in v8 |

## Your 60/40 ranker as evidence (public chats, 2026-12-24)

1,328 questions about what one person said, on public chats. No reranker and no AI, only the search.

| Which line comes first? | Right one first | In the best 6 |
|---|---|---|
| Vector alone | 15% | 40% |
| Gradient alone | 36% | 45% |
| Vector + gradient, merged | 30% | 59% |
| **Your 60/40 ranker on top** | **44%** | **69%** |

That's not luck (218 questions better, 37 worse). So it belongs in the evidence. These aren't your own messages, so on your PC the numbers will be different.

## v8 on your own messages (2026-12-24)

| 100 questions | Right | Wrong | Not sure |
|---|---|---|---|
| `main.py` | 46 | 9 | 10 |
| `start.py`, v7.1 | 53 | 4 | 9 |
| **`start.py`, v8** | **64** | **1** | 6 |

In 23 of 36 misses a right line was already in her best 6, but not picked. That's why v9 can use a stronger picker. These questions were seen before v8 was built, so the size of the jump isn't proven.

## The first real score (v7.1, 2026-12-24)

100 questions from your own messages. "With reading" = Claude also read the lines the rules can't judge. He could see which version gave which answer, so it isn't a blind check.

| | Right | Wrong | Right, with reading |
|---|---|---|---|
| `main.py` | 46 | 9 | about 54 |
| `start.py` | 53 | 4 | about 67 |
| `start.py` without Qwen | 53 | 1 | - |

<details><summary>Every early score, and what we learned from it</summary>

| Date | Model | Test | Right | Healed | Silent wrong | Tokens per right answer |
|---|---|---|---|---|---|---|
| 2026-12-23 | Qwen3.5-9B | Coding | 12/15 | 0 | 3 | 383 |
| 2026-12-23 | Qwen3.5-4B | Coding | 11/15 | 1 | 2 | 543 |
| 2026-12-23 | Qwen3.5-9B, new wording | Coding | 13/15 | 0 | 1 | 454 |
| 2026-12-23 | Qwen3.5-9B + rule checker | Coding | 14/15 | 1 | 0 | 1430 |
| 2026-12-23 | Qwen3.5-9B | Chat | 49/50 | - | 0 | - |
| 2026-12-23 | Qwen3.5-9B + answer checker | Chat | 49/50 | - | 0 | - |

**What we learned**

- The 9B's potion never ran. All 3 of its wrong answers passed the checks it could see, so there was no error to send back. That's why v2 adds the rule checker.
- The 4B used more tokens than the 9B, because it needed more retries.
- Both models failed `fix_shared_list` and `files_setting` without knowing it. A fallback can't fix that.
- Two tasks had unclear wording (`write_duration`, `files_setting`). Fixed in v2, so their old scores aren't compared with new ones.

- v2: the rule checker fixed one silent wrong and spoiled nothing. It needs more runs to be sure.
- v2: the chat score looks better than it is. Only 5 of the 50 questions used your own answers.
- The embedding model was loading with the wrong setting, so questions didn't line up well with your messages. Fixed on 2026-12-23. The chat test needs a new run.

- v3: all 7,850 messages got an address, and every one opened the right words in the real file.
- v3: the reranker works (good match 0.83, bad match 0.01).
- v3.1: the best matches were being pushed down by their own graph links. Fixed, and there's now a test for it.

- First switch-off test (12 questions, picked by hand): the brain and Winter's normal search **tied**, 6 questions out of 12 each. No part clearly helped yet.
- That test was too small and too strict: with one pick per question, the best possible score was 12.
- 8 of the 12 took the easy path. Agreeing on a topic isn't the same as answering, so the conflict alarm is now tested too.
- Winter doesn't know that Valorant is a game, so "what games do you play?" misses it. The cabinet might fix that in v3.5.

- Second switch-off test (40 questions, picked by the 9B): with the reranker on every question the brain found **63** right memories. Winter's normal search found **45**, and the vector database alone **43**.
- Skipping the reranker on "easy" questions dropped that to 50, so the shortcut is gone.
- The AI found 8 of the 9 memories picked by hand, but it says yes too easily: you agreed with only 1 of the 15 lines it asked about. In v3.3 it has to prove every yes, and there's a blind check (`--check`) to see if the lead is real.

- Third switch-off test (v3.3, after the AI had to prove every yes): the brain found **63** right memories, the vector database alone 46, and Winter's normal search 44. The brain's first result was right 24 times out of 40, against 22.
- Biggest helps: the reranker (+22) and context keys (+6). Rare words, time search and the graph tune-up made no clear difference on these questions.
- The judge is still shaky. It agreed with the hand picks on 11 of 22 lines, though most of those were picked because they were hard to decide.

</details>
