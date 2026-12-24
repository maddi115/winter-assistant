"""Answer checker: double-checks Winter's query results before you see them. Rules only, no AI.

  search -> stasis -> pick -> check -> heal

Five checks on every answer built from your messages:
  1. your real words    every quote is really in your messages, word for word
  2. about it           the quote mentions the thing that was asked
  3. backs it up        the quote really supports the yes / no
  4. nothing newer      looks through ALL your messages (not just the top 20) for a newer one that says the opposite
  5. nothing private    no private topic shows up

If a check fails, it heals once from your own messages, then checks again. Still wrong -> idk.
If Winter said idk, it looks through all your messages once more for something she missed.

It wraps the transport model from outside. No file of Winter's is changed.
"""
from dataclasses import replace

from retrieval.evidence_search import FAVORITE, FIRST_PERSON, REACTION
from retrieval.gradient import content_terms, stem, tokenize
from transport import classify, templates
from transport.packer import pack, split_sentences
from transport.verdict import (FEELING_VERBS, HABIT_VERBS, MODALS, NEGATORS, OTHERS, SUBJECT, _tokens,
                               action_polarity, base_forms, mentions_object, polarity_about, verb_forms)

PROBLEMS = {"your real words": "a quote didn't match your messages", "nothing newer disagrees": "a newer message says the opposite",
            "nothing private": "something private was showing"}
STAGES = ["search", "stasis", "pick", "check", "heal"]
HABIT_FORMS = {f for v in HABIT_VERBS for b in base_forms(v) for f in verb_forms(b)}
NEW_THOUGHT = SUBJECT | OTHERS | {"and", "but", "when", "while", "because", "cuz", "cause", "if", "then", "start",
                                  "starts", "started", "is", "are", "was"}
PEOPLE = OTHERS | {"everybody", "person", "guy", "girl", "streamer", "streamers", "channel", "one"}


def ask_about(question):
    """What the question is really asking, using Winter's own rules."""
    q = classify.unslang(question)
    verbs = classify.question_verbs(q) or []
    objects = [t for t in content_terms(q) if t not in {stem(v) for v in verbs}]
    subject = objects[-1:]
    # the word as you typed it ("burritos", not "burrito", and never the "what" in "or what")
    thing = next((w for w in reversed(tokenize(q)) if stem(w) in subject), subject[0] if subject else "it")
    return {"q": q, "thing": thing, "verbs": verbs, "objects": objects, "subject": objects[-1:],
            "flip": classify.asks_negative(q), "yes_no": classify.question_type(q) == "yes_no",
            "have": classify.asks_possession(q),
            "feeling": not verbs or any(v in FEELING_VERBS for v in verbs)}


def habit_about(text, subject):
    """'i drink coffee everyday' -> True for coffee. 'everybody i watch starts streaming' -> False."""
    toks = _tokens(text)
    st = [stem(t) for t in toks]
    for i, t in enumerate(toks):
        if t not in HABIT_FORMS:
            continue
        near = toks[max(0, i - 4):i]
        who = [n for n, w in enumerate(near) if w in SUBJECT or w in OTHERS]
        if not who or near[who[-1]] not in SUBJECT or (MODALS | NEGATORS) & set(near):
            continue
        me = max(0, i - 4) + who[-1]
        if me and toks[me - 1] in PEOPLE:                  # "everybody I watch": the people are watched
            continue
        for k in range(i + 1, min(len(toks), i + 6)):
            if st[k] in subject:
                return True
            if toks[k] in NEW_THOUGHT:
                break
        if me and st[me - 1] in subject:     # "coffee i drink everyday"
            return True
    return False


def states(text, ask):
    """+1 / -1 if this message clearly says yes / no about the thing asked, else 0."""
    if text.strip().endswith("?") or not ask["subject"] or not mentions_object(text, ask["subject"]):
        return 0
    if not (FIRST_PERSON & set(tokenize(text)) or FAVORITE.search(text) or REACTION.search(text)):
        return 0
    if ask["feeling"]:
        return polarity_about(text, ask["subject"]) or int(habit_about(text, ask["subject"]))
    return action_polarity(text, ask["verbs"])


def when(row):
    return row.get("ts") or row.get("date") or ""


def _plain(text):
    return " ".join(_tokens(text))


class CheckedTransport:
    """Acts like Winter's transport model, with the checks added on top."""

    def __init__(self, inner, make_bar=None):
        self.inner = inner
        self.make_bar = make_bar           # returns a progress bar, or None for silent
        self.before = None                 # Winter's answer before the checker touched it
        self.report = {}

    def __getattr__(self, name):           # everything else is Winter's own
        return getattr(self.inner, name)

    @property
    def rows(self):
        return self.inner.searcher.store.rows

    # ---------- the checks ----------
    def scan(self, ask):
        """Every message of yours that clearly answers this, newest first: [(row index, +1 / -1)]"""
        keys = [s[:4] for s in ask["subject"]]
        found = [(i, states(r["text"], ask)) for i, r in enumerate(self.rows)
                 if any(k in r["text"].lower() for k in keys)]
        return sorted([(i, s) for i, s in found if s], key=lambda p: when(self.rows[p[0]]), reverse=True)

    def check(self, res, ask, found):
        """[(name, True / False)]. Only checks that make sense for this kind of question."""
        out = []
        quotes = [self.rows[i]["text"] for i in res.used_ids if 0 <= i < len(self.rows)]
        body = _plain(res.text)
        real = lambda t: any(_plain(s) and _plain(s) in body for s in [t] + split_sentences(t))
        # a quote starts with a cleaned-up @name, so compare without it
        clean = lambda t: " ".join(w for w in t.split() if not w.strip("\"'").startswith("@"))
        out.append(("your real words", len(quotes) == len(res.used_ids) > 0 and all(real(clean(t)) for t in quotes)))
        verdict = res.debug.get("verdict")
        if ask["yes_no"] and ask["subject"] and res.debug.get("qtype") != "compare":
            out.append((f"about {ask['thing']}", all(mentions_object(t, ask["subject"]) for t in quotes)))
            if verdict in ("YES", "NO") and ask["verbs"] and not ask["have"]:
                want = 1 if (verdict == "YES") != ask["flip"] else -1
                backing = [i for i in res.used_ids if states(self.rows[i]["text"], ask) == want]
                out.append((f"backs the {verdict.lower()}", bool(backing)))
                newest = max((when(self.rows[i]) for i in backing), default="")
                out.append(("nothing newer disagrees", not any(s == -want and when(self.rows[i]) > newest
                                                               for i, s in found)))
        pattern = classify.private_pattern(getattr(self.inner.c, "private_topics", []))
        out.append(("nothing private", not (pattern and pattern.search(res.text))))
        return out

    def rebuild(self, res, ask, found):
        """The potion: the same kind of answer, built only from messages that clearly say it."""
        tone = res.debug.get("tone", "neutral")
        debug = dict(res.debug)
        if found:
            top, sign = found[0]
            older = [i for i, s in found[1:] if s == -sign]
            changed = bool(older)
            picks = [top, older[0]] if changed else [i for i, _ in found[:3]]
            verdict = "YES" if (sign > 0) != ask["flip"] else "NO"
            kind = "CHANGED" if changed else verdict
        else:                              # nothing clear: say so, but still show what was found
            about = [i for i in res.used_ids if mentions_object(self.rows[i]["text"], ask["subject"])]
            if not about:
                return None
            picks, changed, verdict, kind = about[:2], False, "UNCLEAR", "UNCLEAR"
        debug["verdict"] = verdict
        vessels = pack([dict(self.rows[i], idx=i) for i in picks], ask["q"], 3)
        return self.inner._finish(templates.pick(kind, tone), vessels, "yes_no", changed, "healed", debug)

    # ---------- the flow ----------
    def answer(self, question, exclude=frozenset(), tone_source=None):
        bar = self.make_bar() if self.make_bar else None
        if bar is None:
            return self._answer(question, exclude, tone_source, lambda *a: None)
        with bar:
            res = self._answer(question, exclude, tone_source, bar.stage)
            r = self.report
            bar.finish({"ok": "all good", "healed": "healed", "idk": "not sure enough", "found": "found one she missed",
                        "none": "nothing to check"}[r["end"]], ok=r["end"] != "idk")
        self._print(bar)
        return res

    def _answer(self, question, exclude, tone_source, stage):
        res = self._watched(question, exclude, tone_source, stage)
        self.before = res
        ask = ask_about(question)
        self.report = {"checks": [], "end": "none"}
        can_scan = ask["yes_no"] and ask["verbs"] and ask["subject"] and not ask["have"] and res.debug.get("qtype") != "compare"

        if res.route.startswith("idk"):
            if can_scan and not exclude:
                stage("check", "did she miss anything?")
                found = self.scan(ask)
                if found:
                    stage("heal", "using what she missed")
                    new = self.rebuild(res, ask, found)
                    checks = self.check(new, ask, found)
                    if all(ok for _, ok in checks):
                        self.report = {"checks": checks, "end": "found"}
                        return new
            return res

        stage("check", "reading all your messages")
        found = self.scan(ask) if can_scan else []
        checks = first = self.check(res, ask, found)
        if all(ok for _, ok in checks):
            self.report = {"checks": checks, "end": "ok"}
            return res
        failed = [n for n, ok in first if not ok]
        stage("heal", "fixing: " + failed[0])
        if can_scan and "nothing private" not in failed:
            new = self.rebuild(res, ask, found)
            if new:
                checks = self.check(new, ask, found)
                if all(ok for _, ok in checks):
                    self.report = {"checks": checks, "end": "healed", "failed": failed}
                    return new
        self.report = {"checks": first, "end": "idk", "failed": failed}
        kind = "PRIVATE" if "nothing private" in failed else "IDK"
        return replace(res, text=templates.pick(kind, res.debug.get("tone", "neutral")), display="",
                       route="private" if kind == "PRIVATE" else "idk_check", used_ids=[], debug=dict(res.debug))

    def _watched(self, question, exclude, tone_source, stage):
        """Run Winter's own answer, and move the bar as she reaches each step."""
        from transport import engine
        heard = {}
        searcher = self.inner.searcher
        real = {n: getattr(engine, n) for n in ("gate", "vote", "decide")}
        search = searcher.search

        def tap(name, step, note):
            def f(*a, **k):
                stage(step, note)
                r = real[name](*a, **k)
                if name == "decide":
                    heard["verdict"] = r[0]
                return r
            return f

        def tapped_search(*a, **k):
            stage("search", "vector + gradient")
            return search(*a, **k)

        searcher.search = tapped_search
        engine.gate = tap("gate", "stasis", "do they agree?")
        engine.vote = tap("vote", "pick", "AI picks numbers")
        engine.decide = tap("decide", "pick", "yes or no?")
        try:
            stage("search", "vector + gradient")
            res = self.inner.answer(question, exclude, tone_source=tone_source)
        finally:
            del searcher.search
            for n, f in real.items():
                setattr(engine, n, f)
        verdict = heard.get("verdict")
        if verdict == "UNCLEAR" and res.debug.get("possession"):
            verdict = "YES"                                  # same rule as transport/engine.py
        res.debug["verdict"] = verdict
        return res

    def _print(self, bar):
        r = self.report
        if not bar.live:
            return
        pink, dim, off = "\033[38;2;255;110;200m", "\033[2m", "\033[0m"
        if r.get("failed"):
            why = ", ".join(PROBLEMS.get(n, "the quote doesn't back it up" if n.startswith("backs") else
                                         "the quote is about something else") for n in r["failed"])
            bar.out.write(f"   {dim}🧪 {'fixed' if r['end'] == 'healed' else 'stopped'}: {why}{off}\n")
        if r["checks"]:
            bar.out.write("   " + "  ".join(f"{pink}{'✓' if ok else '✗'}{off} {n}" for n, ok in r["checks"]) + "\n")
        bar.out.write("🤖 ")
        bar.out.flush()
