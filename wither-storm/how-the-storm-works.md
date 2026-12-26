# How the storm works

```
your notes and chats → your words → topics → checks → proof → tools → one action → did it work?
     W1 and W3         F1, L0, F2, F3 L5       L3       L3      L7        L6            L4
                            └──────→ insights → right or wrong?
                                        L8, L9       L4

the storm:
your lines → tunnels → tentacles → judge → boss keeps 3 → more or boring? → trails get warmer or fade
              W12        W4         W6        W7              W7                   W12
```

| Step | File | What happens |
|---|---|---|
| Menu | `M0_menu.py` | 3 steps: what may I read, do you want to help, check and go |
| Browser | `M1_browse.py` | cd, ls and autocomplete in your home folder. Only names |
| Files | `W1_files.py` | finds .md, .txt and .csv, cuts them into lines, leaves private ones out |
| Chats | `W3_chats.py` | your own chat messages and Winter's addresses, opened only for reading. One day is one note |
| Filter 1: private | `preliminary-filters/F1_private.py` | health, food and the body, faith, family, friends: words, then Qwen with 2 hidden test lines. Also for everything she saved before |
| Filter 2: your words | `preliminary-filters/F2_your_words.py` | how you write, learned by counting: capitals, slang, dots, long words. Never what it's about |
| Filter 3: worth it | `preliminary-filters/F3_worth_it.py` | is a line worth an idea, in or out? And are there 2 strong lines that belong together, before anything is made? |
| Time | `L11_age.py` | how old is it, is it still true, and did you say something newer? |
| Lock | `W10_safety.py` | Linux stops her from changing anything outside her two folders |
| Last filter | `W11_filter.py` | takes out passwords and keys. Nothing else |
| Reading | `L0_read.py` | MiniMax reads whole notes: what's yours, what an AI wrote, what you only asked, and your best lines |
| Frame | `M2_screen.py` | how every screen looks |
| Diamonds | `L2_diamonds.py` | only without internet: code sorts and Qwen picks |
| You | `H1_you.py` | only if you want to. Your answer wins, and is saved as "you decided", never as proof |
| Topics | `L5_learned.py` | lines about the same thing get one folder, with a title she makes |
| Checks | `L3_checks.py` | yes / no / unknown questions, each from one exact line |
| Bank | `L4_bank.py` | every line, check, action and score |
| Tools | `L7_tools.py` | a topic with 3 trusted checks is a tool. She picks one, or none |
| Insights | `L8_insights.py` | finds them, throws out the weak ones, writes `insights/` |
| Deep insights | `L10_deep.py` | one subject at a time, from old to new. Code counts the days |
| The 13 battle | `L9_battle.py` | one insight written 13 ways, all games, Elo, and your own picks |
| Boss | `W0_boss.py` | easy, hard or really hard, and the question for Claude |
| Tunnels | `W12_tunnels.py` | near, far and old links between lines, by counting. And the trails |
| Tentacles | `W4_tentacles.py`, `storm_prompt.txt` | 13 moves. Each one walks, reads real lines, and writes one idea on its own branch |
| Judge | `W6_judge.py` | no source no save, your old corrections first, then points and Elo |
| A night | `W7_pick.py` | from start to end, the best 3, going back and comparing |
| Workflows | `L12_workflows.py` | 3 at most, as text, from your biggest subjects. Nothing runs |
| Morning page | `W9_morning.py` | only real lines, no AI |
| 10 against 10 | `W13_ten.py` | the storm against plain search |
| Old against new rules | `W14_compare.py` | the same places, with the rules of v17 and with these |
| Actions | `L6_actions.py` | one action, if it gets through the gate |
| Tests | `L1_past.py` | your later notes are the answer key |
| Graph | `W2_body.py` | her own LadybugDB |
| Two programs | `storm.py`, `worker.py` | storm.py has the key but never opens your files. worker.py opens them but never gets the key |

## Who thinks?
MiniMax reads, sorts, looks for proof, picks tools and writes. Qwen gives the second opinion: does a sentence say more than your line, and would a stranger get the same advice? Without internet or credits, Qwen does all of it, but no insights. Is the money for today used up while she learns? Then she stops and goes on the next day.

An AI can answer in a strange form, like `[2]` instead of `2`. `W5_writer.py` understands those, and skips what it can't use. A strange answer never stops the run, and pages are saved after every topic.

## When is a check trusted?
Fixed rules, no AI:
- **trusted:** another file of yours says the same and none says the opposite, or it worked 2 times more than it failed
- **asleep:** more files say the opposite, it failed 2 times more than it worked, or you said it's wrong
- **on trial:** everything else

One file counts once, and a copy of the same line doesn't count. Her own summaries never count.

## The gate for actions
At least 2 of your lines, one clear step, you can tell when it's done, inside the fence, no made-up prices, no homework like "do research", and it says "you". Then Qwen checks that a stranger couldn't use it too, and a second look checks that it goes on with what you were really doing there. For that she also reads the lines around yours. She gets two tries, and has to be at least 5 of 10 sure.

## The gate for insights
First fixed rules, no AI: is there a real line, whose words is it, a cliche, homework, a guess about feelings, a name or number that isn't in the lines, already told, or already wrong. Then MiniMax judges what's left in a separate question (true, sharp, for anybody?), and Qwen has a say too. Then the 13 battle, and at most 5 stay.

## The 13 battle
1. MiniMax writes the insight 13 ways: a lesson, a warning, a pattern, the opposite, and so on
2. The same gate as above, for all 13. The first sentence has to be the insight itself, so "You asked..." is out
3. What's left plays everyone else. MiniMax sees every pair both ways around, and only a double win counts. Then Qwen judges the best 6
4. Elo: everyone starts at 1000. The games are counted in 40 different orders, because in Elo the last game weighs more
5. The winner has to beat your own plain line, or nothing is shown

Elo finds the best of the 13. It doesn't prove that it's true. That's what the gate is for.

## A copied ChatGPT page
Everything is glued on one line there. It's cut at "You said:" and "ChatGPT said:". Right under "You said:", a line that sounds like you is yours, whatever MiniMax says. And the same chat saved in two notes counts as one place.

Everything that doesn't get through goes in `insights/thrown_out.txt` with the reason.

## How sure?
By counting: how many trusted checks have an answer, and how many of your notes and days the proof comes from. A topic that isn't a tool yet never gets more than 6 of 10. For an insight: how many notes and days it stands on, plus what the judge says.

## The tests
1. She sees only your older notes and says what you'll come back to. She has to beat "whatever was mentioned most". Without useful dates in your files, a random part is hidden instead.
2. Does she pick the right tool, and none when none fits?
3. Blind: her action or one from the same writer without your notes. You choose.

4. The storm against plain search, 10 against 10.
5. 40 made-up lines for the filters. Free.
6. The rules of v17 against the rules of now, from the same 9 places.

## The checklist
**Built:** ☑ safety and the lock ☑ choosing files ☑ you as the filter ☑ learning ☑ what_I_learned ☑ tools ☑ actions ☑ the menu ☑ the 3 tests ☑ trying to edit and delete (it fails) ☑ a planted private note and password (they never leave) ☑ your chats ☑ insights ☑ planted weak ideas (all thrown out, with the right reason)

**Also built, in v16:** ☑ the 13 battle ☑ dates ☑ back buttons ☑ easy / hard / really hard ☑ 3 tentacles ☑ a judge, and the best 3 ideas ☑ morning page ☑ good trails get stronger ☑ go back to any night ☑ 10 storm ideas against 10 plain-search ideas ☑ 13 tentacles, locked until test 4 is won

**New in v17:** ☑ private lines stay on this PC ☑ stricter about what she keeps ☑ questions are no proof ☑ deep insights ☑ every sentence of a storm idea is checked ☑ no idea you already had ☑ no idea without a line of yours

**New in v18:** ☑ the three filters have their own folder ☑ weak lines are stopped before anything is made ☑ 2 strong lines that belong together ☑ one bad sentence isn't the whole idea ☑ typing mistakes in names are fine ☑ stricter about health, also in the thrown-out list ☑ what day it is, old and new, "was true, not anymore" ☑ tests 5 and 6

**New in v19:** ☑ old lines wait for your yes ☑ she starts in your biggest subjects ☑ 'check this first' isn't an idea ☑ workflows as text ☑ test 6 says why

**Not proven yet, on real notes:** ☐ how well Qwen picks what's worth it ☐ if the workflows are any good ☐ now against v17 (test 6) ☐ how many private lines Qwen misses ☐ test 1 ☐ test 2 ☐ test 3 ☐ test 4
