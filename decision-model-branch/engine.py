"""The engine: runs S2 to S5 in order, and lets the wheel steer. Code decides every next step, never the AI.

  S2 find -> S3 rank -> S4 truth against truth -> it's close?   back to S2, looking a new way (3 rounds at most)
                                               -> one wins?     S5 Qwen picks the number -> H1 heal -> the wheel -> S6 show
                                                                doesn't make sense to him? back to S2

NEVER_FORGET.md: nothing is generated. The AI can only answer with numbers (only_picks.py).
What's switched on is in settings.py. The truth test decides that (truth-test/run.py), not a guess.

Yes / no questions, "coffee or tea?" and "anything else?" stay with Winter's own rules, because those are good at it.
"""
from collections import deque
from dataclasses import replace
from functools import cached_property

import S2_find
import S3_rank
import S4_bar
import S5_pick
import S6_show
import settings
import T6_private
import words as counting
from chat import OnTheWheel, Turn                # the wheel from part 1
from core import colors
from healing import H1_finish, H2_look_again, H3_why
from marks import MATCH, NO_MATCH, Claim, Pick
from only_picks import OnlyPicks
from pink import BRAIN, CHECKER, Into, quiet
from T5_answer_key import one_line, same_question
from talk import C1_kinds, C2_nothing_new
from test_stack.brain import motor, thalamus
from test_stack.joined.checks import Result
from test_stack.joined.one_answer import Report
from transport import classify, templates
from transport.engine import TransportResult
from transport.packer import cosmetic, pack

SMALL = 16                                       # words: a reply to small talk is short
FAR = 300                                        # how many close lines to look through for a reply. Most of them bring up something new
CHAT = "chat: "                                  # in front of small talk in your answer key, so it never mixes with a real question


class Engine(OnTheWheel):
    def __init__(self, base, wheel, switches=None):
        super().__init__(base, wheel)
        self.set = switches or settings.load()               # what's switched on
        if self.llm is not None:                             # rule 3: from here on, the AI can only pick numbers
            self.llm = OnlyPicks(self.llm)
        model = self.inner.inner
        model.llm = OnlyPicks(model.llm) if model.llm is not None else None
        self.said, self.chatting, self.fitting = deque(maxlen=8), None, []       # her last replies in small talk, what it was about, and what else would fit
        self.show = quiet()                                  # the pink bar. The chat puts a real one here for every message
        self.make_bar = lambda: Into(self.show, BRAIN)       # Winter's own parts speak through the same bar
        self.inner.make_bar = lambda: Into(self.show, CHECKER)
        self.fresh()

    def fresh(self):
        self.fights, self.path, self.thrown, self.said_none, self.fell_back = [], ["S1"], {}, False, ""
        self.added, self.words, self.why = {}, {}, ""        # H1: {row that was added: the row it belongs to}, {row: its one-word half}   H3: why she isn't sure

    def answer(self, question, exclude=frozenset(), tone_source=None):
        self.fresh()
        self.chatting = None
        res = super().answer(question, exclude, tone_source=tone_source)
        if self.drive is not None:
            for _, v in self.drive.thrown:
                self.path += v.trail
            if self.drive.claim is not None:
                self.path += self.drive.verdict.trail
        if not res.used_ids and res.route.startswith("idk"):      # Winter's "never talked about that" isn't always true
            res = self._unsure(question, tone_source, S6_show.nothing(self.thrown))
        if not res.used_ids:
            self.why = H3_why.reason(self) or "nothing"
            self.path.append("H3")
        self.path.append("S6")
        return res

    @property
    def first(self):
        """The first line of the last answer that she picked herself, not one that was only added to finish a sentence."""
        return next((r for r in (self.turn.rows if self.turn else []) if r not in self.added), None)

    def first_answer(self, question, exclude, tone_source):
        q, c = classify.unslang(question), self.brain.c
        if exclude or classify.question_type(q) == "yes_no" or classify.compare_options(q) \
                or not thalamus.wants_memory(question, c.persona_name, c.owner_handles) or not S3_rank.ready(self.brain):
            return self._winters_way(question, exclude, tone_source)
        try:
            return self._loop(question, tone_source, self.show.stage)
        except Exception as e:                               # the loop broke: Winter's own way still works
            self.fresh()
            self.fell_back = f"{type(e).__name__}: {str(e)[:60]}"
            return self._winters_way(question, exclude, tone_source)

    def _winters_way(self, question, exclude, tone_source):
        """Her own rules answer. If a line in it is cut off, the missing half is put next to it."""
        self.path += ["S2", "S3", "S5"]
        res = super().first_answer(question, exclude, tone_source)
        try:
            return self._finish_lines(question, res)
        except Exception:                                    # healing never costs you the answer
            return res

    def _steer(self, question, res, exclude, tone_source):
        self.show.stage("wheel", "is it true?")
        return super()._steer(question, res, exclude, tone_source)

    def _loop(self, question, tone_source, stage):
        self.last = Report()
        t = self.thought = S2_find.start(self.brain, question, self.wheel.now)
        if t.private:
            res = self._unsure(question, tone_source, templates.pick("PRIVATE", classify.tone(tone_source or question)))
            res.route = "private"
            return res
        picked, again, called = [], True, []
        for n in range(1, self.set.rounds + 1):
            stage("find", f"round {n}")
            new = called + S2_find.look(self.brain, t, n)
            stage("rank", f"round {n}")
            best = S3_rank.rank(self.brain, t, new, n, self.wheel, self.thrown, self.set)
            stage("fight", f"round {n}")
            f = S4_bar.fight(self.brain, t, best, new, n, self.fights[-1] if self.fights else None, self.set)
            self.show.versus([(name, s.points / 10, S6_show.words(self.brain, s)) for name, s in zip("AB", f.stacks)])
            called = S4_bar.challenge(self.brain, t, f)
            if called and n < self.set.rounds:
                f.says = S4_bar.AGAIN                        # the opposite has to get its chance first
            self.fights.append(f)
            self.path += ["S2", "S3", "S4"]
            t.order = best + [h for h in self.brain.h.ranked(t) if h not in best]      # for "that's wrong": her next best lines
            if f.says == S4_bar.AGAIN:
                continue
            if f.says == S4_bar.NOT_SURE:
                break
            picked, again = self._pick(question, best, f, stage)
            if picked or not again:
                break                                        # else: it doesn't make sense yet, so loop again
        if not picked:
            return self._unsure(question, tone_source, S6_show.nothing({} if self.fights[-1].winner else self.thrown))
        items = self.brain.h.items
        self.last.used = [Result(items[h.item]["row"], items[h.item]["text"], h.addr, list(h.found), h.judged) for h in picked]
        return self._build(question, [r.row for r in self.last.used], tone_source, "engine")

    def _pick(self, question, best, f, stage):
        """(the lines that answer it, look again?)"""
        if f.far_ahead:
            return [f.winner.top], False                     # no need to ask the AI
        stage("pick", "Qwen picks a number")
        self.path.append("S5")
        order = f.winner.hits + (f.other.hits if f.other else [])
        choices = [h for h in order + [h for h in best if h not in order] if h.judged >= S4_bar.LEAST][:S3_rank.KEEP]
        what, numbers = S5_pick.pick(question, [self.brain.h.items[h.item]["text"] for h in choices], self.llm, self.brain.c.persona_name,
                                     self.set.votes)
        if what == S5_pick.PICKED:
            return [choices[n] for n in numbers], False
        last = len(self.fights) >= self.set.rounds
        if what == S5_pick.NONE:                             # it doesn't make sense to him: loop again, if there's a round left
            self.said_none = True
            return ([f.winner.top] if last and f.says == S4_bar.WINS else []), not last
        if f.says == S4_bar.TIE:                             # he didn't answer, so the evidence speaks
            return [f.winner.top, f.other.top], False
        return ([f.winner.top] if f.says == S4_bar.WINS or f.winner.trust >= S4_bar.REST else []), False

    def _build(self, question, rows, tone_source, route):
        """The evidence transport model brings the real lines. Fixed small words connect them. Nothing is written by an AI."""
        rows, goes_on, words = self._halves(question, rows[:3], route)
        q, items = classify.unslang(question), self.brain.h.store.rows
        kind, tone = classify.question_type(q), classify.tone(tone_source or question)
        vessels = pack([dict(items[r], idx=r) for r in rows], q, len(rows))
        res = self.inner.inner._finish(templates.pick("MENTIONED" if kind == "yes_no" else "FOUND", tone), vessels, kind,
                                       False, route, {"qtype": kind, "tone": tone})
        first = templates.pick("MENTIONED", tone) + " " if kind == "yes_no" else ""
        lines = [(v["display"], (items[r].get("ts") or items[r].get("date") or "")[:10]) for v, r in zip(vessels, rows)]
        stuck = {n for n, r in enumerate(rows) if n and goes_on.get(r) == rows[n - 1]}
        words = {n: H1_finish.small(cosmetic(words[r].words).rstrip(".")) for n, r in enumerate(rows) if r in words}

        def swap(text, paint):
            below = text.split("\n", 1)[1] if "\n" in text else ""
            return first + S6_show.connect(lines, paint, stuck, words) + ("\n" + S6_show.without(below, {n + 1 for n in stuck}) if below else "")
        res.text, res.display = swap(res.text, lambda x: x), swap(res.display, colors.green)
        return res

    # ---------- H1: a cut-off sentence gets its other half ----------
    def _may_show(self, question):
        """The wheel decides if a missing half may be shown. A one-word half has no address, so there it's only: is it private?"""
        def ok(words, row):
            if row is None:
                return T6_private.check(words, self.wheel.topics).result == MATCH
            return self.wheel.check(Claim(question, (self.pick(row),))).result != NO_MATCH
        return ok

    def _healed(self):
        self.show.stage("heal", "finishing a cut-off sentence")
        self.path += ["H1"] if "H1" not in self.path else []

    def _halves(self, question, rows, route=""):
        """(the rows with their missing halves, {row: the row it goes on from}, {row: its one-word half})"""
        try:
            new, goes_on, added, words = H1_finish.mend(self.brain.h, self.wheel.sources, rows, self._may_show(question))
        except Exception:                                    # healing never costs you the answer
            return rows, {}, {}
        if route == "answer_key":                            # what you told her stays the way you told her. Only one word can still be put behind it
            new, goes_on, added = rows, {}, {}
        if goes_on or words:
            self._healed()
        self.added.update(added)
        self.words.update(words)
        return new, goes_on, words

    def _finish_lines(self, question, res):
        """The same for an answer that Winter wrote herself. The words around it stay hers."""
        rows = list(res.used_ids)
        if not rows or res.route in ("private", "answer_key"):
            return res
        items, ok, text, display = self.brain.h.items, self._may_show(question), res.text, res.display
        for row in list(rows):
            p = H1_finish.partner(self.brain.h, self.wheel.sources, row) if len(self.added) + len(self.words) < 2 else None
            if p is None or p.row in rows or not ok(p.words, p.row):
                continue
            n, quote = rows.index(row) + 1, items[row]["text"]
            new = H1_finish.into(text, n, quote, p)
            shown = H1_finish.into(display, n, quote, p, colors.green) if display else ""
            if new is None or shown is None:
                continue
            text, display = new, shown
            if p.row is None:
                self.words[row] = p
            else:
                rows.insert(n if p.where == "after" else n - 1, p.row)
                self.added[p.row] = row
        if not self.added and not self.words:
            return res
        self._healed()
        return replace(res, text=text, display=display, used_ids=rows)

    # ---------- small talk: a real line of yours ----------
    @cached_property
    def messages(self):
        """All your messages, straight from the chat file. If that can't be opened: the ones in Winter's memory."""
        try:
            found = counting.every_message(self.wheel.sources, self.wheel.topics)
        except Exception:
            found = []
        return found or counting.messages(self.brain.h.store.rows, self.brain.book.by_message())

    @cached_property
    def talk(self):
        return C1_kinds.Lines([(m.addr, m.text) for m in self.messages])

    def reply(self, message, kind=""):
        """The Pick that fits as a reply, or None. kind = what C1 says it is: then rules pick, and it takes no time.
        Anything else: your lines that are close to it and bring up nothing new, and Qwen picks a number."""
        self.fresh()
        self.last = self.drive = self.turn = None
        self.chatting, stage = CHAT + message, self.show.stage
        taught, not_this = self._taught(message, kind)
        real = lambda p: one_line(p.words) not in not_this and not C1_kinds.HURT.search(classify.norm(p.words)) \
            and self.wheel.check(Claim("", (p,))).result != NO_MATCH
        lines = lambda k: [p for p in (Pick(*x) for x in self.talk.answers(k, message)) if real(p)]
        ago = {words: n for n, words in enumerate(self.said)}
        new = lambda options: sorted(options, key=lambda p: ago.get(one_line(p.words), -1))       # what she hasn't said yet first, then what's longest ago

        stage("find", f"your lines for: {kind}" if kind else "what you said in moments like this")
        taught = [p for p in taught if real(p)]
        self.fitting = taught + (lines(kind) if kind else [])
        if self.fitting or kind == "question":               # you taught her this one, or rules know what fits. A question she can't know is never guessed
            self.path += ["C1"]
            stage("pick", "rules pick")
            return self._say_it(message, new(taught or self.fitting)[0] if self.fitting else None)

        b, h = self.brain, self.brain.h
        t = self.thought = S2_find.start(b, message, self.wheel.now)
        if t.private:
            self.why = "private"
            return None
        t.since = t.until = None
        may, seen = h.allowed(t), set()
        fits = lambda p: one_line(p.words) not in self.said and C2_nothing_new.fits(p.words, message) and real(p)
        look = lambda places: H2_look_again.fits(b, fits, places, seen, S3_rank.KEEP - 2, SMALL)
        easy = [k for k in ("ok then", "wow", "laugh") if kind != "sad" or k == "wow"]       # "nice" or "damn" fits nearly anything

        def ask(options, *kinds):
            options = options + [p for k in kinds for p in new(lines(k))[:1]]
            stage("pick", "Qwen picks a line that fits")
            self.fitting += [p for p in options if p not in self.fitting]
            what, n = S5_pick.reply(message, [p.words for p in options], self.llm, b.c.persona_name)
            return what, options[n[0]] if n else None

        self.path += ["S2", "C2", "S5"]
        near = h._top(h.key_vectors @ t.vector, may, FAR) if h.has_keys else []
        what, pick = ask(look(H2_look_again.in_turns(near, h._top(h.vectors @ t.vector, may, FAR))), *easy[:2])
        if what == S5_pick.NONE:                             # none of them fits: look once more before giving up
            stage("heal", "looking once more")
            self.path += ["H2", "S5"]
            what, pick = ask(look(H2_look_again.more(b, t, message, may)), *easy[2:])
        if pick is None:                                     # then your own "what" or "huh" is the honest answer
            self.why = "no line fits"
            self.path.append("H3")
            pick = next(iter(new(lines("nothing fits"))), None)
        return self._say_it(message, pick)

    def _say_it(self, message, pick):
        self.show.stage("wheel", "is it really yours?")
        self.turn = Turn(CHAT + message, [pick] if pick is not None else [])
        self.path += ["T1", "T6", "S6"] if pick is not None else ["S6"]
        if pick is not None:
            self.said.append(one_line(pick.words))
        return pick

    def _taught(self, message, kind):
        """(lines you said fit here, words you said don't). What you say about one hello counts for every hello."""
        right, wrong = [], set()
        for e in self.wheel.key.data.values():
            q = e["question"]
            if q.startswith(CHAT) and (same_question(q) == same_question(CHAT + message) or (kind and self.talk.kind(q[len(CHAT):]) == kind)):
                right += [Pick(*p) for p in e["right"]]
                wrong |= {one_line(w) for _, w in e["wrong"]}
        return right[::-1], wrong - {one_line(p.words) for p in right}

    # ---------- "that's wrong" works for small talk too. There the lines are Picks, not places in Winter's memory ----------
    def pick(self, row):
        return row if isinstance(row, Pick) else super().pick(row)

    def others(self, question, skip=(), strict=True):
        if question != self.chatting:
            return super().others(question, skip, strict)
        gone, out = {one_line(p.words) for p in skip}, []
        for p in self.fitting:
            if one_line(p.words) not in gone:
                gone.add(one_line(p.words))
                out.append(p)
        return out

    @staticmethod
    def _unsure(question, tone_source, text):
        return TransportResult(text, "not_sure", [], {"qtype": classify.question_type(classify.unslang(question)),
                                                      "tone": classify.tone(tone_source or question)})

    # ---------- what you see ----------
    def _fights(self):
        return S6_show.rounds(self.fights, lambda i: self.brain.h.items[i]["text"], lambda points: settings.meant(self.set, points))

    def block(self):
        steps = S6_show.steps(self.path)
        if self.drive is None and not self.broke:            # no answer, so there was nothing to steer
            why = H3_why.WHY.get(self.why, "")
            out = [f"\n🧭 {motor.pink(' steering wheel ')} 🛑 not sure" + (f": {why}" if why else "")] + self._fights() + S6_show.away(self.thrown)
            return "\n".join(out + [steps, "   " + colors.dim("know the answer? type: that's wrong")])
        lines = super().block().split("\n")
        head = next((n for n, x in enumerate(lines) if "steering wheel" in x), 0) + 1
        more = self._fights()
        rows = self.turn.rows if self.turn else []
        for row, of in self.added.items():
            if row in rows and of in rows:
                more.append("   " + colors.dim(f"🩹 healed: [{min(rows.index(row), rows.index(of)) + 1}] was cut off, so what you typed right after it is there too"))
        for row, half in self.words.items():
            if row in rows:
                more.append("   " + colors.dim(f'🩹 healed: [{rows.index(row) + 1}] was cut off. "{half.words}" is what you typed right after it ({half.file} line {half.line})'))
        if self.fell_back:
            more.append("   " + colors.dim(f"the loop broke, so this is Winter's own way ({self.fell_back})"))
        shown = {p.addr for p in self.drive.claim.picks} if self.drive and self.drive.claim else set()
        newer = self.fights[-1].winner.newer if self.fights and self.fights[-1].winner else ""
        if newer and newer not in shown:
            more.append("   " + colors.dim(f"⚡ a newer message says the opposite. type: read {newer}"))
        tail = lines[head:]
        last = tail.pop() if tail and "type:" in tail[-1] else None
        return "\n".join(lines[:head] + more + tail + S6_show.away(self.thrown, shown) + [steps] + ([last] if last else []))
