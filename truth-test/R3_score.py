"""R3 - the score. Simple counting, and an honest answer to: could this be luck?"""
from dataclasses import dataclass, field, replace
from math import comb
from textwrap import wrap

import R1_make as make
from marks import Pick
from R2_run import ALONE, BLIND, V7, V9, BEST, JUDGE, LEARNED, NEVER, READ, START, NO_QWEN, NOTES, MAIN, ONCE, ONE_ROUND, STASIS, UNCHECKED, VOTES, WINS
from settings import Settings
from toolbox.box import from_message

RIGHT, UNKNOWN, WRONG, UNSURE = "right", "the rules can't tell", "wrong", "not sure"
SURE = 0.05                        # main.py against start.py: a gap only counts if luck would make it less than 1 time in 20
STRICT = 0.0055                    # the switches: with 9 of them, luck gets 9 tries. That's why it's 1 in 180 here. More switches = stricter
FEW = 30                           # fewer questions than this can't decide anything
TOGETHER = "everything that helped"
BETTER, WORSE, MIXED, LUCK = "better", "worse", "mixed", "could be luck"


def mark(case, shown):
    """The first line she showed: right, wrong, or can the rules not tell?"""
    if isinstance(shown.first, Pick):                        # from a note. The questions are about your messages, so a note can only be clearly wrong if it's about something else
        return WRONG if case.kind == make.NEVER and not from_message(case.group, shown.first.words) else UNKNOWN
    if case.kind == make.NEVER:
        return RIGHT if shown.first is None else WRONG
    if shown.first is None:
        return UNSURE
    return RIGHT if shown.first in case.right else UNKNOWN if case.maybe is None or shown.first in case.maybe else WRONG


def count(cases, got, what):
    """[True / False] for every question: is this what happened?"""
    return [mark(c, got[c.q]) == what for c in cases]


def luck(a, b):
    """(only in a, only in b, how often luck alone makes a gap this big if there's no real difference: 0 to 1)"""
    only_a, only_b = sum(x and not y for x, y in zip(a, b)), sum(y and not x for x, y in zip(a, b))
    n, few = only_a + only_b, min(only_a, only_b)
    return only_a, only_b, min(1.0, 2 * sum(comb(n, k) for k in range(few + 1)) / 2 ** n) if n else 1.0


@dataclass(frozen=True)
class Gap:
    """One version against another. Two things count: more right answers, and fewer wrong ones."""
    right: tuple                   # (only the other one was right, only this one was right, luck)
    wrong: tuple                   # (only the other one was wrong, only this one was wrong, luck)
    says: str

    @property
    def more(self):
        """'+4 right, -2 wrong'"""
        return f"{self.right[1] - self.right[0]:+d} right, {self.wrong[1] - self.wrong[0]:+d} wrong"


def against(cases, other, this, limit):
    """Is this one better than the other? Each of the two counts gets half of the limit."""
    right, wrong = (luck(count(cases, other, k), count(cases, this, k)) for k in (RIGHT, WRONG))
    sure = lambda x: x[2] < limit / 2
    good = sure(right) and right[1] > right[0], sure(wrong) and wrong[0] > wrong[1]
    bad = sure(right) and right[0] > right[1], sure(wrong) and wrong[1] > wrong[0]
    return Gap(right, wrong, MIXED if any(good) and any(bad) else BETTER if any(good) else WORSE if any(bad) else LUCK)


def one_in(p):
    """0.004 -> 'about 1 time in 250'"""
    return "less than 1 time in 1,000" if p < 0.001 else f"about 1 time in {round(1 / p):,}" if p < 0.4 else "about half the time"


def bars(cases, got):
    """What a bar really meant: ((from, to, times the answer was clearly right, times seen), ...). Only answers she really gave."""
    seen = [(got[c.q].bar, mark(c, got[c.q]) == RIGHT) for c in cases if got[c.q].bar is not None and got[c.q].first is not None]
    return tuple((a, b, sum(ok for p, ok in seen if a <= p <= b), sum(a <= p <= b for p, _ in seen)) for a, b in ((0, 3), (4, 6), (7, 8), (9, 10)))


# ---------------------------------------------------------------- everything the test found out
@dataclass
class Outcome:
    cases: list                                              # the questions in the table
    results: dict = field(default_factory=dict)              # {version: {question: Shown}}
    texts: dict = field(default_factory=dict)                # {row: the words}, only of lines that were shown or are right
    pool: list = field(default_factory=list)                 # all questions the points were checked with, without Qwen
    points: dict = field(default_factory=dict)               # {"guess": {question: Shown}, "learned": {question: Shown}}
    learned: tuple = ()                                      # the numbers Winter gets if they help
    marks: tuple = ()                                        # your own marks: ((right pairs, pairs) with my guesses, the same with learned points)
    qwen: dict = field(default_factory=dict)
    broke: list = field(default_factory=list)
    stopped: str = ""
    judge: tuple = ()                                        # the tiny judge's numbers, learned from all questions
    where: dict = field(default_factory=dict)                # {question: where the right line got stuck}, for start.py
    judged: bool = False                                     # were the lines the rules can't judge read by someone?
    now: Settings = Settings()                               # what's switched on before the test. A switch that isn't tested stays how it is
    parts: dict = field(default_factory=dict)                # {"without gradient": {question: Shown}}, without Qwen
    parts_on: list = field(default_factory=list)             # the questions the parts were tested on
    learned_on: list = field(default_factory=list)           # the questions the points were learned from

    def __post_init__(self):
        self.parts_on = self.parts_on or self.pool
        self.learned_on = self.learned_on or self.pool

    def right(self, name, cases=None):
        return sum(count(cases or self.cases, self.results[name], RIGHT))

    def main(self):
        """start.py against main.py, or None."""
        return against(self.cases, self.results[MAIN], self.results[START], SURE) if {MAIN, START} <= set(self.results) else None

    def switch(self, name):
        """One changed thing against start.py as it is."""
        tried = len([k for k in self.results if k not in (MAIN, START)])
        return against(self.cases, self.results[START], self.results[name], min(STRICT, SURE / max(1, tried)))

    def part(self, name):
        """Your stack without one part, against all of it. Both without Qwen."""
        return against(self.parts_on, self.results[NO_QWEN], self.parts[name], SURE / max(1, len(self.parts)))

    def points_gap(self):
        return against(self.learned_on, self.points["guess"], self.points["learned"], SURE) if self.points else None

    def points_help(self):
        """Better on questions they never saw, not worse on the lines you marked yourself, and not worse with Qwen on top."""
        gap = self.points_gap()
        if gap is None or gap.says != BETTER or not self.learned:
            return False
        fine = not self.marks or not self.marks[0][1] or self.marks[1][0] >= self.marks[0][0]
        return fine and (LEARNED not in self.results or self.switch(LEARNED).says != WORSE)

    def helped(self):
        """The switches that earned their place. The 3 rounds aren't one of them: looping is your rule, only you can turn that off."""
        if len(self.cases) < FEW or START not in self.results:
            return []
        return [k for k in (VOTES, STASIS, ONCE, WINS, JUDGE) if k in self.results and self.switch(k).says == BETTER] + [LEARNED] * self.points_help()

    def switches(self, on):
        """The switches from now on. Only what was tested can change."""
        now, was = self.now, lambda name, new, now: new if name in self.results else now
        return replace(now, bars=(), votes=was(VOTES, 3 if VOTES in on else 1, now.votes), stasis=was(STASIS, STASIS in on, now.stasis), once=was(ONCE, ONCE in on, now.once),
                       wins=was(WINS, WINS in on, now.wins), judge=was(JUDGE, self.judge if JUDGE in on else (), now.judge),
                       learned=(self.learned if LEARNED in on else ()) if self.points else now.learned,
                       notes=was(NOTES, NOTES in self.results and self.switch(NOTES).says != WORSE, now.notes))

    def decide(self):
        """(what's switched on from now, the names of what helped, the version whose bars count)"""
        on = self.helped()
        if len(on) > 1:                                      # did they also help together? Else only the best one
            best = max(on, key=lambda k: self.right(k) if k in self.results else 0)
            on = on if TOGETHER in self.results and self.right(TOGETHER) >= self.right(best) else [best]
        main = self.main()
        if main and main.says == WORSE:
            on = []
        used = TOGETHER if len(on) > 1 else on[0] if on and on[0] in self.results else START
        return self.switches(on), on, used


# ---------------------------------------------------------------- in plain words
def blocks(level):
    return "█" * round(level * 20) + "░" * (20 - round(level * 20))


def ordered(results):
    first = [k for k in (MAIN, START, V9, BLIND, UNCHECKED, ONE_ROUND, VOTES, STASIS, ONCE, WINS, LEARNED, JUDGE, TOGETHER, NOTES, NO_QWEN, ALONE, V7) if k in results]
    return first + [k for k in results if k not in first]


def table(o, paint=blocks):
    """Only counts. What they mean is said in words, under it."""
    n = len(o.cases)
    hide = o.judged and not any(any(count(o.cases, got, UNKNOWN)) for got in o.results.values())       # a line from a note is never on the sheet, so it can stay open
    out = [f"{f'{n} questions':25}{'RIGHT':>5} {'':20}" + ("" if hide else "can't tell".rjust(12)) + f"{'wrong':>8}{'not sure':>10}{'asks Qwen':>11}"]
    for name in ordered(o.results):
        got = o.results[name]
        r, u, w, s = (sum(count(o.cases, got, k)) for k in (RIGHT, UNKNOWN, WRONG, UNSURE))
        asked = sum(got[c.q].asked for c in o.cases) / max(1, n)
        out.append(f"{name if name in (START, MAIN) else '  ' + name:25}{r:>5} {paint(r / max(1, n))}" + ("" if hide else f"{u:>12}") + f"{w:>8}{s:>10}{asked:>10.1f}x")
    return out


def kinds(o):
    """The same score, split by the kind of question. Only for the two that matter most."""
    found = [k for k in make.KINDS if any(c.kind == k for c in o.cases)]
    out = [f"{'':25}" + "".join(f"{k:>16}" for k in found)]
    for name in (MAIN, START):
        if name in o.results:
            mine = {k: [c for c in o.cases if c.kind == k] for k in found}
            out.append(f"{name:25}" + "".join(f"{f'{o.right(name, mine[k])} of {len(mine[k])}':>16}" for k in found))
    return out


def misses(o):
    """For every question that start.py didn't get right: was the right line never found, or did she pick another one?"""
    if START not in o.results or not o.where:
        return []
    lost = [c for c in o.cases if c.right and c.q in o.where and mark(c, o.results[START][c.q]) != RIGHT]
    out = [f"Where the right line got stuck, {len(lost)} times (a line the rules can't judge counts as a miss here):"]
    for k in (NEVER, READ, BEST):
        mine = [c for c in lost if o.where[c.q] == k]
        by = ", ".join(f"{x}: {n}" for x in make.KINDS if (n := sum(c.kind == x for c in mine)))
        out.append(f"   {len(mine):>3}  {k}" + (f"   ({by})" if by else ""))
    return out + [""]


def honest(o):
    """Is the judge's % true? Only the lines the rules can judge."""
    if ALONE not in o.results:
        return []
    seen = [(s.sure, mark(c, s) == RIGHT) for c in o.cases for s in [o.results[ALONE][c.q]] if s.sure is not None and mark(c, s) in (RIGHT, WRONG)]
    out = [f"{round(100 * a)}-{round(100 * min(b, 1))}%: right {sum(ok for p, ok in seen if a <= p < b)} of {n}" for a, b in ((0, .4), (.4, .6), (.6, .8), (.8, 1.01))
           if (n := sum(a <= p < b for p, _ in seen))]
    return ["When the tiny judge said this, it was (without the lines the rules can't judge):", "   " + "    ".join(out), ""] if out else []


ICON = {RIGHT: "✓", UNKNOWN: "?", WRONG: "✗", UNSURE: "–"}


def line(o, row, n=78):
    text = " ".join(o.texts.get(row, "").split())
    return text if len(text) <= n else text[:n - 3] + "..."


def answer(o, case, name):
    s = o.results[name][case.q]
    return f"{ICON[mark(case, s)]} " + ("not sure" if s.first is None else f'"{line(o, s.first)}"')


def examples(o, most=3):
    """A few questions where they didn't agree, so you can see it for yourself."""
    out = []
    if not {MAIN, START} <= set(o.results):
        return out
    yours, bar = count(o.cases, o.results[MAIN], RIGHT), count(o.cases, o.results[START], RIGHT)
    for title, want in ((f"Only {START} was right", (False, True)), (f"Only {MAIN} was right", (True, False))):
        found = [c for c, a, b in zip(o.cases, yours, bar) if (a, b) == want]
        if found:
            out.append(f"{title} ({len(found)}):")
            for c in found[:most]:
                out += [f"   {c.q}", f"      {START:9} {answer(o, c, START)}", f"      {MAIN:9} {answer(o, c, MAIN)}"]
    return out


def everything(o):
    """Every question with both answers, for results/answers.txt"""
    out = ["✓ right   ? the rules can't tell   ✗ wrong   – not sure", ""]
    for c in o.cases:
        out.append(f"{c.q}   ({c.kind})")
        out += [f"   {name:22} {answer(o, c, name)}" for name in (MAIN, START) if name in o.results]
        out += ["   " + (f'a right answer: "{line(o, min(c.right))}"' if c.right else "the right answer: not sure"), ""]
    return out


def meaning(o):
    """What that means for you: what's real, what isn't broken, what isn't proven. Only what the numbers say."""
    real, fine, unproven, gap = [], [], [], o.main()
    if gap:
        (a, b, p), (a_wrong, b_wrong, p2) = gap.right, gap.wrong
        how = f"{b} right answers only {START} had, {a} only {MAIN}."
        wrong = f" Wrong ones: {b_wrong} only {START}, {a_wrong} only {MAIN}." if a_wrong or b_wrong else ""
        chance = f" If they were equally good, luck would make a gap like that {one_in(min(p, p2))}."
        if len(o.cases) < FEW:
            unproven.append(f"{START} or {MAIN}? {len(o.cases)} questions can't decide that. ({how})")
        elif gap.says == BETTER:
            real.append(f"{START} beats {MAIN}. {how}{wrong}{chance}")
        elif gap.says == WORSE:
            real.append(f"{MAIN} beats {START}. {how}{wrong}{chance} So use python main.py for now. I didn't switch anything on.")
        elif gap.says == MIXED:
            real.append(f"It's mixed: one has more right answers, the other fewer wrong ones. {how}{wrong}")
        else:
            unproven.append(f"{START} or {MAIN}? {how}{wrong} A gap like that can be luck.")
        quiet = [c for c in o.cases if c.kind == make.NEVER]
        if quiet:
            fine.append(f"Being honest: asked about {len(quiet)} things you never talked about, she said \"not sure\" {o.right(START, quiet)} times ({MAIN}: {o.right(MAIN, quiet)}).")
    lucky = " That can be luck."
    for name in ordered(o.results):
        if name in (MAIN, START, LEARNED, TOGETHER) or START not in o.results:
            continue
        g = o.switch(name)
        if name == NO_QWEN:
            where = {WORSE: "Qwen helps.", BETTER: "Qwen makes it worse.", MIXED: "Qwen helps with some and hurts with others."}.get(g.says)
            (real if where else unproven).append(f"{where or 'That Qwen helps.'} Without him: {g.more}." + ("" if where else lucky))
        elif name == NOTES:
            if g.says == WORSE:
                real.append(f"Your notes get in the way of answers from your messages ({g.more}), so they'd go out of the fight. You can still search them with k10.")
            else:
                fine.append(f"Your notes don't get in the way of answers from your messages ({g.more}). These questions can't show if they help, because they're all about your messages.")
        elif name == V9:
            back = f"With only a part of it, like in v9: {g.more}."
            if g.says == WORSE:
                real.append(f"Your whole stack helps. {back}")
            elif g.says == BETTER:
                real.append(f"Your whole stack makes it worse than a part of it. {back} Paste this to Claude, because that means I put it together wrong.")
            else:
                unproven.append(f"That your whole stack beats a part of it. {back}{lucky}")
        elif name in (BLIND, UNCHECKED):
            what = "Showing Qwen the evidence" if name == BLIND else "The self-check"
            (unproven if g.says == LUCK else real).append(f"{what}{': that it helps' if g.says == LUCK else ' helps' if g.says == WORSE else ' makes it worse' if g.says == BETTER else ' helps with some and hurts with others'}. Without it: {g.more}." + (lucky if g.says == LUCK else ""))
        elif name == V7:
            back = f"Without them: {g.more}."
            if g.says == WORSE:
                real.append(f"The v8 fixes help. {back}")
            elif g.says == BETTER:
                real.append(f"The v8 fixes make it worse. {back} Paste this to Claude.")
            else:
                unproven.append(f"That the v8 fixes help. {back} That can be luck.")
        elif name == ONE_ROUND:
            if g.says == BETTER:
                real.append(f"Looking only once is clearly better ({g.more}). The loop is your rule, so I left it on. Tell me if you want it off.")
            elif g.says == WORSE:
                real.append(f"The 3 rounds help. With 1 round: {g.more}.")
            else:
                unproven.append(f"That 3 rounds beat 1. With 1 round: {g.more}. The loop stays on, because it's your rule.")
        elif g.says == LUCK:
            unproven.append(f"{name}: {g.more}.{lucky}")
        else:
            real.append(f"{name}: {'mixed' if g.says == MIXED else 'clearly ' + g.says} ({g.more}).")
    if o.parts:
        by = {k: [name.removeprefix("without ") for name in o.parts if o.part(name).says == k] for k in (WORSE, BETTER, MIXED, LUCK)}
        if by[WORSE]:
            real.append(f"These parts of your stack clearly help: {', '.join(by[WORSE])}.")
        for k, says in ((BETTER, "It's clearly better without"), (MIXED, "It's mixed for")):
            if by[k]:
                real.append(f"{says}: {', '.join(by[k])}. It's your stack, so I left it on. Paste this to Claude.")
        if by[LUCK]:
            unproven.append(f"What these parts add by themselves: {', '.join(by[LUCK])}. Without one of them the others fill in, so the gap can be luck.")
    if o.points:
        g, total = o.points_gap(), lambda k, what: sum(count(o.learned_on, o.points[k], what))
        text = (f"Learned points{'' if g.says == LUCK else ', ' + ('mixed' if g.says == MIXED else 'clearly ' + g.says)}: on {len(o.learned_on)} questions they never saw, "
                f"{total('learned', RIGHT)} right instead of {total('guess', RIGHT)}, and {total('learned', WRONG)} wrong instead of {total('guess', WRONG)} (without Qwen).")
        if o.marks and o.marks[0][1]:
            text += f" On the lines you marked yourself: {o.marks[1][0]:g} of {o.marks[0][1]} pairs in the right order, with my guesses {o.marks[0][0]:g}."
        (unproven if g.says == LUCK else real).append(text + (lucky if g.says == LUCK else ""))
    if o.broke:
        fine.append(f"⚠️  The loop broke {len(o.broke)} way(s), and your transport model answered then: {'; '.join(sorted(o.broke))}. Paste this to Claude.")
    out = []
    for title, lines in (("✅ Real", real), ("👌 Not broken", fine), ("🟡 Not proven", unproven)):
        out += [title] + [y for x in lines for y in wrap(x, 100, initial_indent="   - ", subsequent_indent="     ")] if lines else []
    return out


def parts(o):
    """Your stack, with one part switched off at a time."""
    if not o.parts or NO_QWEN not in o.results:
        return []
    n = len(o.parts_on)
    total = lambda got, what: sum(count(o.parts_on, got, what))
    all_of_it = o.results[NO_QWEN]
    out = [f"What every part of your stack is worth, without Qwen, {n} questions:", f"   {'all of it':24}{total(all_of_it, RIGHT):>4} right{total(all_of_it, WRONG):>5} wrong"]
    for name, got in o.parts.items():
        out.append(f"   {name:24}{total(got, RIGHT):>4} right{total(got, WRONG):>5} wrong   ({o.part(name).more})")
    return out + [""]


def report(o, paint=blocks):
    out = [""]
    if o.stopped:
        out += [f"⏸️  Not finished: {o.stopped}. What's done is saved, so run it again to go on.", ""]
    if START not in o.results and MAIN not in o.results:
        return out[:-1]
    out += table(o, paint) + [""] + kinds(o) + [""] + examples(o) + [""]
    meant = lambda cases, got: "   " + "    ".join(f"{a}-{b}: right {ok} of {k}" for a, b, ok, k in bars(cases, got) if k)
    out += parts(o)
    if START in o.results:
        out += misses(o) + honest(o)
        out += ["How often she was right, by how full the best bar was:", meant(o.cases, o.results[START])]
        for name in (START, JUDGE):
            if name in o.results:
                bad = sum((s.bar or 0) >= 7 and mark(c, s) == WRONG for c in o.cases for s in [o.results[name][c.q]])
                out.append(f"Sure but wrong (a bar of 7 or more), {name}: {bad}")
    if o.points and o.learned:
        from R4_learn import explain
        out += ["The same with the learned points, without Qwen:", meant(o.learned_on, o.points["learned"]), ""]
        out += ["What each piece of evidence is worth, in points on the bar:", f"   {'':30}{'first guess':>12}{'learned':>10}"]
        out += [f"   {name:30}{was:>+12.1f}{now:>+10.1f}" for name, was, now in explain(o.learned)]
    return out + ["", "What that means for you"] + meaning(o)
