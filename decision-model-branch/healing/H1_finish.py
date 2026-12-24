"""H1 - finish a cut-off sentence. "The only yogurt i eat is" + the message you typed right after it: "greek yogurt 0% fat".

Rules only. It adds a second real message with its own number and address, it never makes one out of two.
"""
import re
from dataclasses import dataclass

from transport.packer import LONG, cosmetic
from transport.verdict import _tokens

SOON = 90                                  # seconds: later than this, it's probably a new thought

# a sentence can't stop at these words
OPEN = set("the a an my our and but because cuz bc im ive every than whose tryna theyre".split())
BE = set("is are was were am be".split())
# ...but these are whole: "yes it is", "that's how they are", "i wanna be", "it better be"
WHOLE_BE = set("it he she that this they you u ya yall we i there here what who how where when why which them these those everything everyone nobody nothing "
               "as dont do did wont can could would should will might must may to not gotta wanna gonna better always never still already so".split())
AFTER = {"like": set("feel feels felt its im is are thats hes shes theyre youre was were looks look sounds tastes smells be just".split()),
         "of": set("lots lot some most one bunch couple because instead full piece bottle cup kinds type types part front tired sick scared afraid "
                   "proud fan".split()),
         "from": set("im was am come came comes".split()),
         "to": set("went addicted similar compared next close".split()),
         "called": set("its is was are thing place game song movie show guy girl streamer channel band".split())}
ASKS = set("what whats how where wheres who whos when why which whatever however wherever whoever".split())      # "that's where im from" is whole
NOTHING = set("lol lmao lmfao omg yo yeah yea yes no nah wow bro bruh damn haha hahaha hahahaha ok okay hi hey hello same true fr gg w l ew nice".split())


def cut_off(text):
    """Does this sentence stop in the middle? Better to miss one than to finish a sentence that was already whole."""
    raw = text.strip()
    if not raw or not raw[-1].isalnum() or re.search(r"@\w+$", raw):
        return False                                         # ends with a dot, an emoji or a name
    toks = _tokens(raw)
    if len(toks) < 2:
        return False
    last, before = toks[-1], toks[-2]
    if last in OPEN:                                         # not "oh my", "the u s a" or a name like "~ A"
        return (before, last) not in (("oh", "my"), ("in", "im")) and not (last == "a" and (len(before) == 1 or not re.search(r"\w\s+a$", raw, re.I)))
    if last in BE:
        return before not in WHOLE_BE and not ASKS & set(toks[-6:-1])
    return last in AFTER and before in AFTER[last] and not ASKS & set(toks[:-1])


# "whenever i eat spicy noodles" - and then? A sentence that starts like this waits for its second part
WAITS = re.compile(r"^(?:and |but |so |cuz |like |lol |bro |honestly )*(?:whenever|every ?time|any ?time|each time|when|while|after|before|once|if) (?:i|im|my|we)\b(.*)$")
SECOND = set("i im ive ill id it its u you ur youre he hes she shes we they theyre them that thats this there theres then so just my dont lets no yes people everyone everybody".split())


def waits(text):
    """Is this only the first part of a sentence? One that already has its second part is whole: "when i was a kid i loved tacos"."""
    raw = text.strip()
    m = WAITS.match(" ".join(_tokens(raw)))
    if not m or not raw[-1].isalnum() or "," in raw:
        return False
    return len(m[1].split()) >= 2 and not SECOND & set(m[1].split())


@dataclass(frozen=True)
class Half:
    """The missing half of a cut-off sentence. It's always a real message of yours."""
    words: str
    where: str                             # "after" the line, or "before" it
    gap: int                               # seconds between them
    row: int = None                        # its place in Winter's messages. None = one word, and Winter doesn't keep those. Then it's only in the file
    file: str = ""
    line: int = 0


def names(text):
    return {n.lower() for n in re.findall(r"@(\w+)", text)}


def belongs(first, second):
    """Does the second message go on where the first one was cut off?"""
    return ((cut_off(first) or waits(first)) and bool(_tokens(second)) and not second.strip().endswith("?") and not names(second) - names(first)
            and _tokens(first) != _tokens(second) and max(len(first.split()), len(second.split())) <= LONG)     # of a very long one only a part is shown


def around(h, sources, row, step):
    """[(words, seconds between, file, line, row or None)] the messages next to this one, from the real file. If that can't be opened: from Winter's."""
    found = sources.beside(h.items[row]["addr"], step, SOON) if sources is not None and h.items[row]["addr"] else []
    if found:
        return [(w, gap, file, n, h.by_addr.get(addr) if addr else None) for w, gap, file, n, addr in found]
    store, here = h.store, getattr(h.store, "thread_pos", {}).get(row)
    if here is None:
        return []
    chat, out = store.channels[here[0]], []
    for k in range(here[1] + step, here[1] + step * 4, step):
        if not 0 <= k < len(chat) or abs(int(store.secs[chat[k]]) - int(store.secs[row])) > SOON:
            break
        out.append((store.rows[chat[k]]["text"], abs(int(store.secs[chat[k]]) - int(store.secs[row])), "", 0, chat[k]))
    return out


def partner(h, sources, row):
    """The Half that belongs to this line, or None. h = the hippocampus, sources = the real files."""
    text = h.items[row]["text"]
    real = lambda step: next((x for x in around(h, sources, row, step) if not set(_tokens(x[0])) <= NOTHING), None)     # "lol" in between doesn't count
    if cut_off(text) or waits(text):
        x = real(1)
        return Half(x[0], "after", x[1], x[4], x[2], x[3]) if x and belongs(text, x[0]) else None
    x = real(-1)
    return Half(x[0], "before", x[1], x[4], x[2], x[3]) if x and x[4] is not None and belongs(x[0], text) else None


def mend(h, sources, rows, ok=lambda words, row: True, most=2):
    """(the rows with their missing halves next to them, {row: the row it goes on from}, {row that was added: the row it belongs to},
    {row: the one-word Half that comes right after it}). ok says if a line may be shown at all: the wheel decides that."""
    out, goes_on, added, words = [], {}, {}, {}
    for row in rows:
        if row in out:
            continue
        p = partner(h, sources, row) if len(added) + len(words) < most else None
        if p is None or p.row in out or (p.row not in rows and not ok(p.words, p.row)):
            out.append(row)
        elif p.row is None:
            out.append(row)
            words[row] = p
        else:
            first, second = (row, p.row) if p.where == "after" else (p.row, row)
            out += [first, second]
            goes_on[second] = first
            if p.row not in rows:
                added[p.row] = row
    return out, goes_on, added, words


# ---------- Winter's own answers (yes / no) are already written, so there the missing half goes into the text ----------
def into(text, number, quote, half, paint=lambda x: x):
    """Puts the missing half right after (or before) quote [number]. A half with a row of its own gets its own number, and the ones
    behind it count up by one. None if the quote isn't there."""
    bump = lambda s, start: re.sub(r"\[([1-9])\]", lambda m: f"[{int(m.group(1)) + (int(m.group(1)) >= start)}]", s)
    body, *rest = text.split("\n", 1)
    real, extra = cosmetic(quote).rstrip("."), cosmetic(half.words).rstrip(".")
    mark = body.find(f" [{number}]")
    at = body.lower().rfind(real.lower(), 0, mark) if mark > 0 and real else -1
    if at < 0 or not extra:
        return None
    end, colored = at + len(real), paint("\0").split("\0")
    if len(colored) != 2 or body[end:mark].replace(colored[1], "", 1).strip(".") or (colored[0] and body[at - len(colored[0]):at] != colored[0]):
        return None                                          # something else stands between the quote and its number
    start, tail = at - len(colored[0]), body[mark + len(f" [{number}]"):]
    if half.row is None:
        return "\n".join([f"{body[:end]}{colored[1]} [{number}] {paint(small(extra))}{stop(tail)}{tail}", *rest])
    tail = bump(tail, number + 1)
    if half.where == "after":
        body = f"{body[:end]}{colored[1]} [{number}] {paint(small(extra))} [{number + 1}]{stop(tail)}{tail}"
    else:
        body = f"{body[:start]}{paint(extra)} [{number}] {colored[0]}{small(body[at:end])}{colored[1]} [{number + 1}]{stop(tail)}{tail}"
    return "\n".join([body, *(bump(r, number + (half.where == "after")) for r in rest)])


def small(text):
    """It goes on in the middle of a sentence, so no capital letter there ("I" stays "I")."""
    return text[0].lower() + text[1:] if text[1:2].islower() and text[:1].isupper() else text


def stop(tail):
    return "" if tail[:1] in (".", ",") else "."
