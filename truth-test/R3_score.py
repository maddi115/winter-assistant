"""R3 - the score. Simple counting, and an honest answer to: could this be luck?"""
from dataclasses import dataclass, field
from math import comb
from textwrap import wrap

import R1_make as make
from R2_run import LEARNED, NEW, NO_QWEN, OLD, ONE_ROUND, STASIS, VOTES
from settings import Settings

RIGHT, UNKNOWN, WRONG, UNSURE = "right", "the rules can't tell", "wrong", "not sure"
SURE = 0.05                        # old against new: a gap only counts if luck would make it less than 1 time in 20
STRICT = 0.01                      # the switches: there are 5 of them, so luck gets 5 tries. That's why it's 1 in 100 here
FEW = 30                           # fewer questions than this can't decide anything
TOGETHER = "everything that helped"
BETTER, WORSE, MIXED, LUCK = "better", "worse", "mixed", "could be luck"


def mark(case, shown):
    """The first line she showed: right, wrong, or can the rules not tell?"""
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
    judged: bool = False                                     # were the lines the rules can't judge read by someone?

    def right(self, name, cases=None):
        return sum(count(cases or self.cases, self.results[name], RIGHT))

    def main(self):
        """The new engine against old Winter, or None."""
        return against(self.cases, self.results[OLD], self.results[NEW], SURE) if {OLD, NEW} <= set(self.results) else None

    def switch(self, name):
        """One changed thing against the new engine as I built it."""
        return against(self.cases, self.results[NEW], self.results[name], STRICT)

    def points_gap(self):
        return against(self.pool, self.points["guess"], self.points["learned"], SURE) if self.points else None

    def points_help(self):
        """Better on questions they never saw, not worse on the lines you marked yourself, and not worse with Qwen on top."""
        gap = self.points_gap()
        if gap is None or gap.says != BETTER or not self.learned:
            return False
        fine = not self.marks or not self.marks[0][1] or self.marks[1][0] >= self.marks[0][0]
        return fine and (LEARNED not in self.results or self.switch(LEARNED).says != WORSE)

    def helped(self):
        """The switches that earned their place. The 3 rounds aren't one of them: looping is your rule, only you can turn that off."""
        if len(self.cases) < FEW or NEW not in self.results:
            return []
        return [k for k in (VOTES, STASIS) if k in self.results and self.switch(k).says == BETTER] + [LEARNED] * self.points_help()

    def switches(self, on):
        return Settings(votes=3 if VOTES in on else 1, stasis=STASIS in on, learned=self.learned if LEARNED in on else ())

    def decide(self):
        """(what's switched on from now, the names of what helped, the version whose bars count)"""
        on = self.helped()
        if len(on) > 1:                                      # did they also help together? Else only the best one
            best = max(on, key=lambda k: self.right(k) if k in self.results else 0)
            on = on if TOGETHER in self.results and self.right(TOGETHER) >= self.right(best) else [best]
        main = self.main()
        if main and main.says == WORSE:
            on = []
        used = TOGETHER if len(on) > 1 else on[0] if on and on[0] in self.results else NEW
        return self.switches(on), on, used


# ---------------------------------------------------------------- in plain words
def blocks(level):
    return "█" * round(level * 20) + "░" * (20 - round(level * 20))


def ordered(results):
    first = [k for k in (OLD, NEW, ONE_ROUND, VOTES, STASIS, LEARNED, TOGETHER, NO_QWEN) if k in results]
    return first + [k for k in results if k not in first]


def table(o, paint=blocks):
    """Only counts. What they mean is said in words, under it."""
    n = len(o.cases)
    out = [f"{f'{n} questions':25}{'RIGHT':>5} {'':20}" + ("" if o.judged else "can't tell".rjust(12)) + f"{'wrong':>8}{'not sure':>10}{'asks Qwen':>11}"]
    for name in ordered(o.results):
        got = o.results[name]
        r, u, w, s = (sum(count(o.cases, got, k)) for k in (RIGHT, UNKNOWN, WRONG, UNSURE))
        asked = sum(got[c.q].asked for c in o.cases) / max(1, n)
        out.append(f"{name if name in (NEW, OLD) else '  ' + name:25}{r:>5} {paint(r / max(1, n))}" + ("" if o.judged else f"{u:>12}") + f"{w:>8}{s:>10}{asked:>10.1f}x")
    return out


def kinds(o):
    """The same score, split by the kind of question. Only for the two that matter most."""
    found = [k for k in make.SHARE if any(c.kind == k for c in o.cases)]
    out = [f"{'':25}" + "".join(f"{k:>16}" for k in found)]
    for name in (OLD, NEW):
        if name in o.results:
            mine = {k: [c for c in o.cases if c.kind == k] for k in found}
            out.append(f"{name:25}" + "".join(f"{f'{o.right(name, mine[k])} of {len(mine[k])}':>16}" for k in found))
    return out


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
    if not {OLD, NEW} <= set(o.results):
        return out
    old, new = count(o.cases, o.results[OLD], RIGHT), count(o.cases, o.results[NEW], RIGHT)
    for title, want in (("Only the new engine was right", (False, True)), ("Only old Winter was right", (True, False))):
        found = [c for c, a, b in zip(o.cases, old, new) if (a, b) == want]
        if found:
            out.append(f"{title} ({len(found)}):")
            for c in found[:most]:
                out += [f"   {c.q}", f"      new  {answer(o, c, NEW)}", f"      old  {answer(o, c, OLD)}"]
    return out


def everything(o):
    """Every question with both answers, for results/answers.txt"""
    out = ["✓ right   ? the rules can't tell   ✗ wrong   – not sure", ""]
    for c in o.cases:
        out.append(f"{c.q}   ({c.kind})")
        out += [f"   {name:22} {answer(o, c, name)}" for name in (OLD, NEW) if name in o.results]
        out += ["   " + (f'a right answer: "{line(o, min(c.right))}"' if c.right else "the right answer: not sure"), ""]
    return out


def meaning(o):
    """What that means for you: what's real, what isn't broken, what isn't proven. Only what the numbers say."""
    real, fine, unproven, gap = [], [], [], o.main()
    if gap:
        (old, new, p), (old_wrong, new_wrong, p2) = gap.right, gap.wrong
        how = f"{new} right answers only the new one had, {old} only the old one."
        wrong = f" Wrong ones: {new_wrong} only the new one, {old_wrong} only the old one." if new_wrong or old_wrong else ""
        chance = f" If they were equally good, luck would make a gap like that {one_in(min(p, p2))}."
        if len(o.cases) < FEW:
            unproven.append(f"New engine or old Winter? {len(o.cases)} questions can't decide that. ({how})")
        elif gap.says == BETTER:
            real.append(f"The new engine beats old Winter. {how}{wrong}{chance}")
        elif gap.says == WORSE:
            real.append(f"Old Winter beats the new engine. {how}{wrong}{chance} So use python main.py for now. I didn't switch anything on.")
        elif gap.says == MIXED:
            real.append(f"It's mixed: one has more right answers, the other fewer wrong ones. {how}{wrong}")
        else:
            unproven.append(f"New engine or old Winter? {how}{wrong} A gap like that can be luck.")
        quiet = [c for c in o.cases if c.kind == make.NEVER]
        if quiet:
            fine.append(f"Being honest: asked about {len(quiet)} things you never talked about, she said \"not sure\" {o.right(NEW, quiet)} times (old Winter: {o.right(OLD, quiet)}).")
    lucky = " That can be luck."
    for name in ordered(o.results):
        if name in (OLD, NEW, LEARNED, TOGETHER) or NEW not in o.results:
            continue
        g = o.switch(name)
        if name == NO_QWEN:
            where = {WORSE: "Qwen helps.", BETTER: "Qwen makes it worse.", MIXED: "Qwen helps with some and hurts with others."}.get(g.says)
            (real if where else unproven).append(f"{where or 'That Qwen helps.'} Without him: {g.more}." + ("" if where else lucky))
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
    if o.points:
        g, total = o.points_gap(), lambda k, what: sum(count(o.pool, o.points[k], what))
        text = (f"Learned points{'' if g.says == LUCK else ', ' + ('mixed' if g.says == MIXED else 'clearly ' + g.says)}: on {len(o.pool)} questions they never saw, "
                f"{total('learned', RIGHT)} right instead of {total('guess', RIGHT)}, and {total('learned', WRONG)} wrong instead of {total('guess', WRONG)} (without Qwen).")
        if o.marks and o.marks[0][1]:
            text += f" On the lines you marked yourself: {o.marks[1][0]:g} of {o.marks[0][1]} pairs in the right order, with my guesses {o.marks[0][0]:g}."
        (unproven if g.says == LUCK else real).append(text + (lucky if g.says == LUCK else ""))
    elif NEW in o.results:
        unproven.append("Learned points: there were too few clear lines to learn from.")
    if o.broke:
        fine.append(f"⚠️  The loop broke {len(o.broke)} way(s), and Winter's own way answered then: {'; '.join(sorted(o.broke))}. Paste this to Claude.")
    out = []
    for title, lines in (("✅ Real", real), ("👌 Not broken", fine), ("🟡 Not proven", unproven)):
        out += [title] + [y for x in lines for y in wrap(x, 100, initial_indent="   - ", subsequent_indent="     ")] if lines else []
    return out


def report(o, paint=blocks):
    out = [""]
    if o.stopped:
        out += [f"⏸️  Not finished: {o.stopped}. What's done is saved, so run it again to go on.", ""]
    if NEW not in o.results and OLD not in o.results:
        return out[:-1]
    out += table(o, paint) + [""] + kinds(o) + [""] + examples(o) + [""]
    meant = lambda cases, got: "   " + "    ".join(f"{a}-{b}: right {ok} of {k}" for a, b, ok, k in bars(cases, got) if k)
    if NEW in o.results:
        out += ["How often she was right, by how full the best bar was:", meant(o.cases, o.results[NEW])]
    if o.points and o.learned:
        from R4_learn import explain
        out += ["The same with the learned points, without Qwen:", meant(o.pool, o.points["learned"]), ""]
        out += ["What each piece of evidence is worth, in points on the bar:", f"   {'':30}{'first guess':>12}{'learned':>10}"]
        out += [f"   {name:30}{was:>+12.1f}{now:>+10.1f}" for name, was, now in explain(o.learned)]
    return out + ["", "What that means for you"] + meaning(o)
