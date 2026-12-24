"""The engine: Maddi's stack finds and proves, the pickers pick numbers, the wheel steers. Code decides every next step, never the AI.

  S0 what's the question in it?
  S2 find (the whole stack) -> S3 read -> S4 truth against truth -> it's close?  back to S2, looking a new way (3 rounds at most)
                                                                 -> one wins?    S5 the pickers -> H4 any good? -> H1 finish it -> the wheel -> S6 show
                                                                                 none of them fits? back to S2

  "do you like coffee?"   yes against no (stack/E7_sides.py)
  "cats or dogs?"         cats against dogs, the same way
  "anything else?"        the same pile, without what you already saw

NEVER_FORGET.md: nothing is generated. The AI can only answer with numbers (only_picks.py).
What's switched on is in settings.py. How it all fits together: how-the-architecture-works.md
"""
import re
from collections import deque
from dataclasses import replace
from functools import cached_property
from pathlib import Path

import S0_question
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
from healing import H1_finish, H2_look_again, H3_why, H4_check
from judge import J4_decide
from learning import L1_like, L2_wins
from marks import MATCH, NO_MATCH, Claim, Pick
from only_picks import OnlyPicks
from picker import P1_choose, P5_both
from pink import BRAIN, CHECKER, Into, quiet
from graph_memory.graph_block import blue_dither
from retrieval.cabinet_system import dither
from retrieval.gradient import content_terms
from stack import E5_about, E6_pile, E7_sides
from T5_answer_key import one_line, same_question
from talk import C1_kinds, C2_nothing_new
from test_stack.brain import motor, notes, thalamus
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
        self.wins = lambda question: L2_wins.yours(self.wheel.key.data)      # the truth test puts its own examples here
        self.make_bar = lambda: Into(self.show, BRAIN)       # the brain and the checker speak through the same bar
        self.inner.make_bar = lambda: Into(self.show, CHECKER)
        self.fresh()

    def fresh(self):
        self.fights, self.path, self.thrown, self.said_none, self.fell_back = [], ["S1"], {}, False, ""
        self.quotes = {}                                     # {address of a note: (the line of it, what it hangs under)}
        self.side = {}                                       # E7: {row: +1 it says yes, -1 it says no}
        self.how, self.agreed, self.stay_home, self.dropped = "", False, False, {}       # how the pickers got there, in plain words. H4: {address: why it was dropped}
        p = P1_choose.picker(self.llm)
        if p is not None:
            p.used = []                                      # what this answer costs
        self.added, self.words, self.why = {}, {}, ""        # H1: {row that was added: the row it belongs to}, {row: its one-word half}   H3: why she isn't sure

    def answer(self, question, exclude=frozenset(), tone_source=None):
        self.fresh()
        if not self.wheel.key.find(question):                # "so do you like tea or something" -> "do you like tea"
            question, typed = S0_question.read(question, names=self._me), question
            self.path = ["S0", "S1"] if question != typed else ["S1"]
        self.asking = question
        self.chatting = None
        res = super().answer(question, exclude, tone_source=tone_source)
        if self.drive is not None:
            for _, v in self.drive.thrown:
                self.path += v.trail
            if self.drive.claim is not None:
                self.path += self.drive.verdict.trail
        if not res.used_ids and res.route.startswith("idk"):      # "never talked about that" isn't always true: not finding it isn't the same
            res = self._unsure(question, tone_source, S6_show.nothing(self.thrown))
        someone = E5_about.asks_about_someone(question, self._me)
        if someone and res.route != "private":
            res = S6_show.only_my_side(res, someone)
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
        q, c, someone = classify.unslang(question), self.brain.c, E5_about.asks_about_someone(question, self._me)
        if not (someone or thalamus.wants_memory(question, c.persona_name, c.owner_handles)) or not S3_rank.ready(self.brain):
            return self._transport_model(question, exclude, tone_source)
        yes_no, options = classify.question_type(q) == "yes_no", classify.compare_options(q)
        if not self.set.stack and (exclude or yes_no or options):      # how it was before v10. Only the truth test still does this
            return self._transport_model(question, exclude, tone_source)
        try:
            if someone:                                      # "what did viewer5 say?": only Maddi's side is in here
                question = f"what did you say about {someone}?"
            res = None if exclude else self._versus(question, options, tone_source) if options else self._yes_no(question, tone_source) if yes_no else None
            return res or self._loop(question, tone_source, self.show.stage, exclude)
        except Exception as e:                               # it broke: the transport model by itself still works
            self.fresh()
            self.fell_back = f"{type(e).__name__}: {str(e)[:60]}"
            return self._transport_model(question, exclude, tone_source)

    @property
    def _me(self):
        """Every name that means Maddi or Winter"""
        c = self.brain.c
        return {x.lower() for x in (c.persona_name, getattr(c, "agent_label", ""), "winter", *c.owner_handles) if x}

    def _transport_model(self, question, exclude, tone_source):
        """The evidence transport model answers by itself, like in main.py. If a line in it is cut off, the missing half is put next to it."""
        self.path += ["S2", "S3", "S5"]
        res = super().first_answer(question, exclude, tone_source)
        try:
            return self._finish_lines(question, res)
        except Exception:                                    # healing never costs you the answer
            return res

    def _steer(self, question, res, exclude, tone_source):
        self.show.stage("wheel", "is it true?")
        return super()._steer(question, res, exclude, tone_source)

    def _begin(self, question):
        """A new thought about this question, or None if it's private."""
        self.last = Report()
        self.thought = S2_find.start(self.brain, question, self.wheel.now)
        return None if self.thought.private else self.thought

    def _private(self, question, tone_source):
        res = self._unsure(question, tone_source, templates.pick("PRIVATE", classify.tone(tone_source or question)))
        res.route = "private"
        return res

    def _loop(self, question, tone_source, stage, seen=()):
        """Find, read, fight, pick, check. seen = what you already saw ("anything else?")."""
        t = self._begin(question)
        if t is None:
            return self._private(question, tone_source)
        t.seen = self._same_lines(seen)
        picked, called, self.fights = [], self._like(question, t), []
        for n in range(1, self.set.rounds + 1):
            stage("find", f"round {n}")
            new = called + S2_find.look(self.brain, t, n, self.set)
            self.path.append("S2")
            last, stop = self.fights[-1] if self.fights else None, False
            for again in range(1 + H4_check.AGAIN):          # H4 can throw out a bad line. Then the rest fights again
                stage("rank", f"round {n}")
                best = S3_rank.rank(self.brain, t, new, n, self.wheel, self.thrown, self.set, read=not again)
                stage("fight", f"round {n}")
                f = S4_bar.fight(self.brain, t, best, new, n, last, self.set)
                self._versus_on_screen(f)
                called = S4_bar.challenge(self.brain, t, f)
                if called and n < self.set.rounds:
                    f.says = S4_bar.AGAIN                    # the opposite has to get its chance first
                self.fights[n - 1:] = [f]
                self.path += ["S3", "S4"]
                t.order = best + [h for h in self.brain.h.ranked(t) if h not in best]      # for "that's wrong": her next best lines
                if f.says in (S4_bar.AGAIN, S4_bar.NOT_SURE):
                    stop = f.says == S4_bar.NOT_SURE
                    break
                chosen, look_again = self._pick(question, best, f, stage)
                picked = self._check(question, chosen, f, stage)
                if picked or not chosen:
                    stop = bool(picked) or not look_again    # else: it doesn't make sense yet, so loop again
                    break
            if stop:
                break
        if not picked:
            if seen:
                return self._unsure(question, tone_source, templates.pick("NOMORE", classify.tone(tone_source or question)))
            return self._unsure(question, tone_source, S6_show.nothing(self.thrown if self.dropped or not self.fights[-1].winner else {}))
        return self._build(question, self._use(picked), tone_source, "engine")

    def _use(self, picked):
        """Remembers what was picked, and gives where it is: a place in Winter's messages, or a Pick if it's from a note."""
        items = self.brain.h.items
        self.quotes.update({h.addr: self.thought.quotes[h.item] for h in picked if items[h.item]["kind"] == "note"})
        place = lambda x: x["row"] if x["kind"] == "message" else Pick(x["addr"], x["text"])
        self.last.used = [Result(place(items[h.item]), items[h.item]["text"], h.addr, list(h.found), h.judged) for h in picked]
        return [r.row for r in self.last.used]

    def _same_lines(self, seen):
        """The words of the lines you already saw."""
        h = self.brain.h
        places = (h.by_addr.get(x.addr) if isinstance(x, Pick) else x for x in seen)
        return {h.same[i] for i in places if i is not None and 0 <= i < len(h.same)}

    def _versus_on_screen(self, f):
        self.show.versus([(name, s.points / 10, S6_show.words(self._reads, s)) for name, s in zip(f.names, f.stacks)])

    # ---------- two sides: yes against no, cats against dogs ----------
    def _yes_no(self, question, tone_source):
        """Every line that says yes against every line that says no. None = you never clearly said one of them, so the normal loop looks for a line."""
        stage, t = self.show.stage, self._begin(question)
        if t is None:
            return self._private(question, tone_source)
        stage("find", "yes against no")
        self._like(question, t)
        S2_find.look(self.brain, t, 1, self.set)
        stage("rank", "yes against no")
        sides = E7_sides.yes_no(self.brain, t, question, self.wheel, self.thrown, self.set)
        self.path += ["S2", "E7"]
        if not sides:
            return None
        f = self._sides(sides, "yes against no")
        secs, side = self.brain.h.secs, {h.item: s.name for s in sides for h in s.stack.hits}
        newest = lambda hits: max(hits, key=lambda h: (secs[h.item], h.item))
        show = [list({h.item: h for h in (s.stack.hits[0], newest(s.stack.hits), *s.stack.hits)}.values())[:E7_sides.SHOW] for s in sides]
        picked = [newest([x[0] for x in show] + [x[1] for x in show if len(x) > 1])] if len(sides) > 1 else show[0][:2]      # what your rules say
        if len(sides) > 1:
            picked += [x[0] for x in show if side[x[0].item] != side[picked[0].item]]
        if len(sides) > 1 or f.winner.points < S4_bar.FULL:  # you said both, or there isn't much behind it: the pickers look too
            bar = {s.name: s.stack.points for s in sides}
            v = self._ask(question, [h for x in show for h in x], lambda h: bar[side[h.item]], stage, stated=True)
            if v.what == S5_pick.PICKED:
                picked = [h for h in v.hits]
            elif v.what == S5_pick.NONE and f.winner.points < P5_both.HALF:
                return None
        picked = self._check(question, picked, f, stage, by_ai=False)
        if not picked:
            return None
        for s in sides:                                      # you changed your mind after that? Then that has to be shown too
            last = newest(s.stack.hits)
            if side[last.item] not in {side[h.item] for h in picked} and secs[last.item] > max(secs[h.item] for h in picked) and last.judged >= S4_bar.REST:
                picked = [last] + picked[:1]
        both = len({side[h.item] for h in picked}) > 1
        picked = sorted(picked, key=lambda h: -secs[h.item]) if both else picked
        verdict, tone = side[picked[0].item].upper(), classify.tone(tone_source or question)
        self.side = {h.item: 1 if side[h.item] == E7_sides.YES else -1 for h in picked}
        res = self._build(question, self._use(picked), tone_source, "engine", templates.pick("CHANGED" if both else verdict, tone))
        res.debug["verdict"] = verdict
        return res

    def _versus(self, question, options, tone_source):
        """cats against dogs. Each side has its own stack. None = you never said what you think of either one."""
        stage, t = self.show.stage, self._begin(question)
        if t is None:
            return self._private(question, tone_source)
        stage("find", " against ".join(w for _, w in options))

        def start(q):
            x = S2_find.start(self.brain, q, self.wheel.now)
            if not x.private:
                S2_find.look(self.brain, x, 1, self.set)
            return x
        sides, both = E7_sides.versus(self.brain, start, options, self.wheel, self.thrown, self.set)
        self.path += ["S2", "E7"]
        full = lambda s: s.stack.points if s.stack else 0
        if not any(s.stack for s in sides) and sides[0].score == sides[1].score:
            return None
        win, lose = sorted(sides, key=lambda s: (-full(s), -s.score))
        f = self._sides([s for s in (win, lose) if s.stack], f"{options[0][1]} against {options[1][1]}")
        sure = full(win) - full(lose) >= S4_bar.LEAD
        if not sure and win.stack and lose.stack:            # close: the pickers read the best lines of both
            hits, h = {}, self.brain.h
            for s in (win, lose):
                for x in s.stack.hits:
                    hits.setdefault(h.same[x.item], (x, s))
            names = {h.same[r] for r in both}
            order = sorted(hits, key=lambda k: (k not in names, -hits[k][0].judged))[:S3_rank.KEEP]
            v = self._ask(question, [hits[k][0] for k in order], lambda x: full(hits[h.same[x.item]][1]), stage)
            for_side = {id(hits[h.same[x.item]][1]) for x in v.hits if h.same[x.item] not in names} if v.what == S5_pick.PICKED else set()
            if len(for_side) == 1:
                win, lose = (win, lose) if id(win) in for_side else (lose, win)
                sure = True
            elif win.score != lose.score:                    # then your own rule: the one you said it about more often
                win, lose = (win, lose) if win.score > lose.score else (lose, win)
                sure = True
        casual = classify.tone(tone_source or question) == "casual"
        name = win.name.capitalize()
        if not win.stack:                                    # it only wins because you don't like the other one
            opener, rows = f"{name} I guess, not big on {lose.name}.", lose.against[:1]
        elif sure or not lose.stack:
            opener, rows = f"{name}, for sure." if casual else f"{name}.", [self._best(win)] + ([self._best(lose)] if lose.stack else lose.against[:1])
        else:
            opener, rows = "Lowkey both tbh." if casual else "Honestly I like both.", [self._best(win), self._best(lose)]
        rows = list(dict.fromkeys(rows))
        items = self.brain.h.items
        judged = {x.item: x.judged for s in sides if s.stack for x in s.stack.hits}
        self.last.used = [Result(r, items[r]["text"], items[r]["addr"], [], judged.get(r)) for r in rows]
        res = self._build(question, rows, tone_source, "engine", opener)
        res.debug["qtype"] = "compare"
        return res

    @staticmethod
    def _best(side):
        return side.stack.hits[0].item

    def _sides(self, sides, what):
        """The two bars, head to head."""
        stacks = [s.stack for s in sides if s.stack]
        for s in stacks:
            S4_bar.hint(self.brain, self.thought, s, self.set)
        f = S4_bar.Fight(stacks, names=tuple(s.name for s in sides if s.stack), about=what)
        f.says = S4_bar.NOT_SURE if not stacks else S4_bar.WINS if stacks[0].points >= S4_bar.FULL and f.lead >= S4_bar.LEAD else S4_bar.TIE if f.other and not f.lead else S4_bar.WEAK
        self.fights = [f] if stacks else []                  # "olives or planes?" and you only said that you hate olives: there's no bar to show
        self.path += ["S3", "S4"]
        self.show.stage("fight", what)
        self._versus_on_screen(f)
        self.thought.order = [h for s in stacks for h in s.hits]
        return f

    def _like(self, question, t):
        """L1: lines you called right for a question that's nearly the same. They have to be in the fight."""
        t.liked = ({}, set())
        try:
            t.liked = L1_like.find(question, self.wheel.key.data, self.brain.senses.embedder.encode_query)
        except Exception:                                    # learning never costs you the answer
            return []
        h = self.brain.h
        places = [i for i in (h.by_addr.get(a) for a in t.liked[0]) if i is not None]
        if places:
            self.path.append("L1")
            h.vote(t, "your corrections", places)
        return [t.hits[i] for i in places if i in t.hits]

    def _examples(self, question):
        """L2: what a right answer looked like before. Only for Qwen alone: an online picker gets your message and the lines to pick from, nothing else."""
        p = P1_choose.picker(self.llm)
        if not self.set.wins or (p is not None and p.service):
            return ()
        try:
            out = L2_wins.pick(question, self.wins(question), self.brain.senses.embedder.encode_query, lambda x: T6_private.check(x, self.wheel.topics).result == MATCH)
        except Exception:
            return ()
        self.path += ["L2"] if out else []
        return out

    def _pick(self, question, best, f, stage):
        """(the lines that answer it, look again?)"""
        order = f.winner.hits + (f.other.hits if f.other else [])
        choices = [h for h in order + [h for h in best if h not in order] if h.judged >= S4_bar.LEAST][:S3_rank.KEEP]
        chance, top = self.thought.chance, f.winner.top
        if chance and choices:
            self.path += ["J2", "J4"]
            choices, sure = J4_decide.decide(chance, choices)
            top = choices[0]
            if sure:
                return [top], False
        elif f.far_ahead:
            return [top], False                              # no need to ask the AI
        full = {x.item: s.points for s in f.stacks for x in s.hits}
        v = self._ask(question, choices, lambda h: full.get(h.item, 0), stage)
        what = v.what
        if what == S5_pick.PICKED:
            return v.hits, False
        last = len(self.fights) >= self.set.rounds
        if what == S5_pick.NONE:                             # it doesn't make sense to him: loop again, if there's a round left
            self.said_none = True
            return ([top] if last and f.says == S4_bar.WINS else []), not last
        if f.says == S4_bar.TIE:                             # he didn't answer, so the evidence speaks
            return ([top] if chance else [f.winner.top, f.other.top]), False
        return ([top] if f.says == S4_bar.WINS or f.winner.trust >= S4_bar.REST else []), False

    def _ask(self, question, choices, full, stage, stated=False):
        """The pickers get these lines, each with the evidence behind it. full(line) = its bar. Two pickers that disagree: the bar decides (P5).
        stated = your own rules already know that these lines say yes or no. Gives the P5 verdict, with .hits = the lines that were picked."""
        stage("pick", f"{P1_choose.who(self.llm)} {'pick' if P5_both.two(self.llm) else 'picks a number'}")
        examples, bar = self._examples(question), [full(h) for h in choices]
        self.path.append("S5")
        asked = self._without_time(question)
        lines = [self._reads(h.item) for h in choices]
        tags = [E6_pile.tag(b, [h]) for b, h in zip(bar, choices)] if self.set.stack and self.set.show else ()
        self.stay_home = self.stay_home or any(self.brain.h.is_note[h.item] for h in choices)       # one of them is from a note: then nothing about this question goes online
        with P1_choose.offering(self.llm, [h.addr for h in choices], self.stay_home):
            ballots = P5_both.ask(self.llm, lambda llm: S5_pick.pick(asked, lines, llm, self.brain.c.persona_name, self.set.votes, examples, tags))
        v = P5_both.decide(ballots, bar, classify.question_type(classify.unslang(question)) == "list", least=0 if stated else P5_both.HALF)
        self.how, self.agreed = v.how, v.agreed
        v.hits = [choices[n] for n in v.numbers]
        return v

    def _without_time(self, question):
        """The lines are already from the right time, and the pickers can't see their dates. So they're asked without "in july"."""
        clean = re.sub(r"\s+(?=[?!.,])", "", self.thought.clean)
        return clean if self.set.fixes and self.thought.since is not None and clean else question

    def _check(self, question, picked, f, stage, by_ai=True):
        """H4: she reads her own answer first. Half a sentence, or a line that says nothing, goes out. Gives the lines that are fine.
        A picker only looks too when there's doubt: the two pickers didn't agree, or there's one picker and the bar isn't full."""
        if not self.set.heal or not picked:
            return picked
        h, lines, two = self.brain.h, [self._reads(x.item) for x in picked], P5_both.two(self.llm)
        halves = {n: H1_finish.partner(h, self.wheel.sources, x.item) is not None for n, x in enumerate(picked) if not h.is_note[x.item]}
        doubt = by_ai and self.path[-1:] == ["S5"] and not self.agreed and (two or f.winner.points < S4_bar.FULL)
        if doubt:
            stage("heal", "is that a good answer?")
        with P1_choose.offering(self.llm, [x.addr for x in picked], self.stay_home or any(h.is_note[x.item] for x in picked)):
            marks = H4_check.look(self._without_time(question), lines, lambda n: halves.get(n, False), self.llm if doubt else None, self.brain.c.persona_name)
        bad = {x.addr: H4_check.WHY[m] for x, m in zip(picked, marks) if m != H4_check.FINE}
        if doubt or bad:
            self.path.append("H4")
        self.dropped.update(bad)
        self.thrown.update({a: ("H4", why) for a, why in bad.items()})
        return [x for x in picked if x.addr not in bad]

    def _build(self, question, rows, tone_source, route, opener=""):
        """Your messages and your notes, the best one first. Every line keeps its own number."""
        mine, noted = [r for r in rows if not isinstance(r, Pick)][:3], [r for r in rows if isinstance(r, Pick)][:3]
        if not noted:
            return self._from_messages(question, mine, tone_source, route, opener)
        kind, tone = classify.question_type(classify.unslang(question)), classify.tone(tone_source or question)
        res = self._from_messages(question, mine, tone_source, route) if mine else None
        first = isinstance(rows[0], Pick)                    # the best one is from a note
        said = [(*self._quoted(p), Path(self.brain.book.look_up(p.addr)["file"]).name) for p in noted]
        if res is None:
            say = lambda paint: S6_show.from_note(said, 0, paint)
            return TransportResult(say(lambda x: x), route, noted, {"qtype": kind, "tone": tone}, display=say(colors.green))

        def both(text, paint):
            head, _, below = text.partition("\n")
            if first:                                        # the notes come first, so the numbers of the messages move up
                up = lambda m: f"[{int(m[1]) + len(noted)}]"
                head = f"{S6_show.from_note(said, 0, paint)} And I said: " + re.sub(r"\[(\d+)\](?=[ ,.]|$)", up, head)
                below = re.sub(r"(?m)^((?:\s|\033\[[\d;]*m|🧵)*)\[(\d+)\]", lambda m: f"{m[1]}[{int(m[2]) + len(noted)}]", below)
            else:
                head += " " + S6_show.from_note(said, len(res.used_ids), paint)
            return head + (f"\n{below}" if below else "")
        return replace(res, text=both(res.text, lambda x: x), display=both(res.display or res.text, colors.green),
                       used_ids=noted + res.used_ids if first else res.used_ids + noted)

    def _reads(self, item):
        """The words of a memory. Of a note only the line that answers best, with what it hangs under."""
        said, above = getattr(self.thought, "quotes", {}).get(item) or (self.brain.h.items[item]["text"], "")
        return f"{above}: {said}" if above else said

    def _quoted(self, pick):
        """(the line of this note that goes on screen, what it hangs under)"""
        said = self.quotes.get(pick.addr)
        if said is None:                                     # you corrected this one before, so it was never read again
            lines = notes.sentences(pick.words)
            said = max(lines, key=lambda x: sum(w in x[0].lower() for w in content_terms(self.asking))) if lines else (pick.words, "")
        above = said[1] or next((x.get("heading", "") for x in self.brain.h.items if x["addr"] == pick.addr), "")
        return said[0], above

    def _from_messages(self, question, rows, tone_source, route, opener=""):
        """The evidence transport model brings the real lines. Fixed small words connect them. Nothing is written by an AI."""
        rows, goes_on, words = self._halves(question, rows[:3], route)
        q, items = classify.unslang(question), self.brain.h.store.rows
        kind, tone = classify.question_type(q), classify.tone(tone_source or question)
        vessels = pack([dict(items[r], idx=r) for r in rows], q, len(rows))
        res = self.inner.inner._finish(templates.pick("MENTIONED" if kind == "yes_no" else "FOUND", tone), vessels, kind,
                                       False, route, {"qtype": kind, "tone": tone})
        first = (opener or templates.pick("MENTIONED", tone) if opener or kind == "yes_no" else "") + (" " if opener or kind == "yes_no" else "")
        lines = [(v["display"], (items[r].get("ts") or items[r].get("date") or "")[:10]) for v, r in zip(vessels, rows)]
        stuck = {n for n, r in enumerate(rows) if n and goes_on.get(r) == rows[n - 1]}
        words = {n: H1_finish.small(cosmetic(words[r].words).rstrip(".")) for n, r in enumerate(rows) if r in words}
        sides = [self.side.get(r, self.side.get(self.added.get(r), 0)) for r in rows] if any(r in self.side for r in rows) else ()

        def swap(text, paint):
            below = text.split("\n", 1)[1] if "\n" in text else ""
            return first + S6_show.connect(lines, paint, stuck, words, sides, low=first.endswith(", ")) + ("\n" + S6_show.without(below, {n + 1 for n in stuck}) if below else "")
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
        """The same for an answer of the transport model. The words around it stay the same."""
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
            stage("pick", f"{P1_choose.who(self.llm)} picks a line that fits")
            self.fitting += [p for p in options if p not in self.fitting]
            with P1_choose.offering(self.llm, [p.addr for p in options]):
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

    def row(self, pick):
        """Your correction can point to a note too."""
        i = self.brain.h.by_addr.get(pick.addr)
        if i is not None and self.brain.h.items[i]["kind"] == "note":
            return Pick(pick.addr, self.brain.h.items[i]["text"]) if one_line(self.brain.h.items[i]["text"]) == one_line(pick.words) else None
        return super().row(pick)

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
        """The bars, and then what the pickers said."""
        return S6_show.rounds(self.fights, self._reads, lambda points: settings.meant(self.set, points)) + (["   " + colors.dim(self.how)] if self.how else [])

    def show_stack(self):
        """What every part of Maddi's stack found by itself, like main.py shows it."""
        t = self.thought
        if t is None or t.private or not self.set.stack:
            return ""
        paint = {"vector": colors.vector_mark, "gradient": colors.gradient_mark, "60/40": colors.stasis_mark, "stasis": colors.stasis_mark, "graph": blue_dither, "cabinet": dither}      # the same colors as in main.py
        short = lambda text: colors.green(motor.short(motor.said(text), 90))
        found = E6_pile.show(self.brain, t, short, colors.dim, paint)
        return "\n".join(["   what every part of your stack found by itself:"] + found) if found else ""

    def block(self):
        steps = S6_show.steps(self.path)
        if self.drive is None and not self.broke:            # no answer, so there was nothing to steer
            why = H3_why.WHY.get(self.why, "")
            out = [f"\n🧭 {motor.pink(' steering wheel ')} 🛑 not sure" + (f": {why}" if why else "")] + self._fights() + S6_show.away(self.thrown)
            return "\n".join(out + [steps, "   " + colors.dim("know the answer? type: that's wrong")] + self._stack_lines())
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
            more.append("   " + colors.dim(f"the loop broke, so this is the transport model by itself ({self.fell_back})"))
        shown = {p.addr for p in self.drive.claim.picks} if self.drive and self.drive.claim else set()
        newer = self.fights[-1].winner.newer if self.fights and self.fights[-1].winner else ""
        if newer and newer not in shown:
            more.append("   " + colors.dim(f"⚡ a newer message says the opposite. type: read {newer}"))
        tail = lines[head:]
        last = tail.pop() if tail and "type:" in tail[-1] else None
        return "\n".join(lines[:head] + more + tail + S6_show.away(self.thrown, shown) + [steps] + ([last] if last else []) + self._stack_lines())

    def _stack_lines(self):
        """The same for /details. If showing it breaks, you still have your answer."""
        try:
            found = "" if self.fell_back else self.show_stack()
            return ["", found] if found else []
        except Exception:
            return []
