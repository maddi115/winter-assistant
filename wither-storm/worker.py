#!/usr/bin/env python
"""The part that reads your files. Its own program: storm.py starts it, gives it one job, and hears what it does.

It locks itself before it reads anything (W10). It never gets a key. If it wants MiniMax, or wants to ask you something, it has to ask storm.py.
Everything goes over one line of JSON at a time.
"""
import json
import os
import sys
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent


class Pipe:
    def __init__(self, out, inp):
        self.out, self.inp = out, inp

    def send(self, **what):
        self.out.write(json.dumps(what, ensure_ascii=False) + "\n")
        self.out.flush()

    def ask(self, what):
        self.send(**what)
        line = self.inp.readline()
        if not line:
            raise SystemExit(0)                               # Winter was closed
        return json.loads(line)


def main():
    pipe = Pipe(os.fdopen(os.dup(1), "w", encoding="utf-8"), sys.stdin)
    os.dup2(2, 1)                                             # whatever else gets printed doesn't end up between the messages
    job = json.loads(sys.stdin.readline())
    sys.path[:0] = [str(HERE), str(HERE / "preliminary-filters")]
    from W10_safety import NoLock, Place, lock
    place = Place(job.get("base"))
    try:
        place.make()
        lock([place.learned, place.data])                     # first the lock, then everything else
    except (NoLock, OSError) as e:
        pipe.send(done={"trouble": f"Linux can't lock me, so I don't read anything ({e})."})
        return
    os.environ["TMPDIR"] = str(place.data)
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(HERE.parent / "decision-model-branch"))
    import paths  # noqa: F401  (makes Winter findable)
    sys.path[:0] = [str(HERE), str(HERE / "preliminary-filters")]
    try:
        pipe.send(done=Work(pipe, place, job).run())
    except Exception as e:
        traceback.print_exc()
        pipe.send(done={"trouble": f"That broke ({type(e).__name__}: {str(e)[:160]}). What was finished is saved."})


def price(letters):
    """About what MiniMax asks for this many letters, in dollars: reading them, and thinking about them afterwards. The 13 battles are most of the 12 cents."""
    return round(letters / 24_000 * 0.0055 + 0.12, 2)


class Work:
    def __init__(self, pipe, place, job, llm=None):
        from H1_you import You
        from L4_bank import Bank, make_room
        from W5_writer import Far, Mind, Near
        self.pipe, self.place, self.job, self.tell = pipe, place, job, lambda x: pipe.send(say=x)
        self.fresh, self.slips = make_room(place), []
        import W1_files, W3_chats
        self.chats = W1_files.CHATS[0] = W3_chats.Chats(job.get("book") or place.data / "none.db", job.get("owners", ()), job.get("private", ()))
        W1_files.TOPICS[:] = job.get("topics", ())
        import L11_age
        L11_age.MONTHS[0] = job.get("old", 3)
        self.bank = Bank(place.db)
        self.llm = llm
        self.near = Near(self) if llm is None else Near(llm)
        self.far = Far(pipe.ask, job["do"] not in ("ask", "look")) if job.get("online") else None
        self.mind = Mind(self.near, self.far)
        self.you = You(job.get("mode", "alone"), self._ask_you, self.bank)

    def chat_json(self, *a, **k):
        """Qwen is only started when the first question comes, so counting files is fast."""
        if self.llm is None:
            from core.llm_ollama import OllamaLLM
            self.llm = OllamaLLM(self.job["model"], num_ctx=self.job.get("num_ctx", 4096), think=False, timeout=self.job.get("timeout", 90), warm_up=False)
        return self.llm.chat_json(*a, **k)

    def _ask_you(self, kind, text, says):
        got = self.pipe.ask({"want": "you", "kind": kind, "text": text, "says": says})
        return got.get("answer", "skip"), got.get("why", "")

    def run(self):
        from W10_safety import holds
        if not holds():                                       # tried again right before the work: no lock, no reading
            return {"trouble": "I'm not locked, so I don't read anything."}
        from W5_writer import Enough
        try:
            return getattr(self, "do_" + self.job["do"])()
        except Enough as e:                                   # what was finished is saved, and the next time she goes on from there
            return {"trouble": f"She stopped, because {e}. What was finished is saved. Do it again tomorrow."}

    def _files(self):
        import W1_files
        if self.job["paths"]:
            f = W1_files.look(self.job["paths"], self.job.get("home", False), self.job.get("without", ()))
        else:
            f = W1_files.Found()
        if self.job.get("chats"):                             # one day of chatting is like one note
            days = self.chats.files()
            f.files += days
            if not days and not f.files:
                f.trouble = "I can't find your chat messages." + (f" ({self.chats.trouble})" if self.chats.trouble else " Winter needs them first: python test_stack/setup_brain.py")
        return f

    def do_look(self):
        import L0_read
        from W1_files import is_chat
        f = self._files()
        notes = [x for x in f.files if not is_chat(x[0])]
        known = {n["path"]: n["stamp"] for n in self.bank.all("SELECT path, stamp FROM notes WHERE print<>''")}
        new = [x for x in f.files if known.get(x[0]) != L0_read.stamp_of(x[0])]
        again = sum(len(r["text"]) + 8 for r in self.bank.all("SELECT text FROM lines WHERE state='kept' AND by<>'you' AND pass<17"))
        return {"files": len(notes), "kinds": f.kinds(), "skipped": f.skipped, "trouble": f.trouble, "days": len(f.files) - len(notes), "messages": sum(len(self.chats.days[x[0]]) for x in f.files if is_chat(x[0])),
                "new": len(new), "price": price(sum(self._letters(x) for x in new) + again)}

    def _letters(self, x):
        """How many letters MiniMax gets. Of a chat only the real sentences go."""
        from W1_files import is_chat
        return sum(len(p.text) + 8 for p in self.chats.days[x[0]] if p.fine) if is_chat(x[0]) else x[1]

    def _question(self, asked):
        """Your question is checked like every other line. Private? Then MiniMax isn't used for it at all."""
        import W1_files
        from W5_writer import Mind
        self._guard()
        g = W1_files.GUARD[0]
        if g is not None and asked:
            g.check([asked], "question")
            if g.stays(asked):
                self.tell("that's private, so only Qwen looks at it")
                self.far, self.mind = None, Mind(self.near)

    def _guard(self, files=()):
        """Before anything goes online: Qwen looks at every line on this PC, and so at everything she saved. What isn't checked can't go out."""
        if self.far is None:
            return 0
        import L0_read, F1_private, W1_files, W7_pick
        g = F1_private.Guard(self.bank, self.near, self.tell)
        notes, texts = bool(self.job.get("topics")), []
        for path, *_ in files:
            chat = W1_files.is_chat(path)
            if not chat and not notes:                        # you let private topics in for your notes
                continue
            try:
                parts = W1_files.parts(path)
            except OSError:
                continue
            ai = {} if chat else L0_read.by_rules(parts)
            for p in parts:
                if chat and not p.fine or not W1_files.allowed(path, p, self.job.get("topics", ())):        # a password, or a word from your private list: that stays home anyway, so Qwen doesn't get it either
                    continue
                if ai.get(p.at) == "ai" or not p.fine:        # what an AI wrote, titles and scraps in a note: by words only, or Qwen would read for hours
                    g.known.setdefault(F1_private.key(p.text), F1_private.words(p.text))
                else:
                    texts.append(p.text)
        g.check(texts, "lines")
        W1_files.GUARD[0] = g
        home = F1_private.sweep(self.bank, self.place, g, notes)
        W7_pick.look_back(self.bank)
        return home

    def _worth(self, topic=None):
        """Filter 3, before she makes anything: which lines are worth an idea? Then what you said something newer about."""
        import F1_private, F3_worth_it
        got = F3_worth_it.look(self.bank, self.near, self.tell, topic)
        if got[1]:
            F1_private.put_right(self.bank, self.place)       # a topic with too few lines left is put away, and checks without their line go too
        return got

    def _voice(self, files=()):
        """How you write, learned from your messages. What's clearly an AI in the notes of this run shows her the other side."""
        import L0_read, W1_files
        from F2_your_words import Voice
        theirs = [r["text"] for r in self.bank.all("SELECT text FROM lines WHERE state='saved' AND who='ai'")]
        for path, *_ in files[:200]:
            if len(theirs) < 4000 and not W1_files.is_chat(path):
                try:
                    parts = W1_files.parts(path)
                    said = L0_read.by_rules(parts)
                    theirs += [p.text for p in parts if said.get(p.at) == "ai" and p.fine]
                except OSError:
                    continue
        return Voice(self.chats.all_text(), theirs)

    def _read(self):
        import W1_files
        f = self._files()
        if not f.files:
            return None, [], 0
        self.tell(f"reading {len(f.files):,} notes and days")
        lines, hidden = W1_files.read(f.files, self.job.get("topics", ()))
        return f, lines, hidden

    def _slip(self, e):
        """An answer she couldn't use. Written down, and the run goes on."""
        self.slips.append(f"{type(e).__name__}: {str(e)[:120]}")

    def do_learn(self):
        import L0_read, L2_diamonds, L5_learned, F1_private, W1_files, W2_body
        from W5_writer import Enough
        b, mind = self.bank, self.mind
        aside = self._guard(self._files().files)
        f, lines, hidden = self._read()
        if not lines:
            return {"trouble": (f.trouble if f else self._files().trouble) or "There's nothing in there I can learn from."}
        before = {r["key"] for r in b.all("SELECT key FROM lines WHERE state='kept'")}
        new = L0_read.todo(b, f.files)
        for path, same in W1_files.twins(f.files).items():
            b.do("INSERT INTO twins VALUES(?,?) ON CONFLICT(path) DO UPDATE SET same=excluded.same", path, same)
        fresh = {x[0] for x in new}
        for x in f.files:                                     # read before, and still the same: then the price knows that too
            if x[0] not in fresh:
                b.do("UPDATE notes SET stamp=? WHERE path=?", L0_read.stamp_of(x[0]), x[0])
        self.tell("learning how you write")
        voice = self._voice(f.files)
        done, enough = set(), ""
        if self.far:
            try:
                done = L0_read.read_all(b, mind, f.files, self.job.get("topics", ()), self.you, self.tell, self._slip, voice)
            except Enough as e:                               # the money for reading is used up. She thinks about what she has, and reads on the next day
                enough, self.far.why = str(e), ""
                left = {x[0] for x in L0_read.todo(b, f.files)}
                lines = [x for x in lines if x.file not in left]
                done = {x[0] for x in f.files}
        less = 0
        if self.far and not enough:
            try:
                less = L0_read.stricter(b, mind, self.tell)
            except Enough as e:
                enough, self.far.why = str(e), ""
            F1_private.put_right(b, self.place)
        unread = len(L0_read.todo(b, f.files)) if self.far else 0
        mine, ai, asked = L0_read.yours(b, lines, voice)
        special = L2_diamonds.rarity(mine)
        rest = [x for x in mine if x.file not in done]        # without internet, or what MiniMax couldn't read
        if rest:
            L2_diamonds.pick(L2_diamonds.candidates(rest, b.seen()), self.near, self.you, b, self.tell)
        out = {"up": 0, "down": 0, "made": 0, "insights": 0, "thrown": 0}
        weak = self._worth()[1]
        try:
            self._think(b, mind, mine, special, out)
        except Enough as e:                                   # saved after every step, so she goes on right here the next day
            enough = str(e)
        L5_learned.pages(b, self.place)
        try:
            graph = W2_body.build(b, self.place)
        except Exception as e:                                # everything is safe in storm.db, and the graph is made again the next time
            graph = f"{type(e).__name__}: {str(e)[:80]}"
        kept = [r for r in b.all("SELECT key FROM lines WHERE state='kept'") if r["key"] not in before]
        chats = sum(1 for x in f.files if self.chats.days.get(x[0]) is not None) if self.job.get("chats") else 0
        return {"files": len(f.files) - chats, "days": chats, "new": len(new), "lines": len(lines), "hidden": hidden, "ai": ai, "asked": asked, "kept": len(kept), "topics": [self._topic(t) for t in b.topics()],
                "up": out["up"], "down": out["down"], "actions": out["made"], "insights": out["insights"], "thrown": out["thrown"], "enough": enough, "unread": unread, "voice": voice.ready, "aside": self._aside(f.files),
                "left": len(L2_diamonds.candidates(rest, b.seen(), 10 ** 9)) if rest else 0, "graph": graph, "qwen": self.near.asked, "offline": self.far.why if self.far and not enough else "",
                "slips": self.slips, "fresh": self.fresh, "home": aside, "less": less, "weak": weak, "read": len(lines) + hidden, "all": sum(len(self.chats.days.get(x[0], ())) for x in f.files)}

    def _aside(self, files, most=4):
        """A few of the lines that she thinks aren't yours, so you can see if that's right."""
        here = {x[0] for x in files}
        return [[n["sample"], Path(n["path"]).name] for n in self.bank.all("SELECT path, sample FROM notes WHERE sample<>'' AND yours=0 ORDER BY read_at DESC, path") if n["path"] in here][:most]

    def _think(self, b, mind, mine, special, out):
        """Topics, checks, insights and actions, from what was read. out is filled in along the way, so a stop halfway loses nothing."""
        import L3_checks, L5_learned, L8_insights, L11_age
        changed = L5_learned.sort_all(b, mind, special, self.tell) if self.far and mind.online else None
        if changed is None:
            changed = L5_learned.make_topics(b, self.near, special, self.tell)
        changed |= {t["id"] for t in b.topics() if not t["done"]}              # also what was cut off the last time
        for n, t in enumerate(sorted(changed), 1):
            self.tell(f"writing up what I learned · topic {n} of {len(changed)}")
            try:
                L5_learned.write_up(b, t, mind, self.you, self._slip)
            except Exception as e:
                self._slip(e)
            L5_learned.pages(b, self.place, {t})              # saved after every topic
        out["up"], out["down"] = L3_checks.prove(b, mind, mine, special, self.tell, self._slip)
        L5_learned.pages(b, self.place)
        if self.far and mind.online:
            out["insights"], out["thrown"] = L8_insights.find(b, mind, special, self.you, self.tell, self._slip)
            L11_age.look(b, self.near, self.tell)
            L5_learned.pages(b, self.place)
        out["made"] = self._do_next(changed)

    def _do_next(self, topics, most=5):
        """One action for each of the best topics that have none open. This fills DO_NEXT.md"""
        import L7_tools
        b, made = self.bank, 0
        rows = [t for t in b.topics() if t["title"] and not b.asleep(t["id"]) and len(b.good_of(t["id"])) >= 2]
        rows.sort(key=lambda t: (not b.is_tool(t["id"]), t["id"] not in topics, -len(b.lines_of(t["id"]))))
        for t in rows[:most]:
            if b.one("SELECT 1 FROM actions WHERE topic=? AND state='open'", t["id"]):
                continue
            self.tell(f"looking for one thing you can do · {t['title']}")
            try:
                made += L7_tools.use(b, self.mind, self.you, self.place, t["id"], f"What should I do next about {t['title']}?")["action"] is not None
            except Exception as e:
                self._slip(e)
        return made

    def _topic(self, t):
        import L4_bank
        from L5_learned import needs
        b = self.bank
        return {"needs": needs(b, t["id"]), "id": t["id"], "title": t["title"], "slug": t["slug"], "lines": len(b.lines_of(t["id"])), "trusted": len(b.checks(t["id"], L4_bank.TRUSTED)),
                "trial": len(b.checks(t["id"], L4_bank.TRIAL)), "asleep": len(b.checks(t["id"], L4_bank.ASLEEP)), "tool": b.is_tool(t["id"])}

    def do_ask(self):
        import L5_learned, L7_tools
        asked = self.job["asked"]
        self._question(asked)
        self.tell("which tool fits?")
        t = L7_tools.choose(self.bank, self.mind, asked)
        if t is None:
            near = L7_tools.shortlist(self.bank, asked, 1)
            return {"title": "", "closest_topic": near[0]["title"] if near else ""}
        self._worth(t["id"])
        out = L7_tools.use(self.bank, self.mind, self.you, self.place, t["id"], asked, self.tell)
        L5_learned._front(self.bank, self.place)
        return out

    # ---------------------------------------------------------------- the storm
    def _body(self):
        import W2_body
        self.tell("digging the tunnels")
        W2_body.build(self.bank, self.place)

    def do_storm(self):
        """Lets the storm out. With a problem, the boss first says who does it."""
        import L5_learned, L7_tools, W0_boss, W12_tunnels, W7_pick
        b, problem, near = self.bank, (self.job.get("asked") or "").strip(), ()
        out = {"level": "", "why": "", "answer": None, "paste": ""}
        self._question(problem)
        self._worth()
        b = self.bank
        if problem:
            read = W7_pick.reader(b)
            rows = [r for r in W12_tunnels.material(b) if r["state"] == "kept" or r["who"] != "ai"]
            level, why, about = W0_boss.sort(b, self.mind, problem, rows)
            about = [r for r in about if read(r["id"])]
            out |= {"level": level, "why": why}
            if level == W0_boss.EASY:
                t = L7_tools.shortlist(b, problem, 1)[0]
                return out | {"answer": L7_tools.use(b, self.mind, self.you, self.place, t["id"], problem, self.tell)}
            if level == W0_boss.REALLY:
                self.place.make().mine(self.place.learned / "storm").mkdir(parents=True, exist_ok=True)
                out["paste"] = W0_boss.to_paste(b, problem, about, why)
                self.place.write(self.place.learned / "storm" / "ask_claude.txt", out["paste"] + "\n")
                return out
            near = [r["id"] for r in about]
        self._body()
        got = W7_pick.out(b, self.mind, self.place, problem, near, self.tell, self._slip)
        L5_learned._front(b, self.place)
        return out | got | {"offline": self.far.why if self.far else "", "slips": self.slips}

    def do_ten(self):
        """Test 4. by = "you": you judge, so she only makes the pairs."""
        import W13_ten
        self._guard()
        self._worth()
        self._body()
        pairs = W13_ten.make(self.bank, self.mind, self.place, self.tell, self._slip)
        if not pairs:
            return {"verdict": "can't", "pairs": []}
        if self.job.get("by") == "you":
            return {"pairs": pairs, "verdict": ""}
        return W13_ten.save(self.bank, W13_ten.judged(self.bank, self.mind, pairs, self.tell), "MiniMax and Qwen") | {"pairs": pairs}

    def do_pairs(self):
        """Test 3 without you: MiniMax and Qwen judge, and don't know whose is whose."""
        import L4_bank
        from L9_battle import beats
        b = self.bank
        self._guard()
        self._worth()
        n = {"hers": 0, "plain": 0, "same": 0, "nothing": 0, "by": "MiniMax and Qwen"}
        topics = sorted((t for t in b.topics() if t["title"]), key=lambda t: (-b.is_tool(t["id"]), -len(b.lines_of(t["id"]))))[:10]
        for k, t in enumerate(topics, 1):
            self.tell(f"her advice against plain MiniMax · {k} of {len(topics)}")
            self.job["topic"] = t["id"]
            d = self.do_pair()
            if not d["hers"] or not d["plain"]:
                n["nothing"] += 1
                continue
            got = beats(self.mind, d["hers"], d["plain"], "\n".join("- " + r["text"] for r in b.lines_of(t["id"])[:8]))
            n["same" if got is None or got == 0.5 else "hers" if got > 0.5 else "plain"] += 1
        if n["hers"] + n["plain"] + n["same"]:
            b.do("INSERT INTO tests(time, name, result) VALUES(?,?,?)", L4_bank.now(), "test 3", json.dumps(n))
        return n

    def do_workflows(self):
        """3 workflows as text, from your biggest subjects."""
        import L12_workflows
        self._guard()
        self._worth()
        return L12_workflows.make(self.bank, self.mind, self.place, self.tell, self._slip) | {"offline": self.far.why if self.far else "", "slips": self.slips}

    def do_filters(self):
        """Test 5: made-up lines for the real Qwen. Nothing of yours, and nothing online."""
        import F0_try, L4_bank
        d = F0_try.run(self.near, self.tell)
        self.bank.do("INSERT INTO tests(time, name, result) VALUES(?,'test 5',?)", L4_bank.now(), json.dumps(d))
        return d

    def do_compare(self):
        """Test 6: the rules of v17 against the rules of now."""
        import W14_compare
        self._guard()
        self._worth()
        return W14_compare.run(self.bank, self.mind, self.tell, self._slip) | {"slips": self.slips}

    def do_test(self):
        import L0_read, L1_past
        self._guard(self._files().files)
        f, lines, _ = self._read()
        if not lines:
            return {"trouble": (f.trouble if f else self._files().trouble) or "There's nothing in there to test with."}
        lines, ai, _ = L0_read.yours(self.bank, lines, self._voice(f.files))            # only your own words, or she'd be tested on what an AI wrote
        return {"test 1": L1_past.test_1(self.bank, self.mind, f.files, lines, self.tell), "test 2": L1_past.test_2(self.bank, self.mind, self.tell), "ai": ai}

    def do_pair(self):
        """Test 3, one round: her action, and one from the same writer without your notes."""
        import L7_tools
        import W1_files
        from W5_writer import shape, text
        if W1_files.GUARD[0] is None:
            self._guard()
            self._worth(self.job["topic"])
        t = self.bank.one("SELECT * FROM topics WHERE id=?", self.job["topic"])
        asked = f"What should I do next about {t['title']}?"
        hers = L7_tools.use(self.bank, self.mind, self.you, self.place, t["id"], asked, self.tell)["action"]
        said, by = self.mind.write("test 3, without your notes", 'Give one concrete action, at most 30 words. Reply ONLY as JSON: {"act": "..."}', [], shape(act="str"), asked, 120)
        plain = text(said.get("act"))
        if hers:
            self.bank.do("UPDATE actions SET state='skipped' WHERE id=?", hers["id"])     # it was only for the test
        return {"asked": asked, "hers": hers["act"] if hers else "", "plain": plain, "by": by}


if __name__ == "__main__":
    main()
