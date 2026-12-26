"""L2 - picking your best lines without internet, and counting words. Online, MiniMax reads the whole notes instead (L0).

Code sorts first, then Qwen picks numbers. Nobody rewrites your line.
"""
import math
import re
from collections import Counter, defaultdict
from functools import lru_cache

from retrieval.gradient import content_terms
from words import CHATTY

AT_ONCE, MOST = 8, 96                                         # lines in one question, and lines in one run
SAYS = re.compile(r"\b(?:want|need|should|must|have to|gotta|plan|idea|because|cause|learned|realiz|problem|never|always|instead|decided|better|works?|worked|"
                  r"charge|cost|pay|price|sell|buy|build|people|if|when|goal|first|next)\b|\$ ?\d|\d+ ?%", re.I)
ASK = ("You help someone learn from his own notes. Pick the lines that say something specific he wants, decided, learned, noticed or plans.\n"
       "Leave out lines that anyone could have written, bits of a list without meaning, and lines you can't understand on their own.\n"
       'Reply ONLY as JSON with the numbers of the lines: {"pick": [1, 4]}. None is fine: {"pick": []}')
PICK = {"type": "object", "properties": {"pick": {"type": "array", "items": {"type": "integer"}}}, "required": ["pick"]}


@lru_cache(300_000)
def terms(text):
    """The words that say what it's about."""
    return tuple(w for w in content_terms(text) if w not in CHATTY and not w.isdigit())


def value(line, common):
    """How much a line could teach, by counting only. common[word] = in how many files it is."""
    n, words = len(line.text.split()), terms(line.text)
    back = sum(min(3, common[w] - 1) for w in words if common[w] > 1)          # something you came back to in another file
    return min(3, len(words) / 2) + min(4, back / 2) + 1.5 * bool(SAYS.search(line.text)) + (1 if 6 <= n <= 40 else -1) - (2 if "?" in line.text and n < 6 else 0)


def candidates(lines, seen=(), most=MOST):
    """The best lines she hasn't looked at yet. Every file gets its turn, so one big file doesn't take all the places."""
    common, copies, by_file = Counter(), set(), defaultdict(list)
    for words in _by_file(lines).values():
        common.update(words)
    for x in lines:
        same = " ".join(sorted(set(terms(x.text))))
        if x.key in seen or not same or same in copies:       # the same line in two files is one line
            continue
        copies.add(same)
        by_file[x.file].append((-value(x, common), x.no, x))
    piles = [sorted(v, key=lambda t: t[:2]) for v in by_file.values()]
    piles.sort(key=lambda p: p[0][:2])
    out = []
    for turn in range(max(map(len, piles), default=0)):
        out += [p[turn][2] for p in piles if len(p) > turn]
        if len(out) >= most:
            break
    return out[:most]


def _by_file(lines):
    out = defaultdict(set)
    for x in lines:
        out[x.file] |= set(terms(x.text))
    return out


def rarity(lines):
    """{word: how special it is}. A word in every file says nothing."""
    files = _by_file(lines)
    df = Counter(w for ws in files.values() for w in ws)
    return {w: math.log(1 + len(files) / n) for w, n in df.items()}


def show(lines):
    return "\n".join(f"[{n}] {(x.head + ': ') if x.head and x.head.lower() not in x.text.lower() else ''}{x.text}" for n, x in enumerate(lines, 1))


def pick(lines, near, you, bank, tell=lambda x: None):
    """Without internet: Qwen picks, and code gives the second opinion. They disagree = a close call."""
    kept = []
    for s in range(0, len(lines), AT_ONCE):
        part = lines[s:s + AT_ONCE]
        tell(f"Qwen is picking your best lines · {min(s + AT_ONCE, len(lines))} of {len(lines)} · {len(kept)} kept")
        a = near.numbers([{"role": "system", "content": ASK}, {"role": "user", "content": show(part)}], PICK, "pick", len(part))
        for n, x in enumerate(part, 1):
            good = bool(SAYS.search(x.text)) and len(terms(x.text)) >= 3
            answer = you.about_line(x, (n in a) == good, "keep" if n in a else "drop")
            state = {"keep": "kept", "drop": "dropped", "skip": "skipped"}.get(answer) or ("kept" if n in a else "dropped")
            bank.keep(x, state, "you" if answer else "Qwen")
            if state == "kept":
                kept.append(x)
    return kept
