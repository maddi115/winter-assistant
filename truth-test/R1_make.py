"""R1 - makes questions with known right answers, from your own messages. Rules only, no AI, and nothing for you to label.

  how you feel   "what do you think about soda?"      right = the lines where you clearly say you like it or not
  what you did   "what did you buy?"                  right = the lines that say it: "i bought ..."
  in a month     "what did you buy in july 2025?"     right = the same, but only from that month
  yes or no      "do you like soda?"                  right = a line that says what you said last: yes or no
  never said     "what do you think about opera?"     right = she says she's not sure, because you never said a word about it

The rules only know the very clear lines. "just had some tacos" is a fine answer to "what did you eat?", but no rule sees that.
So every other line that could still be an answer is "the rules can't tell", never "wrong". Wrong is only what's surely wrong:
another month, a line that doesn't even mention it, or any answer about something you never talked about.
"""
import hashlib
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from functools import lru_cache

import words
from retrieval.gradient import STOP_WORDS, stem
from transport.packer import LONG
from transport.verdict import ADVERBS, NEGATORS

FEEL, DID, MONTH, NEVER, YESNO = "how you feel", "what you did", "in a month", "never said", "yes or no"
KINDS = (FEEL, DID, MONTH, YESNO, NEVER)       # in the order of the table


@dataclass(frozen=True)
class Case:
    q: str
    kind: str
    group: str                                   # questions about the same thing stay together: to learn from, or to check with
    right: frozenset                             # the rows (places in your messages) that clearly answer it
    maybe: frozenset = frozenset()               # the rows that could still answer it, the rules can't tell. None = any other row


# ---------------------------------------------------------------- how you feel about something
LIKE, HATE = set("like love luv enjoy adore liked loved enjoyed".split()), set("hate dislike despise hated disliked".split())
GOOD = set("awesome amazing delicious great good perfect fire dope bomb yummy beautiful cool fun underrated".split())
BAD = set("gross nasty disgusting trash garbage overrated bad terrible horrible awful boring annoying mid lame".split())
IS, ISNT = set("is are was were r tastes taste tasted".split()), set("aint isnt arent wasnt werent".split())
SMALL = set("a an the my this these those that some all our more any both every another".split())       # may stand before the thing
THIS = set("this that these those".split())
DOING = set("eat eating ate drink drinking play playing watch watching wear wearing cook cooking make making read reading smoke smoking ride riding "
            "drive driving use using listen listening go going do doing have having buy buying get getting try trying".split())
STOPS = set("""i u you he she they we it im ive id ill youre hes shes theyre me him them us myself when how if because cuz bc but what who which where why
 people ppl everyone everybody someone somebody ur your yours his her their be been am does did dont have has had so then while than or not no can could would
 will should in on at with of from for by about being is are was were and""".split())
VERY = ADVERBS | set("very super pretty hella too such a an the all one of my".split())
THEIRS = set("your ur his her their yo theyre".split())
NOT_THE_END = set("shit stuff ass one ones thing things people ppl guy guys girl girls man woman women place dude".split())     # "sugared shit"
PARTICLES = set("up out off down over".split())                                                         # "waking up"
AFTER_ING = set("in at on with by from for without and but so when because cuz while especially everyday every alot a now more too lol rn fr tbh ngl "
                "bro dude man though tho".split())                                                      # "i love meeting" goes on: "new people"
NOT_A_THING = set("our tho yall hella ones self selves none else most least".split())
OWNER = "\x01"                                                                                          # stands for 's, so "my moms car" isn't "car"


@lru_cache(maxsize=None)
def parts(text):
    """One sentence at a time, small letters, without @names and #tags."""
    t = re.sub(r"@\w+|#\w+|https?://\S+", " | ", text.lower().replace("\u2019", "'"))
    t = re.sub(r"\b(it|that|there|here|what|he|she|let|how|who|where)'s\b", r"\1s", t)
    t = re.sub(r"(\w)'s\b", rf"\g<1> {OWNER} ", t).replace("'", "")
    return [re.findall(rf"[a-z0-9]+|{OWNER}", p) for p in re.split(rf"[^\w\s{OWNER}]+|\n", t) if p.strip()]


def ends(toks, k):
    """Is this the last word of the thing? In "i love ice cream" it's cream, not ice."""
    if k + 1 >= len(toks):
        return True
    n = toks[k + 1]
    if toks[k].endswith("ing") and len(toks[k]) > 5:
        return n in AFTER_ING
    return n in STOP_WORDS | words.CHATTY | STOPS | SMALL and n not in IS | ISNT | PARTICLES | NOT_THE_END


def feeling(text, term):
    """(+1 you like it, -1 you don't, 0 not clear; does it only point at one that was there: "this song"?)"""
    out, pointing = 0, True
    if text.strip().endswith("?"):
        return 0, False

    def say(sign, before):
        nonlocal out, pointing
        out += sign
        pointing = pointing and bool(THIS & set(before[-3:]))

    for toks in parts(text):
        st = [stem(t) for t in toks]
        if term not in st:
            continue
        for i, t in enumerate(toks):                         # i (really) love (eating) burritos
            if t not in LIKE | HATE:
                continue
            j = i - 1
            while j >= 0 and toks[j] in ADVERBS | NEGATORS:
                j -= 1
            if j < 0 or toks[j] not in ("i", "we") or (j and toks[j - 1] in ("if", "when", "says", "said", "think")):
                continue
            unknown = 0
            for k in range(i + 1, min(len(toks), i + 7)):
                w = toks[k]
                if st[k] == term and w not in DOING and ends(toks, k):
                    if toks[k - 1] not in ("to", OWNER):
                        no = any(x in NEGATORS for x in toks[j:i])
                        say((-1 if no else 1) if t in LIKE else (0 if no else -1), toks[i + 1:k])
                    break
                if w == "to" and k + 1 < len(toks) and (toks[k + 1] in DOING or toks[k - 1] in ("going", "go", "listening", "listen")):
                    continue
                if w in SMALL | DOING | ADVERBS:
                    continue
                unknown += 1
                if w in STOPS | {"to", OWNER} or unknown > 2:
                    break
        for k, t in enumerate(st):                           # soda is gross, soda sucks, not a fan of soda, ew soda
            if t != term or (k and toks[k - 1] in THEIRS | {OWNER}) or (k > 1 and toks[k - 2] in THEIRS):
                continue
            n, before = k + 1, toks[max(0, k - 6):k]
            if n + 1 < len(toks) and toks[n] in ("at", "from", "in"):
                n += 2
            if n < len(toks) and toks[n] in ("sucks", "suck", "sucked", "rocks", "slaps"):
                say(1 if toks[n] in ("rocks", "slaps") else -1, before)
            elif n < len(toks) and toks[n] in IS | ISNT:
                no, m = toks[n] in ISNT, n + 1
                while m < len(toks) and toks[m] in VERY | NEGATORS:
                    no |= toks[m] in NEGATORS
                    m += 1
                if m < len(toks) and toks[m] in GOOD | BAD and ends(toks, m):
                    say((1 if toks[m] in GOOD else -1) * (-1 if no else 1), before)
                elif m < len(toks) and re.fullmatch(r"fav(e|orite|ourite)?", toks[m]) and "my" in toks[n:m]:
                    say(-1 if no else 1, before)
            if not ends(toks, k):
                continue
            lead = " ".join(before)
            if re.search(r"\bnot (really )?(a )?(big |huge )?fan of( the)?$|\bi cant stand( the)?$|\bim (\w+ )?(sick|tired) of( the| this)?$", lead):
                say(-1, before)
            elif re.search(r"\bim (\w+ )?(a )?(big |huge )?fan of( the)?$|\bim (\w+ )?(addicted to|obsessed with)( the| this)?$", lead):
                say(1, before)
            if k == 1 and re.fullmatch(r"e+w+|yuck|yucky", toks[0]):
                say(-1, before)
    return (out > 0) - (out < 0), pointing


ASK = ("what do you think about {}?", "how do you feel about {}?", "what's your opinion on {}?")


def number(text):
    """The same number for the same words, on every computer."""
    return int(hashlib.sha1(text.encode()).hexdigest()[:12], 16)


def ask(thing):
    return ASK[number(thing) % len(ASK)].format(thing)


def around(term, rows, texts):
    """Every place this word is used: [(the word as typed, the word before it, the two before)]"""
    out = []
    for r in rows:
        for toks in parts(texts[r]):
            out += [(t, toks[k - 1] if k else "", toks[max(0, k - 2):k]) for k, t in enumerate(toks) if stem(t) == term]
    return out


def feelings(texts, people=(), least_other=1):
    """The questions about how you feel."""
    right, mention, only_this = defaultdict(set), defaultdict(set), defaultdict(lambda: True)
    for r, text in enumerate(texts):
        clear = len(text.split()) <= LONG
        for w in set(words.topics(text)):
            mention[w].add(r)
            sign, pointing = feeling(text, w) if clear else (0, False)
            if sign:
                right[w].add(r)
                only_this[w] &= pointing
    out, too_general = [], max(40, len(texts) * 0.03)
    for w, rows in sorted(right.items()):
        others = mention[w] - rows
        if w in people or w in NOT_A_THING or only_this[w] or len(others) < least_other or len(mention[w]) > too_general:
            continue
        used, clearly = around(w, mention[w], texts), around(w, rows, texts)
        thing = Counter(t for t, *_ in clearly).most_common(1)[0][0]
        before, times = Counter(b for _, b, _ in used).most_common(1)[0]
        if times >= max(2, len(used) / 2) and before.isalpha() and before not in STOP_WORDS | words.CHATTY | STOPS | SMALL | DOING | ADVERBS | LIKE | HATE:
            thing = f"{before} {thing}"                      # cream -> ice cream
        most = lambda *w: sum(bool(set(w) & set(two)) for _, _, two in clearly) * 2 > len(clearly)
        out.append(Case(ask(f"your {thing}" if most("my", "our") else f"the {thing}" if most("the") else thing), FEEL, w, frozenset(rows), frozenset(others)))
    return out


def yes_or_no(texts, days, cases):
    """"do you like soda?", about the same things. Right = a line that says what you said last. If you hated it later, an old "i love it" is wrong."""
    out = []
    for c in cases:
        if c.kind != FEEL or c.maybe is None:
            continue
        thing = next((m[1] for a in ASK if (m := re.fullmatch(re.escape(a).replace(r"\{\}", "(.+)"), c.q))), "")
        signs = {r: feeling(texts[r], c.group)[0] for r in c.right}
        last = signs[max(c.right, key=lambda r: (days[r], r))]
        out.append(Case(f"do you like {thing}?", YESNO, c.group, frozenset(r for r, s in signs.items() if s == last), c.maybe))
    return out


FAVORITE = r"fav(?:e|orite|ourite)?s?"
FIRST_WAY = re.compile(rf"\bmy {FAVORITE} (?:\w+ )?(\w+) (?:is|was|are|has to be|would be|gotta be) \w+")          # my favorite game is ...
OTHER_WAY = re.compile(rf"\w+ (?:is|are|was|were) my {FAVORITE} (?:\w+ )?(\w+)$")                                 # ... is my favorite game


def favorites(texts):
    right = defaultdict(set)
    for r, text in enumerate(texts):
        if text.strip().endswith("?") or len(text.split()) > LONG:
            continue
        for toks in parts(text):
            m = FIRST_WAY.search(" ".join(toks)) or OTHER_WAY.search(" ".join(toks))
            if m and m.group(1) not in STOPS | SMALL | STOP_WORDS | NOT_THE_END | {"part", "time"}:
                right[stem(m.group(1))].add(r)
    return [Case(f"what's your favorite {w}?", FEEL, w, frozenset(rows), None) for w, rows in sorted(right.items())]


# ---------------------------------------------------------------- what you did
START = (r"^(?:(?:and|but|so|cuz|because|yeah|yea|yes|lol|bro|omg|damn|no|nah|well|oh|ok|okay|like|also|then|today|yesterday|last night|this morning|earlier|"
         r"tbh|ngl|fr|honestly|god|gosh|man|dude) )*")
ADV = (r"(?:(?:just|also|finally|really|actually|only|even|recently|literally|already|once|always|usually|sometimes|kinda|lowkey|still|fucking|fuckin|legit|"
       r"honestly|accidentally|almost) )*")
I, IM = START + "i " + ADV, START + "(?:im|i am|i was|ive been) " + ADV
X = r"(?!(?:it|that|this|them|u|you|him|her|to|up|out|off|down|for|a lot|so much|too much|one|some|the same|enough|and|but|when|if|because|cuz|ur|your)\b)\w+"
# (question, the same question about a month or "", what a right line looks like)
DO = [
    ("what did you buy?", "what did you buy", [I + rf"(?:bought|ordered) (?:myself |me )?{X}"]),
    ("where did you go?", "where did you go", [I + r"went (?:to|out to eat|out to the) (?!(?:sleep|bed|the bathroom|work out|check|see|get|do)\b)\w+"]),
    ("what did you eat?", "what did you eat", [I + rf"ate {X}", I + r"had (?:\w+ ){1,5}for (?:breakfast|lunch|dinner)", IM + rf"eating {X}"]),
    ("what did you watch?", "what did you watch", [I + rf"(?:watched|finished watching) {X}", IM + rf"watching (?!from\b){X}"]),
    ("what do you play?", "what did you play", [I + rf"(?:play|played|used to play) (?!(?:with|around|in|on)\b){X}", IM + rf"playing {X}"]),
    ("what do you drink?", "what did you drink", [I + rf"(?:drink|drank) {X}", IM + rf"drinking {X}"]),
    ("what do you miss?", "", [I + rf"miss(?:ed)? {X}"]),
    ("what are you scared of?", "", [IM + r"(?:so |really |kinda )?(?:scared|afraid|terrified) of \w+", I + r"(?:have an? |got an? )?fear of \w+"]),
    ("what are you tired of?", "", [IM + rf"(?:so |really |getting |just )*(?:tired|sick) (?:and tired )?of {X}"]),
    ("what did you learn?", "", [I + r"learn(?:ed|t) (?!(?:it|that)$)\w+"]),
    ("what do you cook?", "what did you cook", [I + rf"(?:cooked|baked|grilled|cook|fried) {X}", IM + rf"(?:cooking|baking|making) (?:\w+ )?(?:food|dinner|lunch|breakfast)",
                                                 IM + rf"(?:cooking|baking) {X}"]),
    ("what did you lose?", "", [I + rf"lost (?!(?:my mind|track|count)\b){X}"]),
    ("what did you find?", "", [I + rf"found {X}"]),
    ("what did you forget?", "", [I + r"forgot (?:to |my |the |about |how )\w+"]),
    ("what did you break?", "", [I + rf"broke {X}"]),
    ("what do you wear?", "", [I + rf"(?:wear|wore) {X}", IM + rf"wearing {X}"]),
    ("what do you listen to?", "", [I + rf"listen(?:ed)? to {X}", IM + rf"listening to {X}"]),
    ("what are you excited for?", "", [IM + rf"(?:so |really |very )?excited (?:for|about|to) {X}"]),
    ("what are you working on?", "what did you work on", [IM + rf"(?:still )?working on {X}"]),
    ("what do you want to buy?", "", [I + rf"(?:want|wanna|need)(?: to)? buy {X}"]),
    ("what did you dream about?", "", [I + r"(?:had an? (?:\w+ )?dream|dreamt|dreamed) \w+"]),
    ("who did you meet?", "", [I + rf"met {X}"]),
    ("what do you use?", "", [I + rf"use {X}", IM + rf"using {X}"]),
    ("what do you drive?", "", [I + r"drive (?:an?|my|the) \w+", IM + r"driving (?:an?|my|the) \w+"]),
    ("what do you wish?", "", [I + r"wish (?:i|we|my|there) \w+"]),
    ("what do you need?", "", [I + r"need (?:an?|some|my|more|new|to) \w+"]),
    ("what did you make?", "", [I + r"made (?:an?|some|my) \w+"]),
    ("what do you hate?", "", [I + rf"hate {X}"]),
    ("what do you love?", "", [I + rf"love {X}"]),
    ("what do you want?", "", [I + r"want (?:an?|some|my|more|new) \w+"]),
    ("what are you craving?", "", [IM + rf"craving {X}", I + rf"(?:crave|have a craving for) {X}"]),
    ("what did you try?", "", [I + rf"tried {X}"]),
    ("what did you see?", "what did you see", [I + r"saw (?:an?|the|my|some|this|these|two|\d+) \w+"]),
    ("what did you win?", "", [I + rf"won {X}"]),
    ("what did you start?", "", [I + r"started \w+ing\b", I + r"started (?:an?|my|the) \w+"]),
    ("what did you stop doing?", "", [I + r"(?:stopped|quit) \w+ing\b"]),
    ("what did you finish?", "", [I + rf"finished {X}"]),
    ("what did you use to do?", "", [I + r"used to (?!be\b)\w+ \w+"]),
    ("what do you remember?", "", [I + rf"remember {X}"]),
    ("what are you waiting for?", "", [IM + rf"(?:still )?waiting (?:for|on) {X}"]),
    ("what are you looking for?", "", [IM + rf"(?:still )?looking for {X}"]),
    ("when did you wake up?", "", [I + r"woke up (?:at|around|like at)? ?\d", I + r"woke up (?:early|late|\w+ (?:minutes|hours?|mins) ago)"]),
    ("how did you sleep?", "", [I + r"slept (?:for |like |only |all |good|bad|so |well|great|terribl|in |\d)"]),
    ("what are you proud of?", "", [IM + rf"(?:so |really |very )?proud of {X}"]),
    ("what do you prefer?", "", [I + rf"prefer {X}"]),
    ("what did you download?", "", [I + rf"(?:downloaded|installed) {X}"]),
    ("what do you hope?", "", [I + r"hope (?:i|we|my|the|it) \w+"]),
]
DO = [(q, month, [re.compile(p) for p in ps]) for q, month, ps in DO]
MONTHS = "january february march april may june july august september october november december".split()


def does(text, patterns):
    if text.strip().endswith("?") or len(text.split()) > LONG:
        return False
    return any(p.search(" ".join(t for t in toks if t != OWNER)) for toks in parts(text) for p in patterns)


def doings(texts, days, most_months=3):
    """The questions about what you did, and the same ones about a single month. days = "2025-07-11" for every message"""
    out = []
    for q, then, patterns in DO:
        rows = {r for r, text in enumerate(texts) if does(text, patterns)}
        if not rows:
            continue
        out.append(Case(q, DID, q, frozenset(rows), None))
        if not then:
            continue
        by = defaultdict(set)
        for r in rows:
            by[days[r][:7]].add(r)
        by.pop("", None)
        if len(by) < 2:                                      # nothing from another month, so the month wouldn't matter
            continue
        for month in sorted(by, key=lambda m: number(q + m))[:most_months]:
            name = f"{MONTHS[int(month[5:7]) - 1]} {month[:4]}"
            out.append(Case(f"{then} in {name}?", MONTH, q, frozenset(by[month]), frozenset(r for r in range(len(texts)) if days[r][:7] == month and r not in rows)))
    return out


# ---------------------------------------------------------------- things you never talked about
THINGS = """opera golf submarines origami saxophones penguins knitting volcanoes cricket ballet accordions telescopes beekeeping sculptures fencing lighthouses
 archery violins gardening pottery dinosaurs circuses magnets fossils windmills helicopters caterpillars waterfalls marathons orchestras puppets igloos glaciers
 ferries hammocks compasses typewriters chandeliers parachutes hedgehogs flamingos octopuses squirrels peacocks kangaroos koalas dolphins walruses otters
 asparagus artichokes cauliflower radishes eggplants turnips pomegranates licorice marzipan gingerbread croissants dumplings oysters caviar truffles
 umbrellas raincoats scarves mittens slippers suspenders tuxedos corsets bowling croquet badminton lacrosse rowing sailing surfing skydiving bungee
 crossword puzzles dominoes backgammon calligraphy embroidery taxidermy astrology numerology hieroglyphs""".split()


def never(texts):
    """You never said a word about these, so the only right answer is "not sure"."""
    everything = " ".join(texts).lower()
    return [Case(ask(x), NEVER, x, frozenset()) for x in THINGS if stem(x)[:max(4, len(stem(x)) - 2)] not in everything]


# ---------------------------------------------------------------- all of them
def make(rows, people=(), fits=lambda q: True):
    """Every question that can be made. rows = Winter's messages. fits(q) = does this question really go to her search?"""
    texts, days = [r["text"] for r in rows], [(r.get("ts") or r.get("date") or "")[:10] for r in rows]
    out, seen, felt = [], set(), feelings(texts, set(people))
    for c in favorites(texts) + felt + doings(texts, days) + never(texts) + yes_or_no(texts, days, felt):
        if c.q not in seen and fits(c.q):
            seen.add(c.q)
            out.append(c)
    return out


SHARE = {FEEL: 0.5, DID: 0.12, MONTH: 0.2, NEVER: 0.18}
MORE = 0.25                                      # yes / no questions come on top: 25 with 100 others


def side(case):
    """0 or 1. The points are learned on one side and checked on the other, then the other way around. The same thing is never on both."""
    return number("side " + case.group) % 2


def choose(cases, most):
    """At most this many, mixed, and always the same ones, and then the yes / no questions. "Never said" is never more than its share."""
    by = defaultdict(list)
    for c in sorted(cases, key=lambda c: number(c.q)):
        by[c.kind].append(c)
    real = [c for kind in (FEEL, DID, MONTH) for c in by[kind][:round(most * SHARE[kind])]]
    room = round(most * (1 - SHARE[NEVER])) - len(real)
    real += [c for kind in (FEEL, MONTH, DID) for c in by[kind] if c not in real][:max(0, room)]
    out = real + by[NEVER][:round(len(real) * SHARE[NEVER] / (1 - SHARE[NEVER]))]
    return sorted(out + by[YESNO][:round(most * MORE)], key=lambda c: number(c.q))
