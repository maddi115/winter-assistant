"""S0 - what's the question in this message? Nobody types like a form.

  "so do you like soda or something lol"         ->  "do you like soda"
  "thoughts on soda"                             ->  "what do you think about soda"
  "fav drink"                                    ->  "what is your favorite drink"
  "what about tea", right after the first one    ->  "do you like tea"

Rules only, no AI. What you ask about stays in your own words. A message without a question in it stays exactly how it is.
What she read is in /details, and what you typed is what gets saved.
"""
import re

from retrieval.gradient import content_terms
from transport.classify import is_followup, norm
from words import topics

# what can stand in front of a question without changing it
OPENERS = set("so ok okay k kk alright aight well but and also then now wait hey hi hello heya hiya yo ayo sup oh ooh ah um umm uh uhh uhm hmm hm mm like lol lmao lmfao haha hahaha hehe omg wow woah damn dang "
              "bro bruh dude man girl sis fam buddy friend anyway anyways honestly actually seriously random question curious idk btw fr ngl tbh lowkey cool nice good great true "
              "yeah yea yes yep yup nah no right sure gotcha thanks ty thx please pls sorry listen look just winter agentwinter".split())
PHRASES = re.compile(r"(?:i (?:just |also |do |really )*(?:(?:was |am )?(?:just )?wonder(?:ing)?|(?:have|got|gotta) (?:a|an|one|1|another) (?:quick |random |serious |real |more )*question|gotta ask|(?:wanna|want to) know)|"
                     r"i ?'?m (?:just )?(?:curious|wondering)|just (?:curious|wondering)|(?:real |a )*(?:quick|serious|random) (?:question|one|but)|real quick|one (?:more|last) (?:question|thing)|(?:next|last|another) (?:question|one)|"
                     r"(?:let me|can i|may i) ask(?: (?:you|u))?(?: something| this)?|tell me(?: something| this)?|yes or no|be honest|hold on|for real|thank (?:you|u))(?: for (?:you|u))?\b")
AUX = r"(?:do|does|did|are|r|were|have|has|had|can|could|would|will|should|don'?t|didn'?t|aren'?t|haven'?t|wouldn'?t)"
YOU = r"(?:you|u|ya|yall|y'all|your|ur)"
WH = r"(?:what|what'?s|which|where|where'?s|when(?! (?:you|u|i|we|they|he|she|it|the|my|your)\b)|when'?s|who|who'?s|why|how|how'?s|whatcha)"       # "when you call me" isn't a question
VERB = r"(?:like|love|hate|ever|into|play|eat|drink|watch|smoke|(?:have|got) any)"         # "so you like tea" asks something, "yeah you got a point" doesn't
ASKS = re.compile(rf"^(?:{AUX} {YOU}\b|(?:you|u) {VERB}\b|{WH} \S|(?:show|list|count|find|check|look up|open|calculate|give me) \S)")
YOURS = re.compile(rf"^(?:{AUX} {YOU}\b|{WH} [^?!.]*\b{YOU}\b)")                 # the same, but only if it's really about you

# "...or something": there's no second choice in it
LIKE_THAT = r"(?: (?:like that|or other|else|idk|lol|lmao|haha|bro|bruh|dude|man|tho|though|fr|what|nah))*"
TAIL = re.compile(r"[\s,]+or (?:some ?things?|somethin|smth|sumn|sum|some ?(?:where|one|body|stuff|shit)|any ?(?:thing|where|one|body)|what ?ever|whatevs|nah|naw|nope|no|not|nothing|nothin|what)" + LIKE_THAT + r"\s*[?.!]*$", re.I)
# what can stand behind a question, unless the word before it holds on to it: "do you like that girl", "how often do i say lol"
LAST = set("huh lol lmao lmfao haha hahaha hehe bro bruh bruv dude man girl sis fam tho though fr ngl tbh pls plz please innit honestly anymore rn idk omg xd btw".split())
HOLDS = set("a an the that this your ur my his her our their any some every one old young of with for to like love hate as and or say said saying type typed mention mentioned word words mean means call called".split())
SPELL = [(re.compile(r"\b(?:abt|bout)\b", re.I), "about"), (re.compile(r"^(?:wat|wut|wht)\b", re.I), "what"),
         (re.compile(r"^(do|did|are|have|would)n['’]?t (?=(?:you|u|ya) (?!dare|worry|forget|ever))", re.I), r"\1 ")]            # "dont you like tea" asks the same as "do you like tea"

THINK, LIKE = "what do you think about {}", "do you like {}"
GOOD_BAD = r"(?:good|nice|great|bad|trash|mid|gross|worth it|overrated|underrated|fire|tasty|yummy|fun|boring|ok|okay)"
A = r"(?:(?:a|an|the|some|any|my) )?"
NOT_ANY = r"(?!(?:questions?|luck|news|time|way|help|one|body|more|other|moment|minute|second|day|chance|reason|suggestions|advice|tips|requests|guys|of)\b)"
# short ways to ask. {} is what you ask about. True = only with a question mark behind it
FORMS = [(re.compile(rf"^(?:{p})$"), full, mark) for p, full, mark in [
    (r"(?:any |ur |your |got any )*(?:thoughts?|opinions?|takes?|views?|feelings?) (?:on|about|of) (.+)", THINK, False),
    (r"(?:wdyt|wyt|whatcha think|what'?chu think) (?:about|of|on) (.+)", THINK, False),
    (rf"(?:how'?s|how is|how are) {A}(.+)", THINK, False),
    (rf"(?:is|are) {A}(.+?) (?:any |really |actually |even |that |so )*{GOOD_BAD}", THINK, False),
    (rf"rate {A}(.+)", THINK, False),
    (r"(?:tell me|talk|let'?s talk|say something|say smth) (?:more |something )?about (.+)", THINK, False),
    (r"(.+?) (?:good or bad|hot or not|trash or fire|fire or trash|overrated or underrated)", THINK, False),
    (r"(?:big |huge |a )*fan of (.+)", LIKE, False),
    (r"(.+?) (?:or (?:nah|naw|nope)|yes or no|y/?n|yay or nay|yea or nay)", LIKE, False),
    (r"yes or no:? (.+)", LIKE, False),
    (r"(?:ur |your |the )?(?:fav|fave|favorite|favourite) (.+)", "what is your favorite {}", False),
    (r"(?:ur |your )?top (?:\d+|three|five|ten) (.+)", "what are your favorite {}", False),
    (r"best (?!friend)(.+)", "what is your favorite {}", True),
    (r"ever (.+)", "have you ever {}", False),
    (r"(?:got|have|own) any (.+)", "do you have any {}", False),
    (r"(?:got|have|own) an? (.+)", "do you have a {}", True),
    (r"can (?:you|u) (cook|swim|sing|dance|draw|drive|skate|code|rap|bake|paint|surf|ski)", "do you {}", False),
    (r"i (?:heard|bet|thought|think|guess) (?:that )?(?:you|u) ((?:like|love|hate|play|eat|drink|watch|smoke) .+)", "do you {}", False),
    (rf"(.+?) (?:is|are) (?:pretty |really |so |kinda )*{GOOD_BAD},? (?:right|huh|no|yeah|innit|dont you think)", THINK, False),
    (rf"any {NOT_ANY}(\S+(?: \S+)?)", "do you have any {}", False),
    (r"((?:tried|had|been to|seen|watched|played|heard of|eaten|visited|read) .+)", "have you {}", True),
    (r"((?:like|love|hate|want|need|drink|eat|play|watch|smoke) .+)", "do you {}", True),
]]
EITHER = re.compile(r"^(?:prefer )?([^\s,]+(?: [^\s,]+)?) (?:or|vs\.?|versus|>|<) ([^\s,]+(?: [^\s,]+)?)$")
SAYING = re.compile(r"trick or treat|truth or dare|heads or tails|(?:more|sooner|now|rain|sink|do|dead|take it|ready) or (?:less|later|never|shine|swim|die|alive|leave it|not)")
ANY_YOU = re.compile(r"^any (?!of |one |body |time |way )(?:\w+ ){1,3}(?:you|u)\b")          # "any projects u working on"
ABOUT = re.compile(r"^(?:what|how|wbu|hbu) (?:about|abt) (.+)$|^(?:wbu|hbu) (?:with )?(.+)$")
STATE = set("hungry tired bored busy awake happy sad mad sick sleepy high drunk single married alive home ready excited nervous lonely free".split())
NOT_A_THING = set("you u ya it that this these those them him her me us we i no not yes now then today tomorrow tonight later yourself urself myself everything anything something nothing everyone someone one ones "
                  "life going everyone".split())
NO_TOPIC = set("or and what when where who why how which since promise deal seriously".split())             # "since when?" and "cats or dogs?" aren't one thing

# the last question, cut in how it was asked and what it was about
HEAD = re.compile(r"^((?:do|did|don'?t) (?:you|u) (?:really |even |still |ever |also )?(?:like|love|hate|want|need|drink|eat|play|watch|have|own|use|smoke|miss|know|go to|been to)(?: any| an?| the)?"
                  r"|what (?:do|did) (?:you|u) (?:think|say) (?:about|of)|what (?:you|u) think (?:about|of)|how do (?:you|u) feel about|(?:are )?(?:you|u) into"
                  r"|have (?:you|u) (?:ever )?(?:been to|tried|had|seen|watched|played|heard of|eaten)(?: an?| the| any)?"
                  r"|(?:what is|what'?s|what are) (?:your|ur) (?:favorite|fav|fave)|how (?:many times|often) (?:did|do|have) (?:i|you|u) (?:say|said|type|typed|mention|mentioned)) (.+)$")
IT = re.compile(rf"\b(?:it|that|them|those|these)\b(?=$| (?:{GOOD_BAD}|any|really|too|again|now|still|yet|already|before|often|much|a lot|at all|every|when|last|yesterday|today)\b)")        # not in "that girl"
SAID = re.compile(r"\b(?:say|said|saying|mean|meant|know|sure|do (?:it|that)|did (?:it|that))\b")           # "why did you say that" is about her answer


def _plain(text):
    return re.sub(r"\s+", " ", text.lower().replace("’", "'")).strip().rstrip("?!., ")


def _without_end(text):
    """"do you like tea tho lol?" -> "do you like tea?" """
    words = text.rstrip("?!., ").split()
    cut, bare = list(words), lambda w: re.sub(r"\W", "", w.lower())
    while len(cut) > 2 and (bare(cut[-1]) in LAST and bare(cut[-2]) not in HOLDS or cut[-2].endswith(",") and bare(cut[-1]) in ("right", "no", "yes", "yeah")):
        cut.pop()
    return text if cut == words else " ".join(cut).rstrip(",") + ("?" if text.rstrip().endswith("?") else "")


def _thing(x):
    """Can you ask about this? Not about "it" or "you", and at most 5 words."""
    w = norm(x).split()
    return bool(w) and len(w) <= 5 and not set(w) & {"you", "u", "we", "i", "they", "he", "she", "if", "when", "because"} and bool([t for t in content_terms(x) if t not in NOT_A_THING]) and not set(w) <= NOT_A_THING


def _again(last, x):
    """The last question, but about something else: "do you like soda" + "tea" -> "do you like tea" """
    m = HEAD.match(_plain(last)) if last else None
    return f"{m[1]} {x}" if m else THINK.format(x)


def _full(text, last=""):
    """The whole question that's in these words, or None if this isn't a question she can read."""
    for wrong, right in SPELL:
        text = wrong.sub(right, text)
    whole, text = _plain(text), _without_end(text)
    mark = "?" if text.rstrip().endswith("?") else ""
    cut = _without_end(TAIL.sub("", text))
    low, was = _plain(text), HEAD.match(_plain(last)) if last else None
    if was and not re.search(r"\b(?:favorite|fav|fave|many|often)\b", was[1]) and IT.search(low) and not SAID.search(low) and not topics(low) and len(low.split()) > 1:        # "do you like it": what we just talked about
        low = cut = IT.sub(lambda m: was[2], low, count=1)
    m = ABOUT.match(low)
    if m and _thing(m[1] or m[2]):
        return _again(last, TAIL.sub("", m[1] or m[2])) + mark
    for form, full, needs in FORMS:
        m = form.match(low) or form.match(whole)             # "tea is good, right": there the end makes it a question
        if m and (mark or not needs) and _thing(re.sub(r"^(?:tried|had|been to|seen|watched|played|heard of|eaten|visited|read|like|love|hate|want|need|drink|eat|play|watch|smoke) ", "", m[1])):
            return full.format(TAIL.sub("", m[1])) + mark
    m = EITHER.match(low)
    if m and not SAYING.search(low) and all(topics(x) for x in " ".join(m.groups()).split()):                # "tea vs soda"
        return f"{m[1]} or {m[2]}?" if not re.search(r" or ", low) or not mark else text
    if ANY_YOU.match(low) and not mark:
        return text.strip() + "?"
    if ASKS.match(_plain(cut)) and len(cut.split()) > 1:
        return cut.strip() if cut == text or cut.rstrip().endswith("?") else cut.strip() + mark
    if mark and low in STATE:
        return f"are you {low}?"
    w = low.split()
    w = w[1:] if w[:1] in (["the"], ["some"]) else w
    if mark and 0 < len(w) <= 3 and w[0] not in OPENERS and not set(w) & NO_TOPIC and _thing(" ".join(w)) and all(topics(x) for x in w) and not low.endswith("ly"):      # "soda?"
        return _again(last, " ".join(w)) + mark
    return text if is_followup(text) and len(low.split()) > 1 else None


def read(text, last="", names=()):
    """last = the question before this one, if it was about you. names = what people call you, that can stand in front too."""
    plain = " ".join(text.split())
    words, front = plain.split(" "), OPENERS | {n.lower() for n in names}
    if len(words) > 40 or "http" in plain:
        return text
    fluff = clean = True                                     # fluff = there were only openers so far. clean = only openers since the last comma or full stop
    skip = 0                                                 # words of a longer opener: "i have a question"
    for n, w in enumerate(words):
        rest = " ".join(words[n:])
        if clean and not skip and (fluff or (YOURS.match(_plain(rest)) and len(words) - n <= 14)):
            full = _full(rest, last)
            if full:
                return text if full == plain else full
            m = PHRASES.match(re.sub(r"[^\w\s']", "", rest.lower()))
            skip = len(m[0].split()) if m else 0
        opener = skip > 0 or not re.sub(r"\W", "", w) or re.sub(r"\W", "", w.lower()) in front
        skip = max(0, skip - 1)
        fluff, clean = fluff and opener, clean and opener or w[-1] in ",.!?;:"
    return text
