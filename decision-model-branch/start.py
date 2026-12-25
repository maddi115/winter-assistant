#!/usr/bin/env python
"""Talk to Winter: your stack, the evidence bar, the pickers, the wheel, her tools and her diary, all in one.

  python decision-model-branch/start.py

Type  tools  to see what she can look up, or  trail  after an answer to see every step she took.
Every address works when you type it:  k4  runs that tool,  0x01:124C  opens that memory,  s4  says what that part does.
"""
import re
import sys
import time
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from paths import ALONE, ENGINE, HER_SPACE, ROOT, TEST, addresses               # first: it makes everything else findable

import R6_ask
import S0_question
import S1_route
import trail
import facts
from learning import L3_homework
import steplog
import toolbox.box as box
import words
import T6_private
from chat import RIGHT, WRONG, wheel_on
from core import colors
from engine import Engine
from marks import CANT, MATCH, NO_MATCH, Claim, Pick
from only_picks import OnlyPicks
from picker import P1_choose
from pink import STEPS, Pink
from sources import BY_LINE
from T5_answer_key import same_question
from talk import C1_kinds
from test_stack.brain import motor
from test_stack.joined import who
from transport import classify, templates
from transport.packer import cosmetic

ANSWER_HER = "type 1 or 2, both if it depends, neither, or just keep talking"
YES_OR_NO = "type yes or no, or just keep talking"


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


def to_clipboard(text):
    """On your clipboard: Linux, or Windows through WSL. False if there's no way to get there."""
    import os
    import shutil
    import subprocess
    ways = [(["clip.exe"], "utf-16-le"), (["wl-copy"], "utf-8"), (["xclip", "-selection", "clipboard"], "utf-8"), (["xsel", "--clipboard", "--input"], "utf-8")]
    for way, code in ways:
        if not shutil.which(way[0]) or (way[0] == "wl-copy" and not os.environ.get("WAYLAND_DISPLAY")):
            continue
        try:
            if subprocess.run(way, input=text.encode(code), timeout=5, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0:
                return True
        except (OSError, subprocess.SubprocessError):
            pass
    if os.environ.get("TERM_PROGRAM", "").lower() == "ghostty" and sys.stdout.isatty():
        import base64
        sys.stdout.write(f"\033]52;c;{base64.b64encode(text.encode()).decode()}\a")       # Ghostty puts it there itself, without a program
        sys.stdout.flush()
        return True
    return False


def turned_on(s):
    """What's switched on, in a few words."""
    return ", ".join(["your whole stack"] * s.stack + [words.count(s.rounds, "round")] + ["3 votes"] * (s.votes == 3) + ["probability stasis"] * s.stasis + ["one source counts once"] * s.once + ["past wins"] * s.wins + ["learned points"] * bool(s.learned)
                     + ["the tiny judge"] * bool(s.judge))


def hint(note):
    return YES_OR_NO if note.get("job") == "homework" else ANSWER_HER


def note_pieces(brain):
    """Your notes, as the tools see them."""
    out, paths = [], {}
    for x in brain.h.items:
        if x["kind"] == "note":
            no = x["addr"].split(":")[0]
            paths[no] = paths.get(no) or str((brain.book.look_up(x["addr"]) or {}).get("file") or "note")
            out.append(box.Piece(x["addr"], x["text"], x.get("heading", ""), paths[no]))
    return out


def engine_on(Steered, space=HER_SPACE, trails=None, results=TEST / "results", facts_file=facts.FILE):
    class Winter(Steered):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            self.found = ()                                  # the addresses the last tool showed
            self.path, self.before, self.hers, self.switching = [], "", None, False
            self.last_asked, self.ago = "", 0                # your last question, and how many messages ago that was
            self.prompt = None                               # the prompt she's showing you: (her note, which version of it)
            self.trails = trails or trail.TRAILS
            self.new_bar = lambda: Pink(["route"], before="\n", after="🤖 ")       # one bar for every message, on its own line
            self.bar = None
            if self.on:
                old = self.transport
                self.transport = Engine(old, old.wheel)
                self.ai = OnlyPicks(getattr(self.ai, "model", self.ai))      # rule 3: nothing is generated
                notes = note_pieces(self.brain)
                self.kit = box.Kit(self.config, ROOT, self.storage, self.transport.messages, lambda: her_notes(space), notes=notes,
                                   facts=facts.Facts(facts_file), talk=self.transport.talk)
                try:
                    self.kit.facts.from_notes([(n.addr, n.text, n.path) for n in notes])
                except Exception:
                    pass                                     # she still knows what you told her yourself
                self.log, self.last_turn = steplog.StepLog(self.trails), ""
                self.kit.log = self.log
                self.picker = P1_choose.Picker(getattr(self.transport.llm, "llm", None), P1_choose.chosen(), self.config.private_topics, self.log, both=P1_choose.with_qwen())
                self._load_qwen(P1_choose.saved().get("qwen", ""))
                if self.picker.local is not None or self.picker.service:
                    self.transport.llm = OnlyPicks(self.picker)       # still rule 3: only numbers, whoever picks
                self.says_on = self._what_is_on()
                print(f"✅ Engine ready: {turned_on(self.transport.set)}, {len(box.TOOLS)} tools, healing · nothing is generated\n")

        def _what_is_on(self):
            """The line under your messages in the header."""
            p = self.picker
            self.notes_line = words.count(n, "note") if (n := len({p.path for p in self.kit.notes})) else ""
            who_ = (f"{p.service.NAME} + {self.qwen_name()} pick" if p.pair() else f"{p.service.NAME} picks") if p.service else "your whole stack" if self.transport.set.stack else "3 rounds"
            return f"{who_} · {len(box.TOOLS)} tools"

        def knows(self):
            """Changes when there's something new to find: her engine, the switches, your messages, notes or corrections."""
            t = self.transport
            return steplog.knows(self.brain.book, len(t.wheel.key), replace(t.set, bars=()))

        # ---------- one message ----------
        def chat(self, user_input):
            if not self.on:
                yield from super().chat(user_input)
                return
            text, start = box.unshift(user_input.strip()), time.time()
            self.ago += 1
            if P1_choose.LOOKS_LIKE_A_KEY.search(text):
                yield "That looks like a key, so I didn't save or send it. Type /picker and put it in there, hidden.\n"
                return
            trail.touch(self.trails)
            said = self._prompts(text) or self._command(text) or self._her_answer(text) or self._switch(text) or self._verdict(text) or self._fact_from_you(text)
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
            self.pending = self.hers = self.prompt = None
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
            asked = self._question(text)
            more = classify.is_followup(asked) and self.last_evidence_q and self.before == "maddi"
            r = S1_route.Route("maddi", asked=asked) if (more or t.wheel.key.right(asked)) and not S1_route.hurting(text) else \
                S1_route.route(text, self.config, self.router, self.kit, t.llm, self.before, asked)
            self.path, self.found = ["S1"], ()
            self.bar.plan(STEPS.get({"winter": "fact"}.get(r.kind, r.kind), STEPS["chat"]))
            if r.kind == "fact":
                name, data = self.router.route(r.asked or text)
                self.path += ["T3", "S6"]
                self.bar.stage("fact", "memory.txt")
                self.bar.stage("wheel", "is it still true?")
                self.bar.finish()
                yield from self._fact(user_input, name, data)
            elif r.kind == "winter":
                self.path += ["S6"]
                self.bar.stage("fact", "about herself")
                self.bar.finish()
                yield from self._herself(user_input, start, r.asked or text)
            elif r.kind == "tool":
                yield from self._tool(user_input, r, start)
            elif r.kind == "maddi":
                yield from self._maddi(user_input, start, more, r.asked or text)
            else:
                yield from self._talk(user_input, start, r)
            self.before = r.tool.ADDRESS if r.kind == "tool" else r.kind
            if r.kind in ("maddi", "tool", "fact") and not more:
                self.last_asked, self.ago = r.asked or text, 0
            maddi = r.kind == "maddi"
            self.last_turn = self._write_down(text, r, start, maddi, [p.addr for p in t.drive.claim.picks] if maddi and t.drive and t.drive.claim else
                       [p.addr for p in t.turn.rows] if r.kind == "chat" and t.turn else [p for p, _ in self.found])

        def _question(self, text):
            """S0: the question in it. "what about tea" goes on with your last question, if that was at most 3 messages ago."""
            try:
                asked = S0_question.read(text, self.last_asked if self.ago <= 3 else "", self.transport._me)
            except Exception:                                # reading it better never costs you the answer
                return text
            key = self.transport.wheel.key
            return text if key.find(text) and not key.find(asked) else asked       # you corrected exactly this one before

        def _write_down(self, text, r, start, maddi, uses):
            """This turn, in the step log. If that breaks, you still have your answer."""
            t = self.transport
            try:
                self.log.version = self.knows() if maddi else ""
                return self.log.save(text, r.kind, steplog.of_engine(self.path, t) if maddi else self.path, "" if r.kind == "tool" else t.why, round(time.time() - start, 1), uses,
                                     **({"healed": True} if t.added or t.words else {}))
            except Exception:
                return ""

        def _verdict(self, text):
            """that's right / that's wrong: saved as a correction, and in the step log next to that answer."""
            said = self._correction(text)
            if said and self.last_turn:
                low = same_question(re.sub(r"[\[\]#.!]", " ", text))
                what = "wrong" if WRONG.match(low) else "right" if RIGHT.match(low) and said.startswith("✅") else "" if low == "undo" else None
                if what is not None:
                    self.log.you_said(self.last_turn, what)
            return said

        def _fact_from_you(self, text):
            """remember my favorite yogurt is greek yogurt"""
            want = facts.wants(text)
            if not want:
                return None
            try:
                if want[0] == "forget":
                    old = self.kit.facts.close(want[1])
                    return f"OK, {old[0]} isn't {old[1]} anymore." if old else None
                _, name, value = want
                if T6_private.check(f"{name} {value}", self.config.private_topics).result == NO_MATCH:
                    return "That looks private, so I don't save it."
                at = self.log.save(text, "fact", ["S1"])
                was = self.kit.facts.put(name, value, at)
            except Exception as e:
                return f"I couldn't save that ({type(e).__name__})."
            if was and was.lower() == value.strip().rstrip(".").lower():
                return f"I know: {name} is {was}."
            return f"✅ Saved: {name} is {colors.green(value.rstrip('.'))}" + (f"   (it was {was})" if was else "") + "\n   " + colors.dim(f"to take it back: forget {name}   all of them: facts")

        def _done(self):
            """The bar stays, with how it ended."""
            t = self.transport
            self.bar.finish("not sure" if t.why else "healed" if t.added or t.words or "H2" in t.path else "")

        # ---------- the ways to answer ----------
        def _maddi(self, user_input, start, more, asked):
            """About Maddi: the engine, then the wheel. asked = the question in what you typed."""
            t = self.transport
            question = self.last_evidence_q if more else asked
            if not more:
                self.shown = set()
            res = t.answer(question, frozenset(self.shown) if more else frozenset(), tone_source=user_input)
            self.shown |= set(res.used_ids)
            self.last_evidence_q = question
            read_as = "" if more or classify.norm(question) == classify.norm(box.unshift(user_input)) else question
            if read_as and "S0" not in t.path:
                t.path.insert(0, "S0")
            self.last_route, self.last_debug, self.path = res.route, res.debug, t.path
            self._done()
            self._save(user_input, res.text, start)
            yield res.shown()
            yield f"\n\n⏱️  {time.time() - start:.1f}s\n"
            if res.route != "private":
                yield (f"\n   {colors.dim('S0 read it as: ' + read_as)}" if read_as else "") + self._evidence() + "\n"
                by = self.picker.last if "S5" in t.path else {}
                if by:
                    home = next((u["why"] for u in self.picker.used if u["why"]), "") if self.picker.service else ""
                    bits = [f"{by['tokens']} tokens · ${by['cost']:.5f}" if by["tokens"] else "", f"without {self.picker.service.NAME}: {home}" if home else ""]
                    yield "   " + colors.dim(" · ".join([b for b in bits if b] + ["all picks: k13"])) + "\n"

        def _evidence(self):
            """Everything behind the answer. If showing it breaks, you still have the answer."""
            try:
                return self.transport.block()
            except Exception as e:
                return "\n" + colors.dim(f"   the evidence can't be shown ({type(e).__name__}: {str(e)[:80]}). Paste this to Claude")

        def _tool(self, user_input, r, start):
            """Something to count or look up. The tool answers, not the AI."""
            if r.tool.NEEDS and not r.about:                 # you typed only its address
                self.bar.finish()
                self.path = ["S1", "S6"]
                yield f"{r.tool.ADDRESS} needs something to look for. Try: {colors.green(r.tool.TRY)}\n"
                return
            self.bar.stage("tool", f"{r.tool.ADDRESS} {r.about}".strip())
            out = box.use(r.tool, self.kit, r.about)
            screen, self.found = "\n".join(out.lines), out.picks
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
            hers = self._open_question([n["id"] for n in her_notes(space)[-3:]]) if r.tool.ADDRESS == "K9" else None
            if hers:
                yield "\n  " + colors.dim(hint(hers))
            yield f"\n\n⏱️  {time.time() - start:.1f}s\n"
            head = "✅ proven: " + (out.source or "straight from the tool") if v.proven and out.source else \
                "🟡 not proven: " + ("; ".join(v.why()) or next((m.why for m in v.all if m.result == CANT and m.check in ("T1", "T7")), "no source"))
            yield f"\n🧭 {motor.pink(' steering wheel ')} {head}\n   " + colors.dim(
                f"🔧 {r.tool.ADDRESS}" + (f' "{r.about}"' if r.about else "") + (f", picked by {r.by}" if r.by not in ("rules", "you") else "")) \
                + "\n" + "   " + colors.dim("trail: " + trail.short(self.path) + "   (type: trail)") + "\n"
            if r.tool.ADDRESS == "K9":
                self.hers = self._open_question([n["id"] for n in her_notes(space)[-3:]])

        def _open_question(self, ids=None):
            """Her newest question that you haven't answered, or None."""
            done = trail.read(self.trails)["answered"]
            return next((n for n in reversed(her_notes(space)) if n.get("question") and n.get("quotes") and n["id"] not in done and (ids is None or n["id"] in ids)), None)

        def _herself(self, user_input, start, asked):
            kind = who.about_winter(user_input) or who.about_winter(asked)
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
            if low.split(" ")[0] == "picker":
                return self._who_picks(low[6:].strip())
            if low == "morning":
                return self.news(again=True) or "Nothing new. Type /auto, and she goes looking."
            if low == "stack":
                return self.transport.show_stack() or "There's no answer yet. Ask me something about you first."
            if low == "trail":
                return "Every step of my last answer:\n" + trail.explain(self.path) if self.path else "There's no answer yet to show the steps of."
            if low in ("homework", "my homework", "ur homework", "your homework"):
                return self._homework()
            if low == "facts old":
                old = self.kit.facts._rows("until IS NOT NULL")[-20:]
                return "\n".join(["What was true before:"] + [f"   {n}: {v}   ({since[:10]} to {until[:10]})" for n, v, _, since, until, _ in old]) if old else "Nothing changed yet."
            hers = re.match(r"(?:(?:read|open|show) +)?(?:own\b|log own\b)", low)
            if hers and not steplog.there(space):
                return "I haven't done anything on my own yet. Type /auto and I start."
            opened = (steplog.StepLog(space, "own time") if hers else self.log).read(text, addresses(), lambda q: T6_private.check(q, self.config.private_topics).result == NO_MATCH)
            return opened or self._part(low)

        # ---------- who picks (/picker). The menu with the arrows is in tui/who.py ----------
        def _who_picks(self, want):
            """/picker says who picks. /picker minimax, span, other or qwen changes it. "alone" behind it = without Qwen."""
            names = {"qwen": "", "minimax": "minimax", "m3": "minimax", "minimax m3": "minimax", "span": "span", "span-02": "span", "span 02": "span", "other": "other"}
            alone, want = want.endswith(" alone"), want.removesuffix(" alone").strip()
            if want and want not in names:
                return "I know these: /picker minimax, /picker span, /picker other, /picker qwen"
            name = names.get(want, "")
            if name and (not P1_choose.key_of(name) or name == "other" and not P1_choose.SERVICES[name].set):
                return f"{'Your own service' if name == 'other' else P1_choose.SERVICES[name].NAME} has no key yet. Type /picker, choose it with the arrows, and paste the key there."
            return self.use_picker(name, not alone) if want else self.who_picks()

        def use_picker(self, name, both=True):
            """name = minimax, span, other or "" for Qwen. both = Qwen picks too."""
            P1_choose.choose(name, both=both)
            self.reload_picker()
            return self.who_picks()

        def reload_picker(self):
            p = self.picker
            p.use(P1_choose.chosen(), P1_choose.with_qwen())
            if p.local is not None or p.service:
                self.transport.llm = OnlyPicks(p)
            self.says_on = self._what_is_on()

        def who_picks(self):
            p, qwen = self.picker, self.qwen_name()
            if not p.service:
                return f"{qwen} picks the numbers, alone. Everything stays on this PC.\n   " + colors.dim("change it: /picker   what he picked: k13")
            now, two = p.service.NAME, p.both and p.local is not None
            out = [f"{now} and {qwen} both pick, from the same pile of evidence." if two else f"{now} picks the numbers, alone."]
            if two:
                out.append("   The same line = the answer. Different lines = the evidence bar decides.")
            if p.off:
                out.append(f"   {now} can't right now: {p.off}. So {qwen} does it alone.")
            return "\n".join(out + [f"   Your message and the few chat lines to pick from go to {now}. Never your notes or private topics.",
                                    f"   Today: ${self.log.spent_today():.4f} of at most ${P1_choose.LIMIT:.2f}", "   " + colors.dim("change it: /picker   what they picked: k13")])

        def qwen_name(self, model=""):
            """qwen3.5:9b -> Qwen 9B"""
            model = model or str(getattr(self.picker.local, "model_name", "") or getattr(self.config, "model_name", ""))
            return f"Qwen {model.split(':')[-1].upper()}" if ":" in model else P1_choose.QWEN

        def other_qwens(self):
            """The other Qwens that Ollama has on this PC."""
            try:
                found = self.picker.local.client.list()["models"]
                names = {str(m.get("model") or m.get("name") or "") for m in found}
                return sorted(n for n in names if re.fullmatch(r"qwen3\.5:\d+b", n) and n != self.picker.local.model_name)
            except Exception:
                return []

        def _load_qwen(self, model):
            """Another Qwen for the picks. Winter's own config stays the same. Gives the problem, or \"\"."""
            if not model or self.picker.local is None or model == getattr(self.picker.local, "model_name", model):
                return ""
            try:
                import contextlib
                import io
                from core.llm_ollama import OllamaLLM
                with contextlib.redirect_stdout(io.StringIO()):
                    self.picker.local = OllamaLLM(model, num_ctx=self.config.num_ctx, think=False, timeout=self.config.llm_timeout, warm_up=False)
                return ""
            except Exception as e:
                return f"{type(e).__name__}: {str(e)[:80]}"

        def use_qwen(self, model):
            trouble = self._load_qwen(model)
            if trouble:
                return f"I can't load {self.qwen_name(model)} ({trouble}). Nothing changed."
            P1_choose.choose(self.picker.name, both=self.picker.both, qwen=model)
            self.reload_picker()
            return self.who_picks() + f"\n   The first pick takes a moment longer, because {self.qwen_name(model)} has to be loaded."

        def _homework(self):
            """The questions she tried again, and the next one she wants to ask you about."""
            tried, done = L3_homework.read(space)["tried"], trail.read(self.trails)["answered"]
            if not tried:
                return "No homework yet. When an answer goes wrong, I try it again in my own time. Type /auto to let me."
            out = ["Questions I tried again:"] + [f"   {'✓' if x['found'] else '✗'} {x['question']}   {colors.dim(x['time'])}" for x in list(tried.values())[-10:]]
            ask = next((n for n in reversed(her_notes(space)) if n.get("job") == "homework" and n["id"] not in done), None)
            if ask:
                self.hers = ask
                out += ["", f"   {ask['title']}"] + [f"      {x}" for x in ask["lines"]] + ["   " + colors.dim(hint(ask))]
            return "\n".join(out)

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
            ask = self._open_question() if again else next((n for n in reversed(new) if n.get("question") and n["id"] not in got["asked"]), None) or \
                next((n for n in reversed(notes) if n.get("job") == "homework" and n["id"] not in got["asked"] and n["id"] not in got["answered"]), None)
            if again and not new:
                new = [n for n in notes if n["time"][:10] == notes[-1]["time"][:10]] if notes else []
            test = test if test and (not test["seen"] or again) else None
            if test and test["ask"] and ask and ask.get("job") == "homework":
                ask = None                                   # one yes or no at a time. This one comes the next time
            work = L3_homework.read(space)["last"]
            work = work if work and (again or f"homework {work['time']}" not in got["seen"]) else None
            if not (new or ask or test or work):
                return ""
            out = [f"{motor.pink(' morning page ')} " + colors.dim(words.count(len(new), "new note") if new and not again else "")]
            if test:
                a, b, n = test["scores"]
                out += ["", f"   Truth test   {R6_ask.START} {a} right, {R6_ask.MAIN} {b}, of {n} questions", "   " + colors.dim(test["verdict"])]
                if test["ask"]:
                    self.switching = True
                    out += ["   " + R6_ask.question(test), "   " + colors.dim("type yes or no")]
                R6_ask.seen(results)
            if work:
                out += ["", f"   Homework     {words.count(work['tried'], 'question')} tried again, {work['found']} found"]
                got["seen"].append(f"homework {work['time']}")
                weak = self.log.weak(20)[:1]
                if weak:
                    out += ["   " + colors.dim(f"the step that fails the most: {weak[0][0]} {addresses().get(weak[0][0], ('', ''))[1]} ({weak[0][1]} of {weak[0][2]} times)")]
            show = [n for n in reversed(new) if n.get("job") != "homework" and not n.get("prompts") and n is not ask and n["id"] != (ask or {}).get("id")][:2]
            for n in reversed(show):
                out += ["", f"   {n['title']}  " + colors.dim(n["time"])] + [f"      {x}" for x in n["lines"]]
            if ask:
                self.hers = ask
                out += ["", f"   {ask['title']}  " + colors.dim(ask["time"])] + [f"      {x}" for x in ask["lines"]] + ["   " + colors.dim(hint(ask))]
            left = len([n for n in new if n["id"] != (ask or {}).get("id") and n.get("job") != "homework" and not n.get("prompts")]) - len(show)
            more = sum(n.get("job") == "homework" and n is not ask and n["id"] not in got["answered"] and n["id"] not in got["asked"] for n in notes)
            if more:
                out += ["", "   " + colors.dim(f"{more} more from her homework. One each time you open her, or type: homework")]
            if left > 0:
                out += ["", "   " + colors.dim(f"and {left} more in {space.name}/diary.md")]
            waits = [n for n in reversed(notes) if n.get("prompts") and n["id"] not in got["answered"]]
            if waits and (again or waits[0] in new) and not self.switching and (ask or {}).get("job") != "homework":      # one yes or no at a time
                self.prompt = (waits[0], 0)
                out += [""] + self._show_prompt(whole=False)
            got["seen"] += [n["id"] for n in new if n["id"] not in got["seen"]]
            got["asked"] += [ask["id"]] if ask and ask["id"] not in got["asked"] else []
            trail.write_read(got, self.trails)
            return "\n".join(out)

        # ---------- the prompter: prompts from your own ideas ----------
        def _prompts(self, text):
            """prompts, prompt 2, copy, better, no. Only you ever send one: she puts it on your clipboard, that's all."""
            low = text.lower().strip(" .!?/")
            made = [n for n in her_notes(space) if n.get("prompts")]
            if low in ("prompts", "my prompts", "show prompts", "list prompts"):
                return self._all_prompts(made)
            m = re.fullmatch(r"(?:show |open )?prompt (\d+)", low)
            if m:
                if not 1 <= int(m[1]) <= len(made):
                    return f"There's no prompt {m[1]}. " + (f"They go from 1 to {len(made)}." if made else "I haven't made one yet. Type /auto and I start.")
                self.prompt = (made[-int(m[1])], 0)
                return "\n".join(self._show_prompt())
            if self.prompt is None or low not in ("copy", "copy it", "better", "another", "another one", "no", "nah", "nope"):
                return None
            note, at = self.prompt
            versions = note["prompts"]
            now = versions[min(at, len(versions) - 1)]
            if low.startswith("copy"):
                self._remember(note, f"copy:{now['form']}")
                done = to_clipboard(now["text"])
                return (f"✅ It's on your clipboard. Paste it in Claude or ChatGPT with Ctrl+V.\n\n" if done else "Your clipboard can't be reached from here, so copy it from the screen:\n\n") + colors.green(now["text"])
            if low in ("no", "nah", "nope"):
                self._remember(note, f"no:{now['form']}")
                self.prompt = None
                return "OK, not that one."
            if at + 1 >= len(versions):
                return f"That was the last form for this idea. You can add your own in autonomous/forms, or type: copy"
            self.prompt = (note, at + 1)
            return "\n".join(self._show_prompt())

        def _remember(self, note, what):
            got = trail.read(self.trails)
            got["answered"][note["id"]] = what
            trail.write_read(got, self.trails)

        def _show_prompt(self, whole=True):
            """The lines for the screen. whole = with the prompt itself, else only what it's about."""
            note, at = self.prompt
            now, left = note["prompts"][at], len(note["prompts"]) - at - 1
            out = [f"   A prompt from your idea: {now['title']}  " + colors.dim(note["time"])]
            out += [""] + [colors.green(x) for x in now["text"].split("\n")] + [""] if whole else [f"      {x}" for x in note["lines"]]
            return out + ["   " + colors.dim("type copy" + (", better (another form)" if left else "") + " or no" + ("" if whole else ".   To read it first: prompt 1"))]

        def _all_prompts(self, made):
            if not made:
                return "I haven't made a prompt yet. In my own time I turn your ideas into prompts for Claude or ChatGPT. Type /auto and I start."
            said = trail.read(self.trails)["answered"]
            state = lambda n: {"copy": "✓ copied", "no": "✗ no"}.get(said.get(n["id"], "").partition(":")[0], "new")
            return "\n".join(["Prompts from your own ideas, the newest first:"] + [
                f"   {k:2}  {n['prompts'][0]['title']}: {motor.short(n['lines'][0].split('  ', 1)[-1], 60)}   " + colors.dim(f"{n['time'][:10]} · {state(n)}") for k, n in enumerate(reversed(made[-15:]), 1)]
                + ["   " + colors.dim("read one: prompt 1   then: copy, better or no")])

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
            self.says_on = self._what_is_on()
            return f"Done. On from now: {turned_on(new)}.\n   " + colors.dim("to go back: python truth-test/run.py --undo")

        def _her_answer(self, text):
            """You answered her question. It goes in the answer key, so she really learns from it."""
            n, low = self.hers, text.lower().strip(" .!")
            homework = n is not None and n.get("job") == "homework"
            yes, no = low in ("yes", "y", "yeah", "yep", "right", "thats right", "that's right"), low in ("no", "n", "nah", "nope", "wrong", "thats wrong", "that's wrong")
            if n is None or not (yes or no if homework else low in ("1", "2", "both", "neither", "none")):
                return None
            self.hers = None
            got = trail.read(self.trails)
            got["answered"][n["id"]] = low
            trail.write_read(got, self.trails)
            key, picks = self.transport.wheel.key, [Pick(*q) for q in n["quotes"]]
            if homework:
                key.mark(n["question"], picks, right=yes)
                return f"✅ Thanks! From now on that's my answer to \"{n['question']}\"." if yes else "Got it, that's not it. I'll look for another one."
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
        import room
        from test_stack.joined.chat import join
        room.make({winter.Config.load().model_name, P1_choose.saved().get("qwen", "")})       # or her small models may not fit on the card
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
