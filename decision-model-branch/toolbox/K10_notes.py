"""K10 - your notes: how many, what about, which ones are doubles, or every line about one thing. It never moves or changes a note."""
import re
from collections import Counter, defaultdict

import words
from retrieval.gradient import stem
from test_stack.brain.notes import sentences
from transport.classify import private_pattern
from transport.verdict import _tokens

ADDRESS, NEEDS = "K10", False
SAYS = "the user's own notes: how many, the topics, the doubles, or the lines about one thing"
MOST, TOPICS, SAME = 4, 8, 0.8     # lines on screen, topics on screen, and how much has to be the same for a double

ASK = re.compile(r"^(?:show |list |count |sort |organize |what are |how many |do i have )?(?:me )?(?:all )?(?:of )?(?:my |ur |your )?(?:duplicate |double )?notes(?: list| topics| do i have| do you have| are there)?$|"
                 r"\bwhat (?:are|r) (?:my|your|ur) notes (?:mostly )?about\b")
DOUBLE = re.compile(r"\b(?:doubles?|duplicates?|duplicate notes|same twice)\b")
ABOUT = re.compile(r"^(?:search|find|look|check)(?: in| through)?(?: my| your| ur| the)? notes (?:for|about|on) (.+)$|^notes (?:about|on|for|with) (.+)$")


def match(q, text, before):
    if "notes" in q.split() and DOUBLE.search(q):
        return "doubles"
    m = ABOUT.search(q)
    if m:
        return (m[1] or m[2]).strip()
    return "" if ASK.search(q) else None


def by_file(notes):
    files = defaultdict(list)
    for n in notes:
        files[n.path].append(n)
    return files


def names(files):
    """{path: its short name}. Two notes with the same name also show their folder."""
    twice = Counter(p.rsplit("/", 1)[-1] for p in files)
    return {p: p.rsplit("/", 1)[-1] if twice[p.rsplit("/", 1)[-1]] == 1 else "/".join(p.rsplit("/", 2)[-2:]) for p in files}


def doubles(files):
    """[(path, path, how much of the smaller one is also in the other)], from the same pieces."""
    has = {p: {" ".join(n.text.lower().split()) for n in ns} for p, ns in files.items()}
    where = defaultdict(set)
    for p, texts in has.items():
        for t in texts:
            where[t].add(p)
    shared = Counter((a, b) for ps in where.values() if len(ps) <= 20 for a in ps for b in ps if a < b)
    out = [(a, b, n / min(len(has[a]), len(has[b]))) for (a, b), n in shared.items()]
    return sorted((x for x in out if x[2] >= SAME), key=lambda x: (-x[2], x[0], x[1]))


def topics(files, private=()):
    """[(topic, [paths])], the ones that hold the most notes first. A word has to come up often in a note, and not be in most of them."""
    count = {p: Counter(w for n in ns for w in words.topics(f"{n.heading} {n.text}")) for p, ns in files.items()}
    spread = Counter(w for c in count.values() for w in c)
    hidden = private_pattern(list(private))
    group = defaultdict(list)
    for p, c in count.items():
        best = [w for w, n in c.items() if (n >= 2 or len(files) < 10) and 2 <= spread[w] <= max(2, len(files) // 2) and not (hidden and hidden.search(w))]
        for w in sorted(best, key=lambda w: (-c[w] / spread[w] ** 0.5, w))[:3]:
            group[w].append(p)
    return sorted(((w, sorted(ps)) for w, ps in group.items() if len(ps) >= 2), key=lambda x: (-len(x[1]), x[0]))


def run(kit, about):
    from toolbox.box import Out
    if not kit.notes:
        return Out(("I haven't read any of your notes yet. Run this once:", "  python test_stack/setup_brain.py --only-notes --notes PATH/to/your/notes"), source="")
    files = by_file(kit.notes)
    name = names(files)
    if DOUBLE.fullmatch(about.lower().strip()):
        found = doubles(files)
        lines = [f"{words.count(len(found), 'pair')} of notes with the same text:" if found else "No doubles. Every note is different."]
        lines += [f"  {name[a]}  =  {name[b]}   ({'the same' if how > 0.999 else f'{how:.0%} the same'})" for a, b, how in found[:10]]
        return Out(tuple(lines + (["I never move or delete a note, that's up to you."] if found else [])), source=f"your {words.count(len(files), 'note')}, compared")
    if about:
        want, hits = {stem(w) for w in _tokens(about)}, []
        for n in kit.notes:
            for said, above in sentences(n.text):
                have = {stem(w) for w in _tokens(f"{n.heading} {above} {said}")}
                if want and want <= have:
                    hits.append((not want <= {stem(w) for w in _tokens(said)}, n, said, above))
        if not hits:
            return Out((f'Nothing about "{about}" in your notes.',), source=f"your {words.count(len(files), 'note')}, searched")
        hits.sort(key=lambda x: x[0])
        lines = [f'"{about}": {words.count(len(hits), "line")} in {words.count(len({n.path for _, n, _, _ in hits}), "note")}']
        lines += [f'  {name[n.path]}  {f"{above}: " if above else ""}{said}' for _, n, said, above in hits[:MOST]]
        return Out(tuple(lines), tuple(dict.fromkeys((n.addr, n.text) for _, n, _, _ in hits[:MOST])), "your notes")
    out, found = [f"{words.count(len(files), 'note')}, {words.count(len(kit.notes), 'piece')}."], doubles(files)
    for w, ps in topics(files, kit.private)[:TOPICS]:
        out.append(f"  {words.as_typed(w, kit.notes)} ({len(ps)}): " + ", ".join(name[p] for p in ps[:4]) + (f" and {len(ps) - 4} more" if len(ps) > 4 else ""))
    if found:
        out.append(f"{words.count(len(found), 'pair')} with the same text. See them: k10 doubles")
    return Out(tuple(out + ["Look for something: k10 coffee"]), source="your notes, counted")
