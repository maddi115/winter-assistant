#!/usr/bin/env python
"""Talk to Winter with the steering wheel on.

  python truth-steering-wheel/chat.py

After an answer about Maddi you can type:
  that's wrong       she won't use that line for this question again, and offers other lines
  wrong 2            only line [2] is wrong
  that's right       she'll answer with that line next time
  undo               takes back your last correction

Nothing else is changed: python main.py is still the normal Winter.
"""
import re
import sys
import time
from dataclasses import dataclass, field, replace
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for p in (HERE, ROOT):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import T0_wheel
from core import colors
from marks import CANT, MATCH, NO_MATCH, Claim, Pick
from sources import Sources
from T5_answer_key import AnswerKey, one_line, same_question
from test_stack.brain import callosum, motor, thalamus
from test_stack.joined.checks import ANSWERS, Result, check as same_checks
from test_stack.joined.compare import ENOUGH
from test_stack.joined.one_answer import OneAnswer, Report
from transport import classify, templates
from transport.packer import pack

LOOK, OFFER = 12, 6                # how far down her list she looks, and how many lines she offers you

NUM = r"(?: (?:number |line )?(?P<n>[1-9]))?"
WRONG = re.compile(rf"^(?:no |nah |nope )?(?:(?:thats|that is|that was|its|it is|this is) )?(?:wrong|not right|incorrect|not it|not correct)(?: answer| one| line)?{NUM}$"
                   r"|^(?:number |line )?(?P<m>[1-9]) is (?:wrong|not right|incorrect)$")
RIGHT = re.compile(rf"^(?:yes |yeah |yep |yup )?(?:(?:thats|that is|that was|its|it is|this is) )(?:right|correct)(?: answer| one| line)?{NUM}$"
                   rf"|^(?:right|correct) (?:number |line )?(?P<m>[1-9])$|^(?:number |line )?(?P<k>[1-9]) is (?:right|correct)$|^correct$")


@dataclass
class Turn:
    """The last question about Maddi, so "that's wrong" knows what you mean."""
    question: str
    rows: list = field(default_factory=list)


class OnTheWheel(OneAnswer):
    """The joined Winter from v3.6, with every answer going through the wheel before you see it."""

    def __init__(self, joined, wheel):
        super().__init__(joined.inner, joined.brain, joined.llm, joined.make_bar)
        self.wheel = wheel
        self.turn = self.thought = self.drive = None
        self.broke = ""

    # ---------- the flow ----------
    def answer(self, question, exclude=frozenset(), tone_source=None):
        self.last = self.thought = self.drive = None
        self.broke = ""
        try:
            res = None if exclude else self._from_key(question, tone_source)
        except Exception as e:
            res, self.broke = None, f"{type(e).__name__}: {str(e)[:60]}"
        if res is None:
            res = self.first_answer(question, exclude, tone_source)
        c = self.brain.c
        mine = res.used_ids or thalamus.wants_memory(question, c.persona_name, c.owner_handles)
        self.turn = Turn(question, list(res.used_ids)) if mine and res.route != "private" else None
        if res.route == "private" or not res.used_ids:
            return res
        try:
            return self._steer(question, res, exclude, tone_source)
        except Exception as e:                               # her answer is still shown, but never as proven
            self.drive, self.broke = None, f"{type(e).__name__}: {str(e)[:60]}"
            self.last = self.last or Report()
            return res

    def first_answer(self, question, exclude, tone_source):
        """The joined Winter's answer. The engine (decision-model-branch) puts its own loop here."""
        return OneAnswer.answer(self, question, exclude, tone_source=tone_source)

    def _steer(self, question, res, exclude, tone_source):
        answers = {}

        def suggest(verdict):
            if verdict is None:
                new = res
            else:
                try:
                    new = self._next(question, res, verdict, exclude, tone_source)
                except Exception:                            # looking again broke. The first answer is still wrong, so: not sure
                    new = None
            if new is None or not new.used_ids:
                answers[None] = new
                return None
            claim = self._claim(question, new)
            answers[claim] = new
            return claim

        report = self.last or Report()
        d = self.drive = T0_wheel.steer(self.wheel, suggest)
        self.last = report
        if d.claim is not None:
            out = answers[d.claim]
        elif d.thrown and all(any(m.check == "T6" for m in v.all if m.result == NO_MATCH) for _, v in d.thrown):
            out = self._say(res, "PRIVATE", "private")
        else:
            out = answers.get(None) or replace(res, text=not_sure(d), display="", route="not_sure", used_ids=[])
        self.turn = Turn(question, list(out.used_ids))
        return out

    # ---------- where answers come from ----------
    def _from_key(self, question, tone_source):
        """You already corrected this question: answer with your line, no searching."""
        rows = [r for r in (self.row(p) for p in self.wheel.key.right(question)) if r is not None]
        return self._build(question, rows[:3], tone_source, "answer_key") if rows else None

    def _next(self, question, res, verdict, exclude, tone_source):
        """The second try. The wheel already said what was wrong, so those lines are out."""
        good = [r for n, r in enumerate(res.used_ids) if verdict.passed(n)]
        bad = {r for r in res.used_ids if r not in good}
        if exclude:                                          # "anything else?"
            return OneAnswer.answer(self, question, set(exclude) | bad, tone_source=tone_source) if bad else None
        if res.debug.get("qtype") == "compare" or not bad:   # "coffee or tea?" is decided by its quotes, so it can't lose one
            return None
        if not good:
            good = self.others(question, bad)[:3]
        return self._build(question, good, tone_source, "wheel") if good else None

    def others(self, question, skip=(), strict=True):
        """The next best lines on her list that the wheel lets through. strict = good enough to be an answer."""
        t = self.thought or self._search_again(question)
        if t.private:
            return []
        yes_no = classify.question_type(classify.unslang(question)) == "yes_no"
        rows, items = self.brain.h.store.rows, self.brain.h.items
        newer = self._newer(question) if yes_no and strict else []
        seen, out, best = {one_line(rows[r]["text"]) for r in skip}, [], None
        for hit in t.order[:LOOK if strict else LOOK * 3]:
            x = items[hit.item]
            if x["kind"] != "message" or one_line(x["text"]) in seen:
                continue
            seen.add(one_line(x["text"]))
            if strict:
                if hit.judged is None or hit.judged < (ANSWERS if yes_no else ENOUGH) or (best and hit.judged < best / 2):
                    continue
                r = Result(x["row"], x["text"], x["addr"], [], hit.judged)
                same_checks(r, question, rows, self.brain.book, self.brain.c.private_topics, newer)
                if not (r.ok if yes_no else r.honest):
                    continue
            if self.wheel.check(Claim(question, (Pick(x["addr"], x["text"]),))).result == NO_MATCH:
                continue
            best = best or hit.judged
            out.append(x["row"])
        return out

    def look(self, question):
        out = super().look(question)
        self.thought = out[0]                                # kept, so a second try doesn't have to search again
        return out

    def _search_again(self, question):
        """The brain's list, without asking the AI to vote."""
        if self.make_bar is None:
            self.thought = self.brain.think(question, speak=False)
        else:
            with self.make_bar() as bar:
                self.thought = self.brain.think(question, bar=bar, speak=False)
                bar.finish(keep=False)
        return self.thought

    # ---------- small helpers ----------
    def row(self, pick):
        """Where this pick is in Winter's messages now, or None if it's gone."""
        items = self.brain.h.items
        i = self.brain.h.by_addr.get(pick.addr)
        if i is not None and items[i]["kind"] == "message" and one_line(items[i]["text"]) == one_line(pick.words):
            return items[i]["row"]
        return next((x["row"] for x in items if x["kind"] == "message" and one_line(x["text"]) == one_line(pick.words)), None)

    def pick(self, row):
        x = self.brain.h.items[row]
        return Pick(x["addr"], x["text"])

    def _claim(self, question, res):
        return Claim(question, tuple(self.pick(r) for r in res.used_ids), res.text)

    def _build(self, question, rows, tone_source, route):
        q = classify.unslang(question)
        kind, tone = classify.question_type(q), classify.tone(tone_source or question)
        vessels = pack([dict(self.brain.h.store.rows[r], idx=r) for r in rows], q, 3)
        return self.inner.inner._finish(templates.pick("MENTIONED" if kind == "yes_no" else "FOUND", tone), vessels, kind,
                                        False, route, {"qtype": kind, "tone": tone})

    @staticmethod
    def _say(res, kind, route):
        return replace(res, text=templates.pick(kind, res.debug.get("tone", "neutral")), display="", route=route, used_ids=[])

    # ---------- what you see ----------
    def block(self):
        d, r = self.drive, self.last
        if d is None:
            if self.broke:
                return f"\n🧭 {motor.pink(' steering wheel ')} " + colors.dim(f"it couldn't check this one, so don't count it as proven ({self.broke})")
            return super().block()
        found = {x.row: x for x in (r.used if r else [])}
        if d.claim is None:
            head = "🛑 not sure: nothing got through"
        elif d.verdict.proven:
            head = "✅ proven: you told me this is the right one"
        else:
            head = "🟡 best pick, not proven"
        out = [f"\n🧭 {motor.pink(' steering wheel ')} {head}"]
        if d.claim is not None:
            for n, (pick, marks) in enumerate(zip(d.claim.picks, d.verdict.picks), 1):
                x = found.get(self.turn.rows[n - 1]) if n <= len(self.turn.rows) else None
                line = self.wheel.sources.line(pick.addr)
                bits = [motor.where(self.brain.book, pick.addr), line.when[:10],
                        f"match {x.match:.2f}" if x is not None and x.match is not None else ""]
                out.append(f"   [{n}] {motor.pink(' ' + (pick.addr or 'no address') + ' ')} " + colors.dim(" · ".join(b for b in bits if b)))
                out.append("       " + colors.dim("   ".join(show(m) for m in marks
                                                         if m.check != "T6" and not (m.check == "T5" and m.result == CANT))))
        gone = {}
        for claim, v in d.thrown:
            for pick, marks in zip(claim.picks, v.picks):
                why = [m.why for m in marks if m.result == NO_MATCH]
                if why:
                    gone.setdefault(pick, why[0])
        for pick, why in list(gone.items())[:3]:
            out.append("   " + colors.dim(f"↩ steered away from {pick.addr or 'a line'}: {why}"))
        if r is not None and (r.why or r.secs):
            out.append("   " + colors.dim(" · ".join(b for b in [
                f"{r.who}: {r.why}" if r.why and not d.thrown else "",      # after steering, that reason is about the old answer
                "3 votes" if r.voted else "", f"{r.secs:.1f}s" if r.secs else ""] if b)))
        if d.claim is None:
            out.append("   " + colors.dim("know the answer? type: that's wrong"))
        elif not d.verdict.proven:
            out.append("   " + colors.dim("type: that's right   or   that's wrong"))
        return "\n".join(out)


def not_sure(drive):
    """Say what really happened. Never "I've never said that", because she did find something."""
    checks = {m.check for _, v in drive.thrown for m in v.all if m.result == NO_MATCH}
    if "T5" in checks:
        return "Not sure. All I could find are lines you said are wrong."
    if checks == {"T2"}:
        return "Not sure. I found something about it, but not from the time you asked about."
    return "Not sure. What I found doesn't match the real messages."


def show(m):
    icon = {MATCH: "✓", NO_MATCH: "✗", CANT: "–"}[m.result]
    return f"{m.check} {m.name} {icon}" + (f" ({m.why})" if m.why else "")


# ---------------------------------------------------------------- the chat
def wheel_on(Joined, key_path=None):
    class Steered(Joined):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            self.pending = None                              # the lines she's offering you right now
            if isinstance(self.transport, OneAnswer):
                key = AnswerKey(key_path) if key_path else AnswerKey()
                wheel = T0_wheel.Wheel(Sources(self.brain.book), key, self.config)
                self.transport = OnTheWheel(self.transport, wheel)
                print(f"✅ Steering wheel on · {len(key)} correction{'' if len(key) == 1 else 's'} saved\n")
            else:
                print("⚠️  The steering wheel is off, because the brain isn't set up. This is the normal Winter.\n")

        @property
        def on(self):
            return isinstance(self.transport, OnTheWheel)

        def chat(self, user_input):
            if not self.on:
                yield from super().chat(user_input)
                return
            said = self._correction(user_input.strip())
            if said:
                yield said + "\n"
                return
            self.pending = None
            self.transport.turn = self.transport.drive = None
            name, data = self.router.route(user_input)
            if name:
                yield from self._fact(user_input, name, data)
                return
            if self.transport.wheel.key.right(user_input) and not classify.is_private(user_input, self.config.private_topics):
                start = time.time()                          # you corrected this one, so it's always about your messages
                res = self.transport.answer(user_input)
                if res.used_ids:
                    self.shown, self.last_evidence_q = set(res.used_ids), user_input
                    self.last_route, self.last_debug = res.route, res.debug
                    self._save(user_input, res.text, start)
                    yield res.shown()
                    yield f"\n\n⏱️  {time.time() - start:.2f}s · {res.route}\n"
                    yield self.transport.block() + "\n"
                    return
            yield from super().chat(user_input)

        # ---------- saved facts (T3) ----------
        def _fact(self, user_input, name, data):
            start = time.time()
            file = "memory.txt" if data["type"] == "vessel" else "system.txt"
            say = lambda d: self.formatter.format_response(name, d)
            claim = lambda d: Claim(user_input, fact=(file, self.router.FACT_FOR.get(name, name), d["value"]), screen=say(d))
            wheel = self.transport.wheel
            v = wheel.check(claim(data))
            wrong = next((m for m in v.marks if m.check == "T3" and m.result == NO_MATCH), None)
            note = "✅ proven: the same as the real source" if v.proven else "🟡 not proven: " + "; ".join(
                m.why for m in v.marks if m.result != MATCH)
            if wrong and wrong.fix:
                data = dict(data, value=wrong.fix)
                note = f"↩ steered: {wrong.why}"
            if any(m.check == "T6" and m.result == NO_MATCH for m in wheel.check(claim(data)).marks):
                yield templates.pick("PRIVATE", classify.tone(user_input)) + "\n"
                return
            self.last_route, self.last_debug = "fact", {}
            self._save(user_input, say(data), start)
            yield self.formatter.format_display(name, data)
            yield f"\n\n⏱️  {time.time() - start:.2f}s\n"
            yield f"\n🧭 {motor.pink(' steering wheel ')} {note}\n"
            if wrong and wrong.fix:
                yield "   " + colors.dim(f"to fix it for good, change that line in memory/{file}") + "\n"

        # ---------- your corrections (T5) ----------
        def _correction(self, text):
            """What to say if this message is a correction, else None (then it's a normal message)."""
            t, key = self.transport, self.transport.wheel.key
            low = same_question(re.sub(r"[\[\]#.!]", " ", text))
            if low == "undo":
                self.pending = None
                return "↩ OK, I took back your last correction." if key.undo() else "There's nothing to undo."
            if self.pending:
                answer = self._chosen(text, low)
                if answer:
                    return answer
            wrong, right = WRONG.match(low), RIGHT.match(low)
            if not (wrong or right) or t.turn is None:
                return None
            turn = t.turn
            m = wrong or right
            n = next((m.groupdict()[x] for x in ("n", "m", "k") if m.groupdict().get(x)), None)
            if n and int(n) > len(turn.rows):
                return f"There's no [{n}] in my last answer."
            rows = [turn.rows[int(n) - 1]] if n else list(turn.rows)
            if right:
                if not rows:
                    return "I didn't give you a line to save."
                key.mark(turn.question, [t.pick(r) for r in rows], right=True)
                return f"✅ Saved. Next time you ask that, I'll answer with {'that line' if len(rows) == 1 else 'those lines'}.\n   " \
                       + colors.dim("changed your mind? type: undo")
            if rows:
                key.mark(turn.question, [t.pick(r) for r in rows], right=False)
            return self._offer(turn, rows)

        def _offer(self, turn, rows):
            t = self.transport
            try:
                lines = t.others(turn.question, set(turn.rows) | set(rows), strict=False)[:OFFER]
            except Exception:
                lines = []
            self.pending = {"question": turn.question, "rows": lines}
            head = f"❌ Got it. I won't use {'that line' if len(rows) == 1 else 'those lines'} for this question again." if rows \
                else "OK, let's find it."
            help_ = colors.dim("type a number, an address like 0x01:0C35, or none")
            if not lines:
                return f"{head}\n   I don't have another line to offer.\n   {help_}"
            out = [head, "   Is one of these the right answer?"]
            for n, r in enumerate(lines, 1):
                p = t.pick(r)
                out.append(f"   [{n}] {colors.green(motor.short(motor.said(p.words), 90))}  " + colors.dim(t.wheel.sources.line(p.addr).when[:10]))
            return "\n".join(out + ["   " + help_])

        def _chosen(self, text, low):
            """You answered her offer. None = it was something else, so the offer is over."""
            t, key, p = self.transport, self.transport.wheel.key, self.pending
            if low in ("none", "no", "nope", "nah", "none of them", "none of these", "0"):
                if p["rows"]:
                    key.mark(p["question"], [t.pick(r) for r in p["rows"]], right=False)
                self.pending = None
                return "OK, none of those either. I'll remember that.\n   " + colors.dim("changed your mind? type: undo")
            pick = None
            if re.fullmatch(r"\d+", low):
                if not 1 <= int(low) <= len(p["rows"]):
                    return f"Pick a number from 1 to {len(p['rows'])}, or none." if p["rows"] else "There's no list. Type an address, or none."
                pick = t.pick(p["rows"][int(low) - 1])
            elif callosum.ADDRESS.fullmatch(text):
                addr = callosum.name(*callosum.parse(text))
                i = t.brain.h.by_addr.get(addr)
                if i is None or t.brain.h.items[i]["kind"] != "message":
                    return f"I can't find one of your messages at {addr}."
                pick = t.pick(t.brain.h.items[i]["row"])
            if pick is None:
                self.pending = None
                return None
            if t.wheel.check(Claim("", (pick,))).result == NO_MATCH:
                return "I can't use that line: it doesn't match the real file, or it's private."
            key.mark(p["question"], [pick], right=True)
            self.pending = None
            return f"✅ Saved: {colors.green(motor.short(motor.said(pick.words), 90))}\n   " \
                   + colors.dim("next time you ask that, I'll answer with this line. changed your mind? type: undo")
    return Steered


if __name__ == "__main__":
    import main as winter
    from test_stack.joined.chat import dory_is_running, join
    from test_stack.winter import add_checker
    if dory_is_running():
        sys.exit("🐟 Dory is using the GPU. Let her finish (or press Ctrl+C in her window), then start Winter again.")
    winter.build_transport = add_checker(winter.build_transport)
    winter.ConversationAdapter = wheel_on(join(winter.ConversationAdapter))
    winter.main()
