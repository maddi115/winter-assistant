# Please read

**What this is:** Winter reads files you choose, or your own chat messages. She learns from them, and turns that into insights and things you can do. Type `/witherstorm` in Winter, or `/ls` to go straight to your files.

**Your files are safe.** The part that reads them is a separate program that locks itself first, with a lock built into Linux. It can look, but it can't change, move or delete your files. If the lock doesn't work, she reads nothing.

**She has her own LadybugDB.** It's `storm_data/storm.lbdb`. Winter's own graph (`graph_db/`) is never opened or changed by the storm.

## Selecting files
You start in your home folder. Arrows and Enter walk around, **Space** selects, **a** selects everything here with subfolders, and **h** only the files right here. **?** shows all keys. Typing works too, and Tab fills in the best match:

| Type | What it does |
|---|---|
| `ls`, `cd notes`, `cd ..`, `cd` | walk around |
| `pick van.md`, `pick *.md`, `pick all`, `pick here` | select |
| `unpick van.md`, `picked` | take it off, or see what you selected |
| `find photo` | search by name |
| `go` | done, go to step 2 |

It only looks at names, and it knows no other words, so `rm` does nothing.

## The three filters
They're in `preliminary-filters/`. A line has to get through all three before anything is made from it.

1. **Private?** Then it stays on this PC.
2. **Your words?** What an AI wrote never counts as yours.
3. **Worth an idea?** Your projects, plans, problems, work and lessons are in. Snacks, movies, chores and small talk are out. Not sure = out.

Qwen picks number 3 on this PC, once for every line, and it's free. Then she needs **2 strong lines** from different days or notes that belong together. Not enough? Then she makes nothing, and MiniMax isn't asked.

Nothing is deleted. `/witherstorm` > **Left out** shows what's out, and you can put a line back. Your pick wins. There's also "Check 20 of her picks".

## Old things
She knows what day it is. After 3 months (Settings > Old after) something may not be true anymore:
- An old insight says so: `[from July 2025, may not be true anymore]`. A lesson doesn't get old.
- **Was true, not anymore** is the third button, next to right and wrong. It moves to **Back then**.
- Did you say something newer? Then the newest counts.
- Advice never stands on old lines only. An old storm idea comes back as a question.
- **Still true?** in the menu asks you about old plans, one at a time. Yes = she uses it like you said it today.

## What stays on this PC
Health, faith, family, and the private lives of your friends never go to MiniMax.

1. Clear words, like "my mom" or "surgery", are stopped by code
2. Qwen reads the rest **on this PC** and looks at what it means. Not sure? Then it stays home
3. In every pile there are 2 made-up private lines he has to find. If he misses one, his answer doesn't count
4. Right before sending, the words are looked at once more

The first time takes a while, because Qwen reads everything. After that he only reads what's new. What he let through before v18 is checked once more, with stricter rules, and private lines aren't sent again. **What already went online before can't be taken back.** You can see it in Settings > What MiniMax saw.

Qwen can still miss one. That's why there are four steps, and not one.

In a pasted chat, only your part is checked by Qwen. What an AI wrote there is checked by words.

## Your chat messages
Learn > My chat messages. She takes them from the chat file Winter already uses. Only what **you** typed counts, and one day counts as one note. The @names of others are swapped for "@someone" before anything goes online.

## Insights
Short ones in `what_I_learned/insights/`: the address, then 2 or 3 sentences. `ALL.txt` has all of them, the newest on top. At most 5 new ones each time.

```
@winterInsights [0x02:3C10 · startup notes.txt, line 88]
made Fri Dec 25 2026, 6:01 PM · won 11 of 12 · Elo 1184
Charge first, build second. ...
```

- Type the address in Winter, and she opens the real line. No address? Then Winter doesn't know that note yet, so she shows the file and the line.
- **The 13 battle.** She writes every insight 13 ways, and those play each other two at a time. Elo, the points system from chess, keeps the score. Only the winner is shown, and it also has to beat your own plain line. All 13 are in `insights/battles/`.
- **Pick a side** in the menu: you play too, like Facemash. Your pick counts double, and she learns your taste.
- `[from an AI, not checked]` means: an AI said it, not you and not a person. `[partly from an AI, not checked]`: a part of it.
- `/witherstorm` > Insights: read them, and say right or wrong. A wrong one never comes back.

**Weak ones are thrown out.** That means she doesn't show it as an insight or as advice. It only happens to **her own ideas**. Your notes, chats and files are never deleted or changed. One reason is enough: no real line behind it, someone else's words shown as yours, fits just anybody, already told, nothing to do or learn, only homework, only tells you what you wrote, a made-up name or number, a guess about your feelings, or less than 5 of 10 sure.

They're in `what_I_learned/insights/thrown_out.txt` (inside `wither-storm/`) **with the reason**, except the private ones, and you can bring one back in the menu. Nothing good? Then it says "nothing good yet".

**Two kinds.** Short ones, from a mix of all your lines. And deep ones: she reads everything you said about one subject, from old to new, and looks for what you never came back to, where you changed your mind, what keeps coming back, and two subjects that solve each other's problem. A deep one stands on at least 3 different days, and code does the counting.

**She keeps less.** Only lines about what you want, build, decide or learned. Questions in your chats are no proof. Older lines are looked at again with the same rule. Nothing is deleted: a topic with too few lines left is moved to `storm_data/put_away/`.

## The storm
Every idea needs at least one line of yours. Every sentence is held against your lines, she looks if you already had the idea, and an idea that loses all its games is out.

One sentence that your lines don't say is taken out. Is the first sentence wrong, then the whole idea is out.

She walks through tunnels between lines that are far apart, and puts them together into new ideas. `/witherstorm` > Storm.

- **Let her out:** one night. 3 tentacles go out, each on its own branch. The judge scores what they bring, and she keeps 3 ideas at most.
- **Give her a problem:** easy = she answers it with a tool. Hard = the storm goes out for it. Really hard = she writes a question you can paste to Claude.
- **Ideas:** say "more like this" or "boring". Good trails get stronger, boring ones fade, and what you called boring never comes back.
- **Nights:** go back to a night, or put two next to each other. No night is ever thrown away.
- A "night" is one time you let her out. She never goes out by herself.

**Morning page:** what you keep coming back to, what you said you'd do, where you changed your mind, and what's new. It's free, because no AI is used.

## Workflows
At most 3, as text, from your biggest subjects: when it starts, what it gets, what the AI picks, your yes or no, and the result. They're in `what_I_learned/workflows/ALL.txt`. **Nothing runs.** The plan for running them is in `workflows/README.md`.

## Going back
Every screen has `< Back`: one step back, and what you selected stays selected. Esc and ← do the same. Only the first screen closes.

## Is she any good?
`/witherstorm` > Tests > All of them. You only have to watch.

1. Does she know what matters to you?
2. Does she pick the right tool?
3. Is her advice better than plain MiniMax?
4. Does the storm beat plain search, 10 against 10? If she wins, she gets 13 tentacles. If not, she stays at 3.
5. Do the filters work? 40 made-up lines, none of them yours. Free.
6. The rules of v17 against the rules of now. You see both, and can judge yourself.

## What goes online
- **MiniMax reads what you select, without the private lines.** That can be notes and your chat messages. He sorts, checks and writes. You only pay again for what's new or changed.
- **The price** is shown before you start. It's a guess, so it can be a bit more or less.
- **At $0.50 a day she stops** and goes on the next day. Reading stops at $0.40, so there's money left to think.
- **Never sent:** your `private` folder, and lines with a password, a key or a card number.
- **Private topics** (the list in `config.json`) are left out for everybody, also for Qwen. You can turn that off in Settings for your notes. In your chats they always stay out.
- Everything that was sent is in `storm_data/what_minimax_saw.log`, or Settings > What MiniMax saw.
- **Start without internet**, or MiniMax off in Settings: nothing leaves this PC.

## Whose words?
Notes often have pasted AI chats in them. What an AI wrote never counts as proof of what you want. In a note like that, a line is only yours when MiniMax says so **and** it sounds like you. She learns how you write from your chat messages, by counting, on this PC. Questions and orders to an AI, like "rank it", are never proof. Did she get one wrong? Settings > Not my words puts a note back.

## What she never opens
Anything with "private" in its name, hidden folders, Winter's own files, and files that look like they hold passwords. With your whole home folder she also skips programs and code projects.

## You're optional
"No, work alone" is the normal choice. You can help with close calls or with everything, and stop anytime.

## Her two folders
Both stay off GitHub, because your real lines are in them.
- `what_I_learned/` is for you to read. Start with `MORNING.txt`, `insights/ALL.txt` and `storm/ALL.txt`.
- `storm_data/` is hers: the scores, her graph and the log.

You can write your own limits in the `fence.md` of a topic, like "no more than $20". She reads that before every action.

Check that everything works: `python wither-storm/test_storm.py`
