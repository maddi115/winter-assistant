#!/usr/bin/env python
"""Talk to Winter: the engine, the wheel, her tools and her diary, all in one.

  python decision-model-branch/start.py

Type  tools  to see what she can look up, or  trail  after an answer to see every step she took.
Every address works when you type it:  k4  runs that tool,  0x01:124C  opens that memory,  s4  says what that part does.
"""
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from paths import ALONE, HER_SPACE, ROOT, TEST, addresses               # first: it makes everything else findable

import R6_ask
import S1_route
import trail
import toolbox.box as box
import words
import T6_private
from chat import WRONG, wheel_on
from core import colors
from engine import Engine
from marks import CANT, MATCH, NO_MATCH, Claim, Pick
from only_picks import OnlyPicks
from pink import STEPS, Pink
from sources import BY_LINE
from T5_answer_key import same_question
from talk import C1_kinds
from test_stack.brain import motor
from test_stack.joined import who
from transport import classify, templates
from transport.packer import cosmetic

ANSWER_HER = "type 1 or 2, both if it depends, neither, or just keep talking"


def her_notes(space=HER_SPACE):
    """Winter's diary, oldest first. Only read here: she's the only one who writes it."""
    import json
    out = []
    try:
        for line in (space / "diary.jsonl").read_text(encoding="utf-8").splitlines():
            try:
                n = json.loads(line)
                if {"id", "time", "title", "lines"} <= set(n):
                    out.append(n)
            except ValueError:
                pass
    except OSError:
        pass
    return out


def turned_on(s):
    """What the truth test switched on, in a few words."""
    return ", ".join([words.count(s.rounds, "round")] + ["3 votes"] * (s.votes == 3) + ["probability stasis"] * s.stasis + ["learned points"] * bool(s.learned))


def engine_on(Steered, space=HER_SPACE, trails=None, results=TEST / "results"):
    class Winter(Steered):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            self.path, self.before, self.hers, self.switching = [], "", None, False
            self.trails = trails or trail.TRAILS
            self.new_bar = lambda: Pink(["route"], before="\n", after="🤖 ")       # one bar for every message, on its own line
            self.bar = None
            if self.on:
                old = self.transport
                self.transport = Engine(old, old.wheel)
                self.ai = OnlyPicks(getattr(self.ai, "model", self.ai))      # rule 3: nothing is generated
                self.kit = box.Kit(self.config, ROOT, self.storage, self.transport.messages, lambda: her_notes(space), talk=self.transport.talk)
                self.says_on = f"{turned_on(self.transport.set)} · {len(box.TOOLS)} tools · nothing is made up"
                print(f"✅ Engine ready: {turned_on(self.transport.set)}, {len(box.TOOLS)} tools, healing · nothing is generated\n")

        # ---------- one message ----------
        def chat(self, user_input):
            if not self.on:
                yield from super().chat(user_input)
                return
            text, start = box.unshift(user_input.strip()), time.time()
            trail.touch(self.trails)
            said = self._command(text) or self._her_answer(text) or self._switch(text) or self._correction(text)
            if said:
                yield said + "\n"
                return
            if self._is_address(text):
                yield self.brain.read(text) + "\n"
                return
            opened = self._open_line(text)
            if opened:
                yield opened + "\n"
                return
            self.pending = self.hers = None
            self.switching = False
            t = self.transport
            if self.before.startswith("K") and WRONG.match(same_question(text)):
                yield "That one was looked up or counted, not picked, so there's no line to swap. Tell me what looks off?\n"
                return
            t.turn = t.drive = None
            t.fresh()
            self.bar = t.show = self.new_bar()
            try:
                yield from self._answer(text, user_input, start)
            finally:
                self.bar.finish(ok=False)                    # already finished, unless something broke

        def _answer(self, text, user_input, start):
            t = self.transport
            self.bar.start()
            self.bar.stage("route", "what kind of message is this?")
            more = classify.is_followup(text) and self.last_evidence_q and self.before == "maddi"
            r = S1_route.Route("maddi") if (more or t.wheel.key.right(text)) and not S1_route.hurting(text) else \
                S1_route.route(text, self.config, self.router, self.kit, t.llm, self.before)
            self.path = ["S1"]
            self.bar.plan(STEPS.get({"winter": "fact"}.get(r.kind, r.kind), STEPS["chat"]))
            if r.kind == "fact":
                name, data = self.router.route(text)
                self.path += ["T3", "S6"]
                self.bar.stage("fact", "memory.txt")
                self.bar.stage("wheel", "is it still true?")
                self.bar.finish()
                yield from self._fact(user_input, name, data)
            elif r.kind == "winter":
                self.path += ["S6"]
                self.bar.stage("fact", "about herself")
                self.bar.finish()
                yield from self._herself(user_input, start)
            elif r.kind == "tool":
                yield from self._tool(user_input, r, start)
            elif r.kind == "maddi":
                yield from self._maddi(user_input, start, more)
            else:
                yield from self._talk(user_input, start, r)
            self.before = r.tool.ADDRESS if r.kind == "tool" else r.kind
            maddi = r.kind == "maddi"
            trail.save(text, r.kind, self.path, self.trails, secs=round(time.time() - start, 1),
                       picks=[p.addr for p in t.drive.claim.picks] if maddi and t.drive and t.drive.claim else
                       [p.addr for p in t.turn.rows] if r.kind == "chat" and t.turn else [],
                       rounds=[[s.points for s in f.stacks[:2]] for f in t.fights] if maddi else [],
                       **({"why": t.why} if t.why else {}), **({"healed": True} if t.added or t.words else {}))

        def _done(self):
            """The bar stays, with how it ended."""
            t = self.transport
            self.bar.finish("not sure" if t.why else "healed" if t.added or t.words or "H2" in t.path else "")

        # ---------- the ways to answer ----------
        def _maddi(self, user_input, start, more):
            """About Maddi: the engine, then the wheel."""
            t = self.transport
            question = self.last_evidence_q if more else user_input
            if not more:
                self.shown = set()
            res = t.answer(question, frozenset(self.shown) if more else frozenset(), tone_source=user_input)
            self.shown |= set(res.used_ids)
            self.last_evidence_q = question
            self.last_route, self.last_debug, self.path = res.route, res.debug, t.path
            self._done()
            self._save(user_input, res.text, start)
            yield res.shown()
            yield f"\n\n⏱️  {time.time() - start:.1f}s\n"
            if res.route != "private":
                yield t.block() + "\n"

        def _tool(self, user_input, r, start):
            """Something to count or look up. The tool answers, not the AI."""
            if r.tool.NEEDS and not r.about:                 # you typed only its address
                self.bar.finish()
                self.path = ["S1", "S6"]
                yield f"{r.tool.ADDRESS} needs something to look for. Try: {colors.green(r.tool.TRY)}\n"
                return
            self.bar.stage("tool", f"{r.tool.ADDRESS} {r.about}".strip())
            out = box.use(r.tool, self.kit, r.about)
            screen = "\n".join(out.lines)
            claim = Claim(user_input, tuple(Pick(*p) for p in out.picks), screen, tool=(r.tool.ADDRESS, r.about, out.lines))
            self.bar.stage("wheel", "is this what the tool said?")
            v = self.transport.wheel.check(claim)
            self.bar.finish()
            self.path += [r.tool.ADDRESS] + v.trail + ["S6"]
            self.last_route, self.last_debug = "tool", {}
            if any(m.check == "T6" and m.result == NO_MATCH for m in v.all):
                screen = templates.pick("PRIVATE", classify.tone(user_input))
                self._save(user_input, screen, start)
                yield screen + "\n"
                return
            self._save(user_input, screen, start)
            yield "\n" + "\n".join(colors.green(x) if n == 0 else x for n, x in enumerate(out.lines))
            if r.tool.ADDRESS == "K9" and self._open_question([n["id"] for n in her_notes(space)[-3:]]):
                yield "\n  " + colors.dim(ANSWER_HER)
            yield f"\n\n⏱️  {time.time() - start:.1f}s\n"
            head = "✅ proven: " + (out.source or "straight from the tool") if v.proven and out.source else \
                "🟡 not proven: " + ("; ".join(v.why()) or next((m.why for m in v.all if m.result == CANT and m.check in ("T1", "T7")), "no source"))
            yield f"\n🧭 {motor.pink(' steering wheel ')} {head}\n   " + colors.dim(
                f"🔧 {r.tool.ADDRESS}" + (f' "{r.about}"' if r.about else "") + (", picked by Qwen" if r.by == "Qwen" else "")) \
                + "\n" + "   " + colors.dim("trail: " + trail.short(self.path) + "   (type: trail)") + "\n"
            if r.tool.ADDRESS == "K9":
                self.hers = self._open_question([n["id"] for n in her_notes(space)[-3:]])

        def _open_question(self, ids=None):
            """Her newest question that you haven't answered, or None."""
            done = trail.read(self.trails)["answered"]
            return next((n for n in reversed(her_notes(space)) if n.get("question") and n.get("quotes") and n["id"] not in done and (ids is None or n["id"] in ids)), None)

        def _herself(self, user_input, start):
            kind = who.about_winter(user_input)
            said = ("I'm Winter. I never make things up: I find what you really said, and look these up:\n" + box.listing()) if kind == "can" else \
                who.reply(kind, self.config.persona_name, self.config.model_name, len(self.brain.h.store.rows), who.count_chats(self.storage))
            self.last_route, self.last_debug = "about_winter", {}
            self._save(user_input, said, start)
            yield colors.rainbow(said) if "\n" not in said else said
            yield f"\n\n⏱️  {time.time() - start:.1f}s · about Winter\n"

        def _talk(self, user_input, start, r):
            """Small talk. Nothing is generated: rules or Qwen pick a real line of yours that fits. r.about = which kind of small talk it is."""
            t, hint = self.transport, ""
            if r.kind == "care":
                said = C1_kinds.CARE
                self.path += ["C1", "S6"]
            elif classify.is_private(user_input, self.config.private_topics):
                said = templates.pick("PRIVATE", classify.tone(user_input))
                self.path += ["T6", "S6"]
                t.why = "private"
            elif r.about in ("", "question") and S1_route.WRITING.search(classify.norm(user_input)):
                said = "I don't make things up, so I can't write or explain that. I can find what you really said, or look things up. Type: tools"
                self.path += ["S6"]
            else:
                pick = t.reply(user_input, r.about)
                self.path = t.path
                if r.about == "question":
                    hint = "I only know what you said, or what I can look up. type: tools"
                if pick is not None:
                    self._done()
                    said = cosmetic(pick.words)
                    self.last_route, self.last_debug = "real_line", {}
                    self._save(user_input, said, start)
                    yield colors.green(said)
                    yield f"\n\n⏱️  {time.time() - start:.1f}s\n"
                    line = t.wheel.sources.line(pick.addr)
                    yield "\n" + (f"   {colors.dim(hint)}\n" if hint else "") \
                        + "   " + colors.dim(f"{pick.addr} · your real words from {line.when[:10] or line.problem} · that's right / that's wrong teaches me") + "\n"
                    return
                said, hint = (hint, "") if hint else ("I don't have a real line that fits that one.", "")
            self._done()
            self.last_route, self.last_debug = "fixed_line", {}
            self._save(user_input, said, start)
            yield said + "\n"

        # ---------- small commands ----------
        def _command(self, text):
            low = text.lower().strip(" ?!.")
            if low in ("tools", "help"):
                return "Things I can look up instead of guessing:\n" + box.listing() + "\n   " \
                    + colors.dim("just ask normally, like: how many times did i say coffee?   or type its address: k4, or k3 coffee")
            if low == "morning":
                return self.news(again=True) or "Nothing new. Type /auto, and she goes looking."
            if low == "trail":
                return "Every step of my last answer:\n" + trail.explain(self.path) if self.path else "There's no answer yet to show the steps of."
            return self._part(low)

        def _part(self, low):
            """You typed the address of one of her parts. A tool (k4) runs, the others say what they do."""
            m = re.fullmatch(r"(?:what ?s |what is |show |open |read )?([a-z])(\d{1,2})", low)
            book = addresses()
            if not m or m[1].upper() not in {a[0] for a in book} or box.by_address(low)[0]:
                return None
            name = m[1].upper() + m[2]
            if name in book:
                return trail.explain([name])
            return f"There's no {name}. " + ("Type: tools" if m[1] == "k" else f"{m[1].upper()} goes from {min(a for a in book if a[0] == name[0])} to {max(a for a in book if a[0] == name[0])}.")

        def _is_address(self, text):
            from test_stack.brain import callosum
            return bool(callosum.ADDRESS.fullmatch(text) or (callosum.parse(text) and text.lower().split()[0] in ("read", "open")))

        def _open_line(self, text):
            """0x01@5430: a line that Winter doesn't keep, straight from the chat file, with what you typed around it."""
            m = BY_LINE.fullmatch(re.sub(r"^(?:read|open) +", "", text, flags=re.I))
            if not m:
                return None
            src, addr = self.transport.wheel.sources, m[0]
            line, fine = src.line(addr), lambda x: T6_private.check(x, self.config.private_topics).result != NO_MATCH
            if line.words is None:
                return f"I can't open {addr}: {line.problem}"
            if not fine(line.words):
                return f"{addr} is private"
            near = lambda step: ["     " + motor.short(x[0]) for x in src.beside(addr, step, 3600) if fine(x[0])]
            return "\n".join([f"\n📍 {motor.pink(f' {addr} ')} " + colors.dim(f"{line.file} line {line.line} · {line.when}")] + [colors.dim(x) for x in near(-1)[::-1]]
                             + ["   → " + colors.green(line.words)] + [colors.dim(x) for x in near(1)])

        # ---------- what she did on her own ----------
        def news(self, again=False):
            """The morning page: how the test went, her new notes, and at most one question. again = you typed /morning."""
            if not self.on:
                return ""
            got, notes, test = trail.read(self.trails), her_notes(space), R6_ask.read(results)
            new = [n for n in notes if n["id"] not in got["seen"]]
            ask = self._open_question() if again else next((n for n in reversed(new) if n.get("question") and n["id"] not in got["asked"]), None)
            if again and not new:
                new = [n for n in notes if n["time"][:10] == notes[-1]["time"][:10]] if notes else []
            test = test if test and (not test["seen"] or again) else None
            if not (new or ask or test):
                return ""
            out = [f"{motor.pink(' morning page ')} " + colors.dim(words.count(len(new), "new note") if new and not again else "")]
            if test:
                a, b, n = test["scores"]
                out += ["", f"   Truth test   new engine {a} right, old Winter {b}, of {n} questions", "   " + colors.dim(test["verdict"])]
                if test["ask"]:
                    self.switching = True
                    out += ["   " + R6_ask.question(test), "   " + colors.dim("type yes or no")]
                R6_ask.seen(results)
            show = [n for n in reversed(new) if n is not ask and n["id"] != (ask or {}).get("id")][:2]
            for n in reversed(show):
                out += ["", f"   {n['title']}  " + colors.dim(n["time"])] + [f"      {x}" for x in n["lines"]]
            if ask:
                self.hers = ask
                out += ["", f"   {ask['title']}  " + colors.dim(ask["time"])] + [f"      {x}" for x in ask["lines"]] + ["   " + colors.dim(ANSWER_HER)]
            left = len([n for n in new if n["id"] != (ask or {}).get("id")]) - len(show)
            if left > 0:
                out += ["", "   " + colors.dim(f"and {left} more in {space.name}/diary.md")]
            got["seen"] += [n["id"] for n in new if n["id"] not in got["seen"]]
            got["asked"] += [ask["id"]] if ask and ask["id"] not in got["asked"] else []
            trail.write_read(got, self.trails)
            return "\n".join(out)

        def _switch(self, text):
            """Your yes or no to what the truth test found."""
            low = text.lower().strip(" .!")
            if not self.switching or low not in ("yes", "y", "yeah", "yep", "no", "n", "nah", "nope"):
                return None
            self.switching, yes = False, low[0] == "y"
            new = R6_ask.answer(yes, results=results)
            if new is None:
                return "OK, everything stays how it was."
            self.transport.set = new
            self.says_on = f"{turned_on(new)} · {len(box.TOOLS)} tools · nothing is made up"
            return f"Done. On from now: {turned_on(new)}.\n   " + colors.dim("to go back: python truth-test/run.py --undo")

        def _her_answer(self, text):
            """You answered her question. It goes in the answer key, so she really learns from it."""
            n, low = self.hers, text.lower().strip(" .!")
            if n is None or low not in ("1", "2", "both", "neither", "none"):
                return None
            self.hers = None
            got = trail.read(self.trails)
            got["answered"][n["id"]] = low
            trail.write_read(got, self.trails)
            key, picks = self.transport.wheel.key, [Pick(*q) for q in n["quotes"]]
            if low in ("neither", "none"):
                key.mark(n["question"], picks, right=False)
                return "Got it, neither one. I won't use those for that question."
            if low == "both":
                key.mark(n["question"], picks, right=True)
                return "Got it, both are true. I'll show both when someone asks."
            right = picks[int(low) - 1]
            key.mark(n["question"], [p for p in picks if p is not right], right=False)
            key.mark(n["question"], [right], right=True)
            return f"✅ Thanks! Next time someone asks \"{n['question']}\", I'll answer with:\n   {colors.green(motor.short(motor.said(right.words), 90))}"
    return Winter


def main():
    """The whole program. Afterwards you're either done, or she goes on by herself in this window."""
    import argparse
    import os

    from tui.quiet import QuietStart
    from tui.window import chooser, window_on
    ap = argparse.ArgumentParser(description="Talk to Winter")
    ap.add_argument("--back", default="", help="go straight into this chat (new = a new one)")
    ap.add_argument("--plain", action="store_true", help="show everything she says while she starts")
    args = ap.parse_args()
    seen = {}
    with QuietStart() as quiet:
        if args.plain:
            quiet.off()
        import main as winter
        from test_stack.joined.chat import join
        from test_stack.winter import add_checker
        trail.touch()                                        # you're here, so she stops working on her own
        choose = chooser(args.back, winter.show_conversation_selector)

        def pick(storage):
            quiet.off()
            got = choose(storage)
            seen["storage"] = storage
            if got is not None and not args.plain:
                quiet.on()
            return got
        winter.show_conversation_selector = pick
        winter.build_transport = add_checker(winter.build_transport)
        winter.ConversationAdapter = engine_on(wheel_on(join(winter.ConversationAdapter)))
        Window = window_on(winter.TerminalUI, quiet)

        class Seen(Window):
            def run(self):
                seen["ui"] = self
                super().run()
        winter.TerminalUI = Seen
        winter.main()
    ui, storage = seen.get("ui"), seen.get("storage")
    if ui is None or ui.next != "night":
        print()
        return
    chat = getattr(storage, "conversation_id", None) if getattr(storage, "turn_number", 0) else None
    sys.stdout.flush()
    os.execv(sys.executable, [sys.executable, str(ALONE / "night.py"), "--chat", chat or "new"])      # a new program, so the graphics card is free again


if __name__ == "__main__":
    main()
