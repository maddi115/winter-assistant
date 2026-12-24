"""Step 4: Winter's answer or the brain's? Rules only, so the reason can always be shown.

Winter comes first. The brain only takes over when it's clearly better.
"""
from test_stack.joined.checks import ANSWERS

CLEARLY = 0.15             # how much better the brain's match has to be
ENOUGH = 0.3               # the least the brain needs when Winter has nothing

WINTER, BRAIN, NOTHING = "Winter", "the brain", "nothing"


def compare(winter, brain, yes_no=False, winter_said=True):
    """(who, why). winter and brain are lists of checked Results, best first. winter_said = she didn't say idk."""
    w, b = [r for r in winter if r.ok], [r for r in brain if r.ok]
    best_b = b[0].match if b and b[0].match is not None else None
    if winter_said and w:
        if yes_no:
            return WINTER, "yes / no answers use her own rules"
        if b and any(r.row == b[0].row for r in w):
            return WINTER, "they agree"
        known = [r.match for r in w if r.match is not None]
        if best_b is None or not known:
            return WINTER, "the brain has nothing better"
        if best_b >= max(known) + CLEARLY:
            return BRAIN, f"it answers better ({best_b:.2f} against {max(known):.2f})"
        return WINTER, "the brain isn't clearly better"
    need = ANSWERS if yes_no else ENOUGH
    if best_b is not None and best_b >= need:
        failed = sorted({f for r in winter for f in r.failed}) if winter_said else []
        return BRAIN, "Winter's didn't pass: " + ", ".join(failed) if failed else "Winter didn't know"
    if winter_said and not yes_no and any(r.honest for r in winter):
        return WINTER, "not sure it fits, but nobody found better"      # her own 3 votes picked it
    return NOTHING, "nothing passed the checks" if winter_said and winter else "neither one knew"
