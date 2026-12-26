"""W8 - is every sentence really from a line of yours, and is that line still in your file?"""
from L2_diamonds import terms
from W1_files import Line, still_there
from W5_writer import numbers_in, shape

MORE = ("Below are sentences, each with the lines it was made from. Pick the numbers of the sentences that say something the lines do NOT say: "
        "something added, a guess, or a wrong meaning.\n"
        'Reply ONLY as JSON: {"bad": [2]}. All fine: {"bad": []}')


def real(row):
    """The line number where this saved line is now, or 0 if you changed or removed it."""
    return still_there(Line(row["file"], row["no"], row["text"], row["head"], row["day"]))


def grounded(near, sentences, lines):
    """[(sentence, [numbers])] that stand on your lines. First by rules, then Qwen looks for things that were added."""
    fine = []
    for said, at in sentences:
        at = [n for n in dict.fromkeys(at) if n in lines]
        if said and at and set(terms(said)) & {w for n in at for w in terms(lines[n])}:
            fine.append((said, at))
    if not fine:
        return []
    shown = "\n".join(f"[{i}] {said}\n    from: " + " | ".join(lines[n] for n in at) for i, (said, at) in enumerate(fine, 1))
    bad = numbers_in(near.json([{"role": "system", "content": MORE}, {"role": "user", "content": shown}], shape(bad="ints")), "bad", len(fine))
    return [x for i, x in enumerate(fine, 1) if i not in bad]
