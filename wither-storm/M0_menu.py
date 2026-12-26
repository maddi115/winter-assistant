"""M0 - /witherstorm and /ls. Every screen uses the same frame (M2_screen.py).

  Learn: Files (or your chat messages) > Help > Start. You're optional: "No, work alone" is always the first choice.
  Every screen has "< Back": one step back, and what you chose stays chosen. Only the first screen closes.
"""
import json
import random
import sys
from pathlib import Path

if str(Path(__file__).resolve().parent / "preliminary-filters") not in sys.path:
    sys.path.append(str(Path(__file__).resolve().parent / "preliminary-filters"))
import H1_you
import L4_bank
import L8_insights
import L9_battle
import M1_browse
import M2_screen
import storm
import W0_boss
import W1_files
import W7_pick
import W9_morning
import W13_ten
import F3_worth_it
import L11_age
import L12_workflows
from L1_past import luck
from L5_learned import needs, where
from M2_screen import Item
from tui import look

STEPS = M1_browse.STEPS
KINDS = {"line": "Is this line worth learning from?", "check": "Is this a good check?", "action": "Is this a good action?", "insight": "Is this a good insight?"}
MOODS = {"follow": "going on with a warm trail", "lost": "digging up something forgotten", "wander": "going anywhere", "problem": "your problem"}


class Menu:
    """screen = M2_screen, browse = M1_browse.run. The tests put their own in."""
    def __init__(self, adapter, screen=None, say=print, boss=None, place=None, browse=None):
        self.a, self.s, self.say = adapter, screen or M2_screen, say
        self.place, self.browse = place or storm.Place(), browse or M1_browse.run
        local = getattr(getattr(adapter, "picker", None), "local", None)
        self.boss = boss or storm.Boss(adapter.config, getattr(adapter, "log", None), str(getattr(local, "model_name", "") or adapter.config.model_name), place=self.place)
        self.boss.say, self.boss.you = self._busy, self._you
        if self.place.base == storm.HERE:
            storm.tidy(self.place)
        L11_age.MONTHS[0] = storm.settings(self.place)["old"]
        self.clean, self.kept = L4_bank.make_room(self.place), {}              # kept = what you selected in the browser, for when you go back

    # ---------------------------------------------------------------- the first screen
    def run(self, dropped=""):
        """Gives what to show at the end, or "" if you closed it. dropped = a path you typed behind /witherstorm"""
        if dropped.strip():
            return "She's off. Turn her on in /witherstorm > Settings." if storm.is_off(self.place) else self.learn((W1_files.dropped(dropped), False, [], False))
        at = 0
        while True:                                           # Back in another screen brings you here again
            items = self._first()
            head = ["She starts clean: before, some words of an AI still counted as yours. What she knew is kept in storm_data/before_v15."] if self.clean else []
            do, _ = self.s.choose(items, head=head, at=at, foot="Enter open   Esc close", back="Close")
            if do is None:
                return ""
            at = next(n for n, i in enumerate(items) if i.value == do)
            said = do()
            if said:
                return said

    def _first(self):
        """The rows of the first screen. What you can't use yet isn't there."""
        off, b = storm.is_off(self.place), storm.bank(self.place)
        topics, ideas = b.topics() if b else [], b.ideas("new", "right") if b else []
        new = lambda rows: f"{n} new" if (n := sum(i["state"] == "new" for i in rows)) else str(len(rows))
        items = [Item("Learn", "", "From files, your chat messages, or both. She only reads.", self.learn)]
        if b and b.one("SELECT 1 FROM lines WHERE state='kept'"):
            storm_ = b.ideas("new", "right", kind="storm")
            items += [Item("Storm", new(storm_) if storm_ else "", "Let her loose in what she knows, or give her a problem.", self.storm), Item("Morning page", "", "What you keep coming back to, what you said you'd do, and what's new. Free.", self.morning)]
        if ideas or b and b.ideas("out", "wrong", "was"):
            items.append(Item("Insights", new(ideas), "Short ones from your own words. Say if they're right, and see what she threw out.", self.insights))
        if any(i["battle"] > 0 for i in ideas):
            items.append(Item("Pick a side", "", "Like Facemash: two versions of an insight, and you pick. She learns your taste.", self.battle))
        if topics:
            open_ = len(b.all("SELECT 1 FROM actions WHERE state='open'"))
            items += [Item("Ask a question", "", "Get one thing you can do, with the proof from your notes.", self.ask),
                      Item("Rate an action", f"{open_} open" if open_ else "", "Say if it worked. This is how she gets better.", self.rate),
                      Item("Topics", str(len(topics)), "What she learned. You can say that something is wrong.", self.topics)]
        if b and b.one("SELECT 1 FROM lines WHERE worth=1"):
            asks, weak = len(L11_age.to_ask(b)), b.one("SELECT COUNT(DISTINCT text) n FROM lines WHERE worth=2 AND state IN ('kept', 'saved')")["n"]
            items.append(Item("Workflows", "", "3 at most, as text, from your biggest subjects. Nothing runs by itself. About $0.01.", self.workflows))
            items += [Item("Still true?", str(asks), "Old things you wanted. Say if you still do, and she uses them again.", self.still)] * bool(asks) + [Item("Left out", f"{weak:,}" if weak else "", "Lines she makes nothing from, like snacks and small talk. You can put one back.", self.left_out)]
        return items + [Item("Tests", "", "Does she know what matters to you, and is she better than plain MiniMax?", self.tests, True), Item("Settings", "off" if off else "", "Help, MiniMax, private topics, and the off switch.", self.settings)]

    def ls(self, start=""):
        """/ls in the chat: walk through your folders, select, and go on with step 2."""
        if storm.is_off(self.place):
            return "She's off. Turn her on in /witherstorm > Settings."
        while True:
            got = self.browse(start=start, keep=self.kept)
            if not got:
                return ""
            said = self.learn(got)
            if said:
                return said
            start = ""                                        # one step back from step 2: the browser again, with what you selected

    # ---------------------------------------------------------------- learning: Files > Help > Start
    def files(self, steps=STEPS):
        """(paths, home?, what you took out, your chats too?) or None"""
        last = storm.last(self.place)
        items = [Item("Browse", "", "Walk through your home folder and select files.", "browse"), Item("Drop a file", "", "Drag a file or folder into this window, or paste where it is.", "drop"),
                 Item("Whole home folder", "", "Everything, without private, hidden folders, programs and code projects.", "home"),
                 Item("My chat messages", "", "What you typed in chat yourself. Private topics, passwords and keys stay out.", "chats")]
        chats = False
        if (last.get("paths") or last.get("chats")) and "home" in last:
            names = "" if not last["paths"] else "your home folder" if last["home"] else ", ".join(Path(p).name for p in last["paths"][:3]) + (f" and {len(last['paths']) - 3} more" if len(last["paths"]) > 3 else "")
            names = " and ".join(x for x in (names, "your chat messages" if last.get("chats") else "") if x)
            items.append(Item("Same as last time", "", names[:1].upper() + names[1:], "last"))
        while True:
            how, _ = self.s.choose(items, steps, 0, ["Your chat messages are in. Which files too?"] if chats else [])
            if how is None:
                return None
            if how == "last":
                return last["paths"], last["home"], last.get("without", []), bool(last.get("chats"))
            if how == "home":
                return [str(Path.home())], True, [], chats
            if how == "chats":
                too, _ = self.s.choose([Item("Only my chats", "", "No files this time.", False), Item("My chats and files", "", "Choose the files next.", True)], steps, 0)
                if too is None:
                    continue
                if not too:
                    return [], False, [], True
                chats, items = True, [i for i in items if i.value not in ("chats", "last")]
                continue
            got = self.browse(keep=self.kept) if how == "browse" else self.s.line("Drop it here:", "Only .md, .txt and .csv", steps, 0)
            if got and (how == "browse" or got.strip()):
                return (*(got if how == "browse" else (W1_files.dropped(got), False, [])), chats)

    def learn(self, got=None):
        if got:
            return self._learn(got)
        while True:
            got = self.files()
            if not got:
                return ""
            said = self._learn(got)
            if said:                                          # "" = one step back
                return said

    def _learn(self, got):
        paths, home, without, chats = (*got, False)[:4]
        self._busy("counting")
        found = self.boss.run("look", paths=paths, home=home, without=without, chats=chats)
        self._quiet()
        if not found.get("files") and not found.get("days"):
            return found.get("trouble") or "There's no .md, .txt or .csv in there that I may read."
        while True:
            chosen = storm.settings(self.place)
            at = next((n for n, m in enumerate(H1_you.MODES) if m[0] == chosen["help"]), 0)
            mode, _ = self.s.choose([Item(a, "", b, m) for m, a, b in H1_you.MODES], STEPS, 1, ["Do you want to help decide? You don't have to."], at)
            if mode is None:
                return ""
            storm.change(self.place, help=mode)
            ready = bool(self.boss.key)
            rows = [("Files", f"{found['files']:,}   (" + ", ".join(f"{n:,} {k}" for k, n in found["kinds"].items() if n) + ")")] * bool(found["files"]) + [("Chat messages", f"{found['messages']:,} over {found['days']:,} days")] * bool(found["days"])
            head = self._pairs(rows + [("Skipped", ", ".join(f"{n} {why}" for why, n in found["skipped"].items()) or "nothing"),
                                ("Access", "read only, locked by Linux"), ("Private topics", "left out" if chosen["private"] else "included in notes, never in chats" if found["days"] else "included"), ("Price", self._price(found)), ("Limit", "$0.50 a day, then she stops and goes on the next day")])
            items = [Item("Start", "", "First Qwen looks for private lines, on this PC. The first time takes a while. MiniMax only gets the rest.", True)] if ready else []
            items += [Item("Start without internet" if ready else "Start", "", "Only Qwen. Nothing leaves this PC. He misses more, and there are no insights." if ready else "Only Qwen, because there's no MiniMax key. Put it in with /picker.", False)]
            online, _ = self.s.choose(items, STEPS, 2, head, 0 if chosen["online"] else len(items) - 1)
            if online is not None:
                break
        self.place.make().write(self.place.data / "last.json", json.dumps({"paths": paths, "home": home, "without": without, "chats": chats}))
        storm.change(self.place, online=online if ready else chosen["online"])
        d = self.boss.run("learn", online=online, mode=mode, paths=paths, home=home, without=without, chats=chats)
        self._quiet()
        return self.after(d)

    def _price(self, found):
        """What it's going to cost, before you start."""
        left = max(0, storm.P1_choose.LIMIT - self.boss.spent())
        price = f"about ${found['price']:.2f}" + ("" if found["new"] else "   (nothing new to read, only thinking)")
        if found["price"] <= left:
            return price
        return price + f"   ({1 + -(-max(0, found['price'] - left) // storm.P1_choose.LIMIT):.0f} days, because today ${left:.2f} is left)"

    @staticmethod
    def _pairs(rows):
        wide = max(len(a) for a, _ in rows) + 3
        return [a + " " * (wide - len(a)) + b for a, b in rows]

    def after(self, d):
        """What came out of it."""
        if d.get("trouble"):
            return d["trouble"]
        tools = sum(t["tool"] for t in d["topics"])
        both = d["files"] + d["days"]
        rows = [("Read", f"{d['all']:,} messages over {d['days']:,} days")] * bool(d["days"]) + [("Notes", f"{d['files']:,}")] * bool(d["files"]) + [("New", f"{d['new']:,} new or changed")] * (d["new"] != both) + [("Your lines", f"{d['kept']:,} new ones kept"),
                ("Not used", f"{d['ai']:,} lines by an AI, {d['asked']:,} questions or orders")] + [("Stricter now", f"{d['less']:,} older lines aren't used anymore")] * bool(d["less"]) \
            + [("Left out", f"{d.get('weak', 0):,} lines aren't worth an idea, so she makes nothing from them")] * bool(d.get("weak")) \
            + [("Private", f"{d['hidden']:,} line{'s' * (d['hidden'] != 1)} stay{'s' * (d['hidden'] == 1)} on this PC")] * bool(d["hidden"]) + [("Put aside", f"{d['home']:,} saved lines, because they're private")] * bool(d["home"])
        out = ["Done."] + ["  " + x for x in self._pairs(rows)] + [""]
        if d["topics"]:
            order = sorted(d["topics"], key=lambda t: (-t["tool"], -t["trusted"], -t["lines"]))
            full = max(len(t["title"]) for t in order[:15]) + 46 <= M2_screen.width()          # a long name gets its own line, so you can always read all of it
            shown = [[(t["title"] if full else "", t["lines"], t["trusted"], t["trial"], t["asleep"], "yes" if t["tool"] else "")] for t in order[:15]]
            lines = M2_screen.table(("TOPIC", "LINES", "TRUSTED", "ON TRIAL", "ASLEEP", "TOOL"), [r[0] for r in shown], M2_screen.width() - 4)
            out.append("  " + lines[0])
            for t, x in zip(order, lines[1:]):
                out += look.wrap("  " + t["title"], M2_screen.width() - 4) * (not full) + ["  " + x]
            out += ["  " + look.soft(x) for x in look.wrap(f"{order[0]['title']}: {order[0]['needs']}", M2_screen.width() - 6)] * (not order[0]["tool"])
            out += [look.soft(f"  and {len(order) - 15} more")] * (len(order) > 15)
        else:
            out.append("  No topics yet. A topic needs at least 3 good lines about the same thing.")
        out += ["", f"{tools} of {len(d['topics'])} topics are a tool. A topic becomes one with 3 trusted checks." if d["topics"] else "", self._found(d["insights"], "insight", "insights/ALL.txt"), self._found(d["actions"], "thing to do", "DO_NEXT.md")]
        if d["insights"]:
            out += [""] + ["  " + x for i in storm.bank(self.place).ideas("new")[:d["insights"]] for x in L8_insights.page(i).split("\n")]
        out += [f"{d['thrown']} weak ideas of her own were thrown out. Why: insights/thrown_out.txt"] * bool(d["thrown"])
        out += [f"She stopped, because {d['enough']}." + (f" {d['unread']:,} notes or days are left." if d["unread"] else "") + " Start her again tomorrow with \"Same as last time\", and she goes on from here."] * bool(d["enough"])
        out += ["You have too few chat messages for her to know how you write, so only MiniMax decided whose words are whose."] * (not d["voice"])
        if d["aside"]:
            out += ["", "Some lines she thinks aren't yours (wrong? Settings > Not my words):"] + ["  " + look.soft(M2_screen.fit(f"\"{t}\"   {f}", M2_screen.width() - 6)) for t, f in d["aside"]]
        out += [f"{d['left']:,} lines left to look at. Do it again, and she goes deeper."] * bool(d["left"])
        out += [f"{len(d['slips'])} strange answers were skipped. The rest is fine."] * bool(d["slips"])
        return "\n".join(out + ["", look.soft(self._bill(d.get("offline", ""))), look.soft(f"Folder: {self.place.learned}")])

    @staticmethod
    def _found(n, what, where):
        many = {"insight": "insights", "thing to do": "things to do"}[what]
        return f"{n} new {what if n == 1 else many} in {where}." if n else f"{many[0].upper()}{many[1:]}: nothing good yet."

    def _bill(self, why=""):
        b = self.boss
        return (f"MiniMax: ${b.cost:.4f}" if b.answers else "Nothing went online") + (f" · {b.stayed} lines with a password or key taken out" if b.stayed else "") + (f" · {b.home} private lines taken out at the last moment" if b.home else "") + (f" · Qwen took over: {why}" if why else "")

    # ---------------------------------------------------------------- insights
    def insights(self):
        at = 0
        while True:
            b = storm.bank(self.place)
            good, (bad, _), then = b.ideas("new", "right"), L8_insights.thrown(b), b.ideas("was")
            items = [Item(i["title"], {"new": "new", "right": "right"}[i["state"]], i["text"], i) for i in good] + [Item("Back then", str(len(then)), "Was true, but not anymore.", "then", bool(good))] * bool(then) \
                + [Item("Thrown out", str(len(bad)), "Her own weak ideas, and why. You can bring one back.", "out", bool(good) and not then)]
            i, _ = self.s.choose(items, ("Insights",), 0, [] if good else ["Nothing good yet."], at)
            if i is None:
                return ""
            if i == "out":
                self._thrown(b, bad)
                continue
            if i == "then":
                self._then(b, then)
                continue
            at = good.index(i)
            what, _ = self.s.choose([Item("Right", "", "She looks for more like this one.", "right"), Item("Was true, not anymore", "", "It goes to Back then. She doesn't use it as true today.", "was"), Item("Wrong", "", "It goes to thrown out, and never comes back by itself.", "wrong"), Item("Its lines", "", "The real lines it stands on.", "lines")]
                                    + [Item("The 13 battle", f"Elo {i['elo']}", "All the ways she wrote it, and their points.", "battle")] * (i["battle"] > 0),
                                    ("Insights", i["title"]), 1, L8_insights.page(i).rstrip().split("\n"))
            if what == "lines":
                rows = [r for r in (b.one("SELECT * FROM lines WHERE id=?", n) for n in json.loads(i["lines"])) if r]
                self.s.page([x for r in rows for x in (f"\"{r['text']}\"", look.soft(f"{where(r)}" + ("" if r["state"] == "kept" else f"   ({L8_insights.owner(r)})")), "")], ("Insights", "Its lines"), 1)
            elif what == "battle":
                self.s.page(L9_battle.page(b, i["battle"]), ("Insights", "The 13 battle"), 1)
            elif what:
                L8_insights.rate(b, i["id"], what)
                self._pages(b)

    def _then(self, b, then):
        i, _ = self.s.choose([Item(i["title"], L11_age.when(i["day"]) if i["day"] else "", i["text"], i) for i in then], ("Insights", "Back then"), 1)
        if i is not None:
            what, _ = self.s.choose([Item("Still true", "", "Put it back with the others.", "back")], ("Insights", "Back then"), 1, [*L8_insights.page(i).rstrip().split("\n"), "", f"Why it's here: {i['why']}"])
            if what:
                L8_insights.rate(b, i["id"], "back")
                self._pages(b)

    # ---------------------------------------------------------------- filter 3, and time
    def left_out(self):
        """What she makes nothing from. Your pick wins."""
        at = 0
        while True:
            b = storm.bank(self.place)
            rows = [r for r in b.all("SELECT * FROM lines WHERE worth=2 AND state IN ('kept', 'saved') GROUP BY text ORDER BY day DESC, id DESC LIMIT 1000") if not b.stays(r["text"])]
            items = [Item("Check 20 of her picks", "", "In or out? You say it too, and see how often she was right.", "check", False)] + [Item(r["text"], {"you": "you", "too short": "short"}.get(r["worth_by"], ""), f"{where(r)}. Enter = put it back", r) for r in rows]
            r, _ = self.s.choose(items, ("Left out",), 0, [] if rows else ["Nothing was left out yet."], at)
            if r is None:
                return ""
            if r == "check":
                self._check_picks(b)
                continue
            at = rows.index(r) + 1
            what, _ = self.s.choose([Item("Put it back", "", "It is worth an idea. The next time she learns, she uses it.", "in")], ("Left out",), 0, [f"\"{r['text']}\"", where(r)])
            if what:
                F3_worth_it.put(b, r["id"], F3_worth_it.IN)

    def _check_picks(self, b, many=20):
        """10 that are in and 10 that are out, mixed. You don't see what she picked."""
        rows = [r for w in (1, 2) for r in b.all("SELECT * FROM lines WHERE worth=? AND worth_by LIKE 'Qwen%' AND state='kept' GROUP BY text ORDER BY RANDOM() LIMIT ?", w, many // 2)]
        random.shuffle(rows)
        same = n = 0
        for k, r in enumerate(rows, 1):
            got, _ = self.s.choose([Item("In", "", "Worth an idea.", 1), Item("Out", "", "Make nothing from it.", 2)], ("Left out", f"{k} of {len(rows)}"), 0, [f"\"{r['text']}\"", where(r)], foot="Enter choose   Esc stop")
            if got is None:
                break
            n, same = n + 1, same + (got == r["worth"])
            F3_worth_it.put(b, r["id"], got)
        self.s.page([f"You agreed on {same} of {n}." if n else "Nothing to check yet.", *(["Where you said something else, your pick counts now."] * (same < n))], ("Left out", "Check"), 0)

    def still(self):
        """Old things you wanted, one at a time."""
        n, skipped = 0, set()
        while True:
            b = storm.bank(self.place)
            r = next((r for r in L11_age.to_ask(b, 300) if r["id"] not in skipped and not b.stays(r["text"])), None)
            if r is None:
                return f"Saved {n}. That's all of them for now." if n else "Nothing old to ask about."
            got, _ = self.s.choose([Item("Still true", "", "It counts as new again, so she can build on it.", "yes"), Item("Not anymore", "", "It's only history from now on.", "no"), Item("Skip", "", "You don't know, and that's fine.", "skip")],
                                   ("Still true?", str(n + 1)), 0, [f"\"{r['text']}\"", f"{where(r)} · {L11_age.ago(r['day'])}"])
            if got is None:
                return f"Saved {n}." if n else ""
            if got == "skip":
                skipped.add(r["id"])
                continue
            L11_age.say(b, r["id"], got == "yes")
            n += 1

    def _thrown(self, b, bad):
        if not bad:
            self.s.page(["Nothing was thrown out yet."], ("Insights", "Thrown out"), 1)
            return
        i, _ = self.s.choose([Item(i["text"], {"action": "advice", "storm": "storm"}.get(i["kind"], ""), f"Why: {i['why']}", i) for i in bad], ("Insights", "Thrown out"), 1)
        if i is None:
            return
        if i["kind"] == "action":                             # an advice isn't an insight, so there's only something to read
            self.s.page([i["text"], "", f"Why: {i['why']}", f"Made {L4_bank.nice(i['time'])}", "", "This was advice. Ask her again about the topic, and she tries something new."], ("Insights", "Thrown out"), 1)
            return
        what, _ = self.s.choose([Item("Bring it back", "", "It's a good one. She learns from that.", "back")], ("Insights", "Thrown out"), 1, [i["text"], f"Why: {i['why']}", f"Made {L4_bank.nice(i['time'])}"])
        if what == "back":
            W7_pick.rate(b, i["id"], "right") if i["kind"] == "storm" else L8_insights.rate(b, i["id"], "back")
            self._pages(b)

    # ---------------------------------------------------------------- like Facemash
    def battle(self):
        """Two versions of the same insight. Your pick counts double, and can change which one is shown."""
        n = 0
        while True:
            b = storm.bank(self.place)
            got = L9_battle.next_pair(b)
            if got is None:
                return f"You picked {n}. That's all of them for now." if n else "You judged all of them. There are new ones after she learns again."
            i, x, y = got
            two = [x, y]
            random.shuffle(two)                               # so A isn't always the one that's ahead
            pick, _ = self.s.choose([Item("A", "", "", 1.0), Item("B", "", "", 0.0), Item("Both the same", "", "", 0.5)], ("Pick a side", f"{n + 1}"), 0,
                                    ["Which one would you stop scrolling for?", "", f"A  {two[0]['text']}", "", f"B  {two[1]['text']}"], foot="Enter this one is better   Esc back")
            if pick is None:
                return ""
            L9_battle.vote(b, i, two[0], two[1], pick)
            self._pages(b)
            n += 1

    # ---------------------------------------------------------------- the storm
    def storm(self):
        at = 0
        while True:
            b = storm.bank(self.place)
            ideas, nights, arms = b.ideas("new", "right", kind="storm"), b.all("SELECT * FROM nights WHERE made>0 ORDER BY id DESC"), W7_pick.arms(b)
            items = [Item("Let her out", f"{arms} tentacles", f"One night: she links lines that are far apart, and keeps 3 ideas at most. About ${0.02 if arms == 3 else 0.05:.2f}.", "out"),
                     Item("Give her a problem", "", "The boss says if it's easy, hard or really hard, and who does it.", "problem")]
            items += [Item("Ideas", str(len(ideas)), "What she kept. Say more or boring, and she learns.", "ideas")] * bool(ideas) + [Item("Nights", str(len(nights)), "Go back to a night, or compare two.", "nights")] * bool(nights)
            what, _ = self.s.choose(items, ("Storm",), 0, at=at)
            if what is None:
                return ""
            at = next(n for n, i in enumerate(items) if i.value == what)
            said = ""
            if what in ("out", "problem"):
                asked = self.s.line("What's the problem?", "Like: nobody stops at my photo table", ("Storm", "Problem"), 1) if what == "problem" else ""
                if asked is None or what == "problem" and not asked.strip():
                    continue
                d = self.boss.run("storm", asked=asked.strip())
                self._quiet()
                said = "\n".join(self._night(d) + ["", look.soft(self._bill(d.get("offline", "")))])
            elif what == "ideas":
                self._ideas(ideas)
            else:
                self._nights(nights)
            if said:
                return said

    def _night(self, d):
        """What came out of a night, or what the boss decided."""
        if d.get("trouble"):
            return [d["trouble"]]
        out = [f"{d['level'].upper()}: {W0_boss.WHO[d['level']]}, because {d['why']}." if d["paste"] or d["answer"] else f"HARD: {W0_boss.WHO[W0_boss.HARD]}.", ""] if d["level"] else []
        if d["answer"]:
            return out + storm.answer(d["answer"])
        if d["paste"]:
            return out + ["Copy this to Claude. It's also in storm/ask_claude.txt:", ""] + ["  " + x for x in d["paste"].split("\n")]
        if not d["night"]:
            return out + [f"The storm can't go out: {d['why']}."]
        b = storm.bank(self.place)
        ideas = W7_pick.kept(b, d["night"])
        out += [look.soft(f"{d['stopped']} places had nothing strong enough, so nothing was made there. That's free.")] * bool(d.get("stopped"))
        out += [f"Night {d['night']}: {d['made']} ideas made, {len(ideas)} kept."] + ([""] + [x for i in ideas for x in [*("  " + y for y in W7_pick.page(b, i)), ""]] if ideas else [f"{d['why'][:1].upper()}{d['why'][1:]}." + (" Why each one is out: wither-storm/what_I_learned/insights/thrown_out.txt" if d["made"] else "")])
        t = b.one("SELECT result FROM tests WHERE name='test 4' ORDER BY id DESC LIMIT 1")
        return out + [look.soft("Not proven yet that the storm beats plain search. Try it: Tests > Storm against plain search" if not t else {"wins": "The storm beat plain search in the last test.", "loses": "Careful: plain search was better in the last test."}.get(json.loads(t["result"])["verdict"], "In the last test the storm and plain search were too close."))]

    def _ideas(self, ideas):
        at = 0
        while True:
            b = storm.bank(self.place)
            ideas = b.ideas("new", "right", kind="storm")
            i, _ = self.s.choose([Item(i["title"], "new" if i["state"] == "new" else "more", i["text"], i) for i in ideas], ("Storm", "Ideas"), 1, [] if ideas else ["Nothing here."], at)
            if i is None:
                return
            at = ideas.index(i)
            what, _ = self.s.choose([Item("More like this", "", "Its trail gets warmer, and she goes on there.", "right"), Item("Boring", "", "It never comes back, and its trail cools down.", "wrong"), Item("Its trail", "", "Every step the tentacle took.", "trail")],
                                    ("Storm", "Ideas", i["title"]), 2, W7_pick.page(b, i))
            if what == "trail":
                lines = {r["id"]: r for r in (b.one("SELECT * FROM lines WHERE id=?", n) for n in {int(x) for step in json.loads(i["trail"])["steps"] for x in step.split(" ")[1:2] if step.startswith(("OPEN", "WANDER"))}) if r}
                self.s.page([i["branch"], ""] + [step + (f"   \"{lines[int(step.split(' ')[1])]['text']}\"" if step.startswith("OPEN") and int(step.split(" ")[1]) in lines else "") for step in json.loads(i["trail"])["steps"]], ("Storm", "Ideas", "Its trail"), 2)
            elif what:
                W7_pick.rate(b, i["id"], what)
                self._pages(b)

    def _nights(self, nights):
        first = None                                          # the night you want to compare with
        while True:
            b = storm.bank(self.place)
            nights = b.all("SELECT * FROM nights WHERE made>0 ORDER BY id DESC")
            n, _ = self.s.choose([Item(f"Night {n['id']}", f"{n['kept']} kept", f"{L4_bank.nice(n['time'])} · {n['problem'] or MOODS.get(n['mood'], n['mood'])} · {n['arms']} tentacles · {n['made']} ideas made", n) for n in nights if first is None or n["id"] != first["id"]],
                                 ("Storm", "Nights"), 1, [f"Compare night {first['id']} with which one?"] if first else [])
            if n is None:
                if first is None:
                    return
                first = None
                continue
            if first is not None:
                self.s.page(M2_screen.table(("", f"NIGHT {first['id']}", f"NIGHT {n['id']}"), W7_pick.compare(b, first["id"], n["id"]))
                            + [x for k in (first, n) for x in ["", f"Night {k['id']}:"] + [f"- {i['title']}" for i in W7_pick.kept(b, k["id"])]], ("Storm", "Nights", "Compare"), 2)
                first = None
                continue
            what, _ = self.s.choose([Item("Read it", "", "Its ideas, with the lines behind them.", "read")] + [Item("Compare it", "", "Next to another night.", "compare")] * (len(nights) > 1)
                                    + [Item("Go back to it", "", "The trails are again like after this night, and she goes on from there. No night is thrown away.", "back")], ("Storm", "Nights", f"Night {n['id']}"), 2)
            if what == "read":
                self.s.page([x for i in W7_pick.kept(b, n["id"]) for x in [*W7_pick.page(b, i), ""]] or ["Nothing good enough that night."], ("Storm", "Nights", f"Night {n['id']}"), 2)
            elif what == "compare":
                first = n
            elif what == "back":
                k = W7_pick.go_back(b, n["id"])
                self.s.page([f"Done. {k} trails are again how they were after night {n['id']}.", "The next night goes on from there."], ("Storm", "Nights", f"Night {n['id']}"), 2)

    def workflows(self):
        d = self.boss.run("workflows")
        self._quiet()
        if d.get("trouble"):
            return d["trouble"]
        out = L12_workflows.page(storm.bank(self.place)) if d["made"] else ["No workflow this time.", ""]
        return "\n".join(out + [f"None for {t}: {why}." for t, why in d["out"]] + (["Say what you still want: /witherstorm > Still true?"] if any(why == F3_worth_it.OLD for _, why in d["out"]) else []) + ["", look.soft(self._bill(d.get("offline", "")))])

    def morning(self):
        self.s.page(W9_morning.page(storm.bank(self.place)), ("Morning page",))
        return ""

    # ---------------------------------------------------------------- using it
    def ask(self):
        asked = self.s.line("What do you want to know?", "Like: what should I do about the photo idea?")
        if not (asked or "").strip():
            return ""
        got = self.boss.run("ask", asked=asked.strip())
        self._quiet()
        return "\n".join(storm.answer(got))

    def rate(self):
        b = storm.bank(self.place)
        rows = b.all("SELECT a.*, t.title FROM actions a JOIN topics t ON t.id=a.topic WHERE a.state='open' ORDER BY a.id DESC LIMIT 60")
        if not rows:
            return "Nothing is open. Ask her something first, or let her learn."
        r, _ = self.s.choose([Item(r["act"], r["time"][5:10], f"{r['title']} · done when: {r['done_when']}", r) for r in rows], ("Rate an action",))
        if r is None:
            return ""
        what, _ = self.s.choose([Item("It worked", "", "Its checks count more.", "worked"), Item("It didn't work", "", "Its checks count less. After two times they fall asleep.", "failed"),
                                 Item("I didn't do it", "", "Nothing changes, and it's off the list.", "skipped")], ("Rate an action",), 0, [r["act"]])
        if what is None:
            return ""
        b.happened(r["id"], what)
        self._pages(b)
        return {"worked": "Saved. The checks behind it count more now.", "failed": "Saved. The checks behind it count less now.", "skipped": "It's off the list."}[what]

    def topics(self):
        b = storm.bank(self.place)
        while True:
            n = lambda t, s: len(b.checks(t["id"], s))
            t, _ = self.s.choose([Item(t["title"], "tool" if b.is_tool(t["id"]) else f"{n(t, L4_bank.TRUSTED)} of 3", f"{len(b.lines_of(t['id']))} lines · {n(t, L4_bank.TRUSTED)} trusted checks · {n(t, L4_bank.TRIAL)} on trial · {n(t, L4_bank.ASLEEP)} asleep. {needs(b, t['id']).capitalize()}", t) for t in b.topics()], ("Topics",))
            if t is None:
                return ""
            what, _ = self.s.choose([Item("Read it", "", "What she learned, with your exact lines.", "read"), Item("Checks", str(len(b.checks(t["id"]))), "Say that one is wrong, or wake it up again.", "checks")], ("Topics", t["title"]), 1)
            page = self.place.learned / t["slug"] / "index.md"
            if what == "read" and page.exists():
                self.s.page(page.read_text(encoding="utf-8").split("\n"), ("Topics", t["title"]), 1)
            elif what == "checks" and b.checks(t["id"]):
                c, _ = self.s.choose([Item(c["question"], L4_bank.status(c).replace("_", " "), L4_bank.why(c) + ". Enter = " + ("wake it up" if c["yours"] == "wrong" else "it's wrong, put it to sleep"), c) for c in b.checks(t["id"])], ("Topics", t["title"]), 1)
                if c is not None:
                    wrong = c["yours"] != "wrong"
                    b.do("UPDATE checks SET yours=? WHERE id=?", "wrong" if wrong else "", c["id"])
                    b.call("check", c["question"], "drop" if wrong else "keep")
                    self._pages(b)

    def _pages(self, b):
        from L5_learned import pages
        pages(b, self.place)

    # ---------------------------------------------------------------- tests
    def tests(self):
        while True:
            b = storm.bank(self.place)
            got = lambda name: (lambda r: "" if r is None else {"wins": "passed", "good": "passed", "close": "too close", "loses": "not passed", "weak": "not passed", "can't": "not possible yet"}.get(verdict(name, json.loads(r["result"])), ""))(
                b.one("SELECT result FROM tests WHERE name=? ORDER BY id DESC LIMIT 1", name)) if b else ""
            both = [x for x in (got("test 1"), got("test 2")) if x]
            items = []
            if b and b.topics():
                items.append(Item("All of them", "", "Tests 1 to 4, one after another. She does it all, you only watch. About $0.10.", self.all_tests))
            items.append(Item("1 and 2: does she know you", " · ".join(both), "Hides your later notes and checks if she knew what you'd come back to, and if she picks the right tool.", self.score, bool(items)))
            if b and b.topics():
                items.append(Item("3: advice against plain", got("test 3"), "Her advice, or one without your notes: which is better?", self.blind))
            if b and b.one("SELECT 1 FROM lines WHERE state='kept'"):
                items.append(Item("4: storm against search", got("test 4"), "10 storm ideas against 10 from plain search. If she wins, she gets 13 tentacles.", self.ten))
            items.append(Item("5: do the filters work", got("test 5"), "40 made-up lines for Qwen, none of them yours. Free, on this PC.", self.filters))
            if b and b.one("SELECT 1 FROM lines WHERE state='kept'"):
                items.append(Item("6: v17 against now", got("test 6"), "The same places to start, once with the rules of v17 and once with these. About $0.02.", self.compare))
            do, _ = self.s.choose(items, ("Tests",))
            if do is None:
                return ""
            said = do()
            if said:
                return said

    def all_tests(self):
        """1 to 4. No questions for you."""
        got = self.files(("Tests", "Files"))
        if not got:
            return ""
        out = []
        for do, more, show in (("test", {"paths": got[0], "home": got[1], "without": got[2], "chats": got[3]}, score), ("pairs", {}, advice), ("ten", {}, against)):
            d = self.boss.run(do, **more)
            self._quiet()
            out += ([d["trouble"]] if d.get("trouble") else show(d)) + [""]
            if d.get("trouble") and "stopped" in d["trouble"].lower():
                break
        return "\n".join(out + [look.soft(self._bill())])

    def filters(self):
        d = self.boss.run("filters")
        self._quiet()
        return d["trouble"] if d.get("trouble") else "\n".join(tried(d))

    def compare(self):
        d = self.boss.run("compare")
        self._quiet()
        return d["trouble"] if d.get("trouble") else "\n".join(rules(d) + ["", look.soft(self._bill(d.get("offline", "")))])

    def who(self):
        """Who judges? None = back"""
        got, _ = self.s.choose([Item("They judge", "", "MiniMax and Qwen, without knowing whose is whose.", "ai"), Item("I judge", "", "You get them two at a time, also without knowing.", "you")], ("Tests", "Who judges?"), 1)
        return got

    def ten(self):
        by = self.who()
        if by is None:
            return ""
        d = self.boss.run("ten", by=by)
        self._quiet()
        if d.get("trouble"):
            return d["trouble"]
        if by == "you" and d["pairs"]:
            results = []
            for k, p in enumerate(d["pairs"], 1):
                if not p["storm"] or not p["plain"]:
                    results.append(None if not p["storm"] and not p["plain"] else float(bool(p["storm"])))
                    continue
                two = [(1.0, p["storm"]), (0.0, p["plain"])]
                random.shuffle(two)
                pick, _ = self.s.choose([Item("A", "", "", two[0][0]), Item("B", "", "", two[1][0]), Item("Both the same", "", "", 0.5)], ("Tests", f"{k} of {len(d['pairs'])}"), 1, [f"A  {two[0][1]}", "", f"B  {two[1][1]}"], foot="Enter this one is better   Esc stop")
                if pick is None:
                    return "Stopped, so this test doesn't count."
                results.append(pick)
            d |= W13_ten.save(storm.bank(self.place), results, "you")
        return "\n".join(against(d) + ["", look.soft(self._bill())])

    def score(self):
        got = self.files(("Tests", "Files"))
        if not got:
            return ""
        d = self.boss.run("test", paths=got[0], home=got[1], without=got[2], chats=got[3])
        self._quiet()
        return d["trouble"] if d.get("trouble") else "\n".join(score(d) + ["", look.soft(self._bill())])

    def blind(self, rounds=5):
        """Test 3. Whoever chooses only hears at the end whose was whose."""
        by = self.who()
        if by is None:
            return ""
        if by == "ai":
            d = self.boss.run("pairs")
            self._quiet()
            return d["trouble"] if d.get("trouble") else "\n".join(advice(d) + ["", look.soft(self._bill())])
        b = storm.bank(self.place)
        topics = sorted(b.topics(), key=lambda t: -b.is_tool(t["id"]))[:rounds]
        n = {"hers": 0, "plain": 0, "same": 0, "nothing": 0}
        for k, t in enumerate(topics, 1):
            d = self.boss.run("pair", topic=t["id"])
            self._quiet()
            if d.get("trouble"):
                return d["trouble"]
            if not d["hers"] or not d["plain"]:
                n["nothing"] += 1
                continue
            two = [("hers", d["hers"]), ("plain", d["plain"])]
            random.shuffle(two)
            got, _ = self.s.choose([Item("A", "", "", two[0][0]), Item("B", "", "", two[1][0]), Item("Both the same", "", "", "same")], ("Tests", f"{k} of {len(topics)}"), 1, [d["asked"], "", f"A  {two[0][1]}", "", f"B  {two[1][1]}"], foot="Enter this one is better   Esc stop")
            if got is None:
                break
            n[got] += 1
        if not n["hers"] + n["plain"] + n["same"]:
            return "She had nothing good enough to compare this time." if n["nothing"] else ""
        b.do("INSERT INTO tests(time, name, result) VALUES(?,?,?)", L4_bank.now(), "test 3", json.dumps(n))
        return "\n".join(advice(n))

    # ---------------------------------------------------------------- settings
    def settings(self):
        at = 0
        while True:
            s, off, b = storm.settings(self.place), storm.is_off(self.place), storm.bank(self.place)
            ai = b.all("SELECT * FROM notes WHERE ai<>'[]' ORDER BY path") if b else []
            items = [Item("Your help", {"alone": "alone", "close": "when not sure", "everything": "everything"}[s["help"]] if s["help"] in ("alone", "close", "everything") else "alone", "How much she asks you. Enter changes it.", "help"),
                     Item("MiniMax", "on" if s["online"] else "off", "On: he reads and thinks. Off: only Qwen, and nothing leaves this PC.", "online"),
                     Item("Private topics", "left out" if s["private"] else "included", "Health, faith, family, friends, and your list in config.json. Left out: they never go online. In chats that's always so.", "private"),
                     Item("Old after", f"{s['old']} month{'s' * (s['old'] != 1)}", "After this long, jobs, plans and prices may not be true anymore.", "old"),
                     Item("Not my words", f"{len(ai)} notes" if ai else "", "What was left out because an AI wrote it. You can put a note back.", "ai", True),
                     Item("What MiniMax saw", "", "Everything that ever went online.", "saw"),
                     Item("Wither storm", "off" if off else "on", "Off: she doesn't read, learn or answer. What she knows is kept.", "off", True)]
            what, _ = self.s.choose(items, ("Settings",), 0, at=at, foot="Enter change   Esc back")
            if what is None:
                return ""
            at = next(n for n, i in enumerate(items) if i.value == what)
            if what == "help":
                modes = [m for m, _, _ in H1_you.MODES]
                storm.change(self.place, help=modes[(modes.index(s["help"]) + 1) % 3 if s["help"] in modes else 0])
            elif what in ("online", "private"):
                storm.change(self.place, **{what: not s[what]})
            elif what == "old":
                storm.change(self.place, old={1: 3, 3: 6, 6: 12, 12: 1}.get(s["old"], 3))
                L11_age.MONTHS[0] = storm.settings(self.place)["old"]
            elif what == "off":
                storm.switch(off, self.place)
            elif what == "saw":
                said = self.place.saw.read_text(encoding="utf-8").rstrip().split("\n")[-2000:] if self.place.saw.exists() else ["Nothing yet."]
                self.s.page(said, ("Settings", "What MiniMax saw"), 1)
            elif what == "ai":
                self._not_mine(b, ai)

    def _not_mine(self, b, notes):
        if not notes:
            self.s.page(["Nothing was left out yet."], ("Settings", "Not my words"), 1)
            return
        n, _ = self.s.choose([Item(Path(n["path"]).name, "put back" if n["yours"] else f"{len(json.loads(n['ai']))} of {n['lines']}", f"Starts with: {n['sample']}   Enter = " + ("leave it out again" if n["yours"] else "these are my words"), n) for n in notes], ("Settings", "Not my words"), 1)
        if n is not None:                                     # it's read again the next time she learns
            b.do("UPDATE notes SET yours=?, print='' WHERE path=?", int(not n["yours"]), n["path"])

    # ---------------------------------------------------------------- small things
    def _busy(self, what):
        self.say("\r\033[2K" + look.soft("  ⎿  " + look.pink.fit(what, look.width() - 24) + "   (Ctrl+C stops)"), end="", flush=True)

    def _quiet(self):
        self.say("\r\033[2K", end="", flush=True)

    def _you(self, kind, text, says):
        self._quiet()
        items = [Item("Keep", "", says, "keep"), Item("Drop", "", says, "drop"), Item("Skip", "", "You don't know, and that's fine.", "skip"), Item("Decide without me", "", "No more questions this time.", "stop")]
        got, key = self.s.choose(items, (KINDS.get(kind, "Keep it?"),), 0, text.split("\n"), foot="Enter choose   W say why   Esc decide without me", more=("w",), back="")
        if got is None:
            return "stop"
        return got, (self.s.line("Why?", "It's saved with your answer") or "") if key == "w" else ""


def verdict(name, d):
    """What a saved test says, in one word."""
    if name == "test 5":
        return "good" if min(d["private"][0], d["in"][0], d["out"][0]) >= 8 else "weak"
    if name == "test 6":
        return "" if d.get("places") else "can't"
    return d["verdict"] if "verdict" in d else "can't" if not d["hers"] + d["plain"] else "wins" if d["hers"] > d["plain"] and luck(d["hers"], d["plain"]) <= 0.1 else "loses" if d["hers"] < d["plain"] else "close"


def advice(n):
    """Test 3."""
    if not n["hers"] + n["plain"] + n["same"]:
        return ["Test 3: is her advice better than plain MiniMax?", "", "  Not possible yet: she had nothing good enough to compare."]
    rows = [("Hers, from your notes", n["hers"]), ("Without your notes", n["plain"]), ("The same", n["same"]), ("She had nothing", n["nothing"])]
    return ["Test 3: is her advice better than plain MiniMax?", ""] + ["  " + x for x in M2_screen.table(("", "CHOSEN"), rows)] \
        + ["", {"wins": "She wins.", "loses": "She loses. Plain advice is better right now.", "close": "Too close, that can still be luck.", "can't": "Nothing was better, so it says nothing."}[verdict("test 3", n)]]


def against(d):
    """Test 4."""
    out = ["Test 4: does the storm beat plain search?", ""]
    if d["verdict"] == "can't":
        return out + ["  Not possible yet: she needs more lines to walk through, or too few pairs had a winner."]
    rows = [("The storm", d["won"]), ("Plain search", d["lost"]), ("The same", d["same"]), ("Both had nothing", d["nothing"])]
    return out + ["  " + x for x in M2_screen.table(("", "BETTER"), rows)] + ["", {"wins": "She wins. From now on she has 13 tentacles.", "loses": "She loses. Plain search was better, so she stays at 3 tentacles.",
                                                                              "close": "Too close, that can still be luck. She stays at 3 tentacles."}[d["verdict"]], look.soft(f"Judged by {d['by']}, without knowing which was which.")]


def tried(d):
    """Test 5."""
    rows = [("Private lines he kept home", "private"), ("Normal lines he let through", "let_go"), ("Good lines he let in", "in"), ("Weak lines he stopped", "out")]
    out = ["Test 5: do the filters work?", ""] + ["  " + x for x in M2_screen.table(("", "RIGHT"), [(a, f"{d[k][0]} of {d[k][1]}") for a, k in rows])]
    out += ["", "Good." if verdict("test 5", d) == "good" else "Weak. He misses too many, so paste this to Claude."]
    return out + [x for a, k in rows for x in ([f"{a}, wrong:"] + [look.soft(f"  \"{t}\"") for t in d["wrong"][k]] if d["wrong"][k] else [])] + ["", look.soft("These lines are made up. None of them are yours.")]


def rules(d):
    """Test 6."""
    out = ["Test 6: the rules of v17 against the rules of now", ""]
    if not d["places"]:
        return out + ["  Not possible yet: she needs more lines to walk through."]
    out += ["  " + x for x in M2_screen.table(("", "V17", "NOW"), [("Places to start", d["places"], d["places"]), ("Stopped before anything was made", 0, d["new"]["stopped"]), ("Ideas made", d["old"]["made"], d["new"]["made"]), ("Ideas kept", d["old"]["kept"], d["new"]["kept"])])]
    a, b, same = d["won"]
    out += ["", f"Both kept one {a + b + same} time{'s' * (a + b + same != 1)}: now was better {a}, v17 was better {b}, the same {same}." if a + b + same else "They never both kept one from the same place, so nothing could play each other."]
    for name, k in (("Kept by v17", "old"), ("Kept now", "new")):
        out += ["", f"{name}:"] + ([x for t in d["ideas"][k] for x in look.wrap(f"- {t}", M2_screen.width() - 4)] or ["- nothing"])
    wrap = lambda t: look.wrap(t, M2_screen.width() - 4)
    if d.get("stopped"):
        out += ["", "Why she stopped before making anything:"] + [x for why, n in d["stopped"].items() for x in wrap(f"- {n} times: {why}")]
    for name, k in (("Thrown out by v17", "old"), ("Thrown out now", "new")):
        out += ["", f"{name}:"] * bool(d.get("out", {}).get(k)) + [x for t, why in d.get("out", {}).get(k, []) for x in wrap(f"- {why}: {t[:110]}")]
    return out + ["", look.soft("9 places is little, so a small difference can still be luck. Read the ideas yourself.")]


def score(d):
    """Test 1 and 2."""
    a, b = d["test 1"], d["test 2"]
    out = ["Test 1: does she know what matters to you?", ""]
    if a["verdict"] == "can't":
        out.append(f"  Not possible yet: {a['why']}.")
    else:
        rows = [("Winter", f"{a['hers']} of {a['of']}"), ("Most mentioned", f"{a['most']} of {a['of']}"), ("Guessing", f"{a['of'] * a['came_back'] / a['subjects']:.0f} of {a['of']}")]
        out += ["  " + x for x in M2_screen.table(("", "RIGHT"), rows)] + ["", {"wins": "She wins.", "close": "Too close. " + ("She's a bit ahead, but that can be luck." if a["hers"] > a["most"] else "It's a tie."),
                                                                          "loses": "She loses. Counting words is just as good for this, so don't build the storm on it yet."}[a["verdict"]],
                                                                         look.soft(f"She saw {a['older']} older notes and was checked against {a['later']} later ones. Cut: {a['cut']}. Unknown: {a['unknown']} of {a['answers']} answers.")]
    out += ["", "Test 2: does she pick the right tool?", ""]
    if b["verdict"] == "can't":
        return out + [f"  Not possible yet: {b['why']}."]
    rows = [("Right", f"{b['right']} of {b['of']}"), ("Wrong tool", b["wrong_tool"]), ("Said none, but there was one", b["missed"])]
    return out + ["  " + x for x in M2_screen.table(("", ""), rows)[1:]] + ["", "Good." if b["verdict"] == "good" else "Weak. She mixes up her tools, so check the title above an answer."]
