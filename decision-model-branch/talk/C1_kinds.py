"""C1 - small talk gets small talk. A hello gets a hello, thanks gets a no problem. Rules only, so it takes no time.

The answer is always a real line of yours, also the one-word ones that Winter's importer leaves out ("hi", "yo", "lol").
Only a message that is nothing but small talk counts. "hey what games do you play" still goes to her search.
"""
import random
import re
from collections import Counter

import words as counting
from transport.verdict import _tokens

# someone who may want to hurt themselves never gets a funny line. Checked before anything else
HURT = re.compile(r"\b(?:kill(?:ing)? myself|end(?:ing)? (?:my life|it all)|suicid\w*(?! squad)|(?:i|im|ill) (?:\w+ ){0,3}(?:want to|wanna|going to|gonna|ready to) die\b(?! (?:of |from )?laugh)|"
                  r"hurt(?:ing)? myself|cut(?:ting)? myself|self ?harm\w*|dont (?:want to|wanna) (?:live|exist|be alive|be here anymore|wake up)(?! in| with| at| next| there)|"
                  r"better off dead|no reason to live)\b")
CARE = ("I only repeat your own words, so I'm not the right one for this. But it matters.\n"
        "   Please talk to someone now: call or text 988 in the US, any time of day. Or tell someone you trust how you feel.")

SAD = re.compile(r"\b(?:sad|depressed|heartbroken|lonely|miserable|(?:bad|rough|hard|terrible|awful|worst|shitty) (?:day|week|month|year|night)|passed away|died|funeral|"
                 r"(?:im|i am|been|feel|feeling|feels)(?: so| really| kinda| just| very)* (?:down|low|empty|upset|stressed|scared|crying|broken|hopeless))\b")

# words that can stand next to it without changing what it is. The first ones are fine in an answer too
PLAIN = set("there again bro bruh dude man buddy homie friend so very really oh ah aw aww well lol haha".split())
ALSO = {"hello": {"you", "u"}, "i'm good": {"you", "u", "and"}, "nothing much": {"you", "u"}, "ok then": {"then"}, "oh ok": {"then"}, "bye": {"then"}}      # "hey you", "im good and you"
CROWD = set("guys everyone everybody chat yall fam all friends people".split())      # talking to a group: an answer like that comes last
SOFT = PLAIN | CROWD | set("too u you then and my much just now today tonight rn ok okay to a the im its it is for ya your ur me i back winter agentwinter please pls girl sir".split())
TIME = {"gm": "morning", "morning": "morning", "afternoon": "afternoon", "evening": "evening"} | dict.fromkeys(
    "gn gnight night nite goodnight goodnite nighty tonight sleep dreams bed".split(), "night")      # "good night" is no answer to "good morning"

# what each kind looks like: (single words, whole phrases)
LOOKS = {
    "hello": ("hi hey hello heya heyo hiya hiyas hai hola yo sup wassup wsup wsg wazzup howdy ayo aye ayy oi ello hallo aloha henlo greetings gm gday heyhey",
              "good (?:morning|afternoon|evening)|what ?s? (?:up|good|poppin|crackin)|long time no see|nice to (?:see|meet) (?:you|u)"),
    "how are you": ("hru", "how (?:are|r) (?:you|u|ya)(?: doing| feeling| today)*|how (?:you|u) (?:doing|feeling|been)|how have you been|how was (?:your|ur) (?:day|night|weekend|morning)|"
                           "how(?: are| r)? things(?: going)?|how ?s? (?:is )?(?:it going|life|everything|your day)|(?:are |r )?(?:you|u) (?:good|ok|okay|alright)"),
    "what are you doing": ("wyd", "(?:what|whatcha|wat) (?:are |r )?(?:you |u )?(?:doing|up to)|what ?s? (?:new|going on|happening)"),
    "are you there": ("", "(?:are |r )?(?:you|u) (?:there|here|awake|alive|up)|any(?:one|body) (?:there|here)"),
    "i'm back": ("", "(?:im|i am) (?:back|home)|(?:i )?(?:finally |just )*got (?:home|back)"),
    "bye": ("bye byebye goodbye goodnight goodnite gn gnight night nite nighty cya later laters peace ttyl tc deuces adios ciao brb bbl bbs gtg afk",
            "good ?(?:night|nite|bye)|see (?:you|ya|u)(?: later| soon| tomorrow| around)*|(?:talk to|catch) (?:you|ya|u) (?:later|soon|tomorrow)|take care|"
            "have a (?:good|great|nice) (?:one|night|day|evening|weekend)|sleep (?:well|tight)|sweet dreams|night night|"
            "(?:i )?(?:gotta|got to|have to|need to) (?:go|leave|sleep|run)|(?:im )?(?:out|off|leaving|going) to (?:bed|sleep)|im (?:out|off|leaving)|(?:until|till) next time"),
    "thanks": ("thanks thank thankyou ty tysm tyvm thx thnx tnx gracias",
               "thank (?:you|u)(?: so much| very much)*|thanks (?:so much|a lot|a bunch)|(?:i )?(?:really )?appreciate (?:it|you|u|that)|much appreciated"),
    "love": ("ily ilysm ilu", "(?:i )?(?:love|luv|miss) (?:you|u|ya)(?: too| so much| more)*|do (?:you|u) (?:love|like|miss) me"),
    "praise": ("", "(?:you ?re|you are|ur|you) (?:so |really |very |the |such a |pretty )*(?:cute|funny|smart|awesome|amazing|cool|best|great|sweet|goat|goated|hilarious|adorable|"
                   "beautiful|legend|genius)|good (?:job|work|girl|boy|bot|one)|well done|nice (?:job|work|one)|proud of (?:you|u)"),
    "sorry": ("sorry sry srry soz", "my (?:bad|apologies)|i apologize|forgive me"),
    "rude": ("stfu dumbass idiot loser", "(?:fuck|screw) (?:you|u|off)|(?:you|u) (?:suck|stink)|shut up|i hate (?:you|u)|"
             "(?:you ?re|you are|ur|you) (?:so |really |such an? |an? )*(?:stupid|dumb|ugly|annoying|trash|useless|idiot|mean|weird|boring|broken)|(?:bad|dumb|stupid) bot"),
    "animal": ("meow mew mow maow miaow mrow mrrp nya purr woof wuff woff bark bork borf arf arff ruff bowwow bowow baowow baow moo baa quack oink neigh ribbit roar rawr howl awoo chirp cluck squeak hiss hoot caw",
               "(?:bow|baow|baw|bao) ?wow|wau wau|tweet tweet|cock a doodle doo"),
    "laugh": ("lol lmao lmfao rofl hehe haha heh xd kek lul lulw omegalul", "im (?:dead|dying|crying)|(?:that ?s?|that was|so|too) (?:so |too )*(?:funny|hilarious)"),
    "wow": ("wow woah whoa omg omfg damn dang dayum sheesh jeez geez yikes oof bruh wtf wth", "oh my (?:god|gosh)|holy (?:shit|crap|cow|moly)|no way|what the (?:hell|fuck|heck)|"
            "that ?s? (?:so )?(?:crazy|insane|wild|nuts)"),
    "what": ("what wut wat huh wdym hm hmm umm uhh eh", "what do (?:you|u) mean|what does that mean|say what|i dont (?:get it|understand)|(?:that )?makes no sense|"
             "what are (?:you|u) talking about"),
    "no": ("no nah nope naw", "not really|no (?:thanks|thank you|ty)"),
    "ok": ("ok okay okey k kk alright aight ight cool nice good bet word true facts fr yes yeah yea yep yup yuh sure fine gotcha perfect great awesome sweet dope neat noted "
           "deal exactly agreed indeed ikr mhm same mood", "sounds good|got it|i see|makes sense|for (?:sure|real)|i know right|fair enough|all right|"
           "that ?s? (?:cool|nice|true|fair|good|great)|good to know|will do|me too|same here|i agree|(?:you ?re|ur) right"),
    # these are only ever answers
    "no problem": ("np yw nw npnp anytime ofc", "no (?:problem|prob|worries|biggie)|(?:you ?re|you are|your|ur) welcome|any time|of course|my pleasure|dont mention it|"
                   "(?:its )?all good|happy to help|glad to help|you got it"),
    "i'm good": ("", "(?:im|i am|doing|feeling|im doing|im feeling)(?: so| pretty| really| kinda| just| still| super)* (?:good|great|fine|ok|okay|alright|well|tired|sleepy|bored|"
                     "chillin|chilling|hungry|blessed|happy|alive|vibing|awake|exhausted|amazing|awesome|better)|not (?:too )?bad|pretty good|cant complain|living the dream|same old|"
                     "still alive|could be better|hanging in there"),
    "nothing much": ("nothing nothin nun nm nmu chillin chilling relaxing", "nothing much|not much|just (?:chillin|chilling|relaxing|woke up|got home|got back|ate)|same old|"
                     "im (?:working|at work|eating|home|in bed|chillin|chilling|gaming|cooking|relaxing|driving)"),
    "i'm here": ("here yes yeah yep yup present", "im (?:here|alive|awake|up)|still here|right here"),
    "welcome back": ("wb", "welcome (?:back|home)"),
    "ok then": ("ok okay k alright aight bet cool nice true gotcha", "sounds good|got it|i see|makes sense|fair enough|all right|that ?s? (?:cool|fair|fine)|cool cool"),
    "oh ok": ("ok okay k alright", "i see|fair enough|got it|all right|its (?:ok|okay|fine|cool)"),
    "it's ok": ("ok okay np", "(?:its|it is) (?:ok|okay|fine|all good|cool|alright)|all good|no (?:worries|problem|prob)|(?:you ?re|ur|you) good|dont worry(?: about it)?|i forgive you"),
    "hey now": ("rude ouch wow damn dang bruh whatever", "that ?s? (?:so )?(?:mean|rude)|(?:so|wow) (?:mean|rude)|how rude|be nice|ok (?:then|bye)|whatever (?:man|bro|dude)"),
    "never mind": ("nvm nevermind nothing idk jk", "never mind|i dont know|(?:im |just |im just )(?:kidding|joking|playing)|forget it|my bad|dont worry about it"),
    "no idea": ("idk idek dunno", "i dont know|(?:i )?(?:have )?no (?:idea|clue)|not sure|who knows|beats me|good question|i wonder"),
    "comfort": ("aw aww rip hugs", "(?:im )?(?:so )?sorry(?: to hear(?: that)?)?|that ?s? (?:so )?(?:sad|rough|tough|sucks?|terrible|awful)|(?:i )?hope (?:you|u) feel better|feel better|"
                "hang in there|it gets better|(?:stay|be) strong|rest in peace|poor (?:you|thing|baby)|(?:it|you|itll|youll|everything) (?:will )?be (?:ok|okay|fine|alright)|dont (?:be sad|cry)"),
}
WORDS = {k: set(w.split()) for k, (w, _) in LOOKS.items()}
PHRASES = {k: re.compile(rf"\b(?:{p})\b") for k, (_, p) in LOOKS.items() if p}
KNOWN = set().union(*WORDS.values())

# what you get back. The most telling kind first: "hi how are you" is a how are you
ANSWERS = {"how are you": "i'm good", "what are you doing": "nothing much", "are you there": "i'm here", "i'm back": "welcome back", "thanks": "no problem", "love": "love",
           "praise": "thanks", "sorry": "it's ok", "rude": "hey now", "bye": "bye", "hello": "hello", "animal": "animal", "wow": "wow", "what": "never mind", "laugh": "laugh",
           "no": "oh ok", "ok": "ok then"}
OTHER = {"sad": "comfort", "question": "no idea", "nothing fits": "what"}               # not whole small talk, but there's still a good kind of answer

NOT_SAID = set("brb bbl bbs gtg afk tc wtf wth".split())     # fine to read, but no good as an answer
CAT, DOG = set("meow mew mow maow miaow mrow mrrp nya purr hiss".split()), set("woof wuff woff bark bork borf arf arff ruff bowwow bowow baowow bow baow baw bao wow wau howl awoo".split())
LAUGH = re.compile(r"a?(?:ha){2,}h?|(?:he){2,}h?|l+o+l+(?:o+l+)*|lmf?a+o+|x+d+")
FACES = {"😂": "lol", "🤣": "lol", "💀": "lol", "❤": "ily", "🥰": "ily", "😍": "ily", "💕": "ily", "👋": "hi", "👍": "ok", "🐱": "meow", "🐶": "woof", "😮": "wow", "❓": "what"}


def squeeze(token):
    """heyyyy -> hey, lolll -> lol, hahahaha -> haha, meowww -> meow"""
    if token in KNOWN:
        return token
    if LAUGH.fullmatch(token):
        return "lmao" if token.startswith("lm") else "xd" if "x" in token else "lol" if token[0] == "l" else "haha"
    for n in (1, 2):
        short = re.sub(r"(.)\1{2,}", lambda m: m.group(1) * n, token)
        if short in KNOWN:
            return short
    short = re.sub(r"(.)\1$", r"\1", token)                  # hii, byee
    return short if short in KNOWN and token not in ("off", "all", "see", "too", "add", "egg") else token


def one_off(a, b):
    """Is it one typo away? hellop, helo -> hello, thansk -> thanks"""
    if abs(len(a) - len(b)) > 1:
        return False
    k = next((n for n, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    return a[k + 1:] == b[k + 1:] or a[k:] == b[k + 1:] or a[k + 1:] == b[k:] or (a[k:k + 2] == b[k:k + 2][::-1] and a[k + 2:] == b[k + 2:])


def left_over(toks, kind_):
    """What's left when everything that belongs to this kind is taken out. None = there was nothing of this kind in it."""
    rest, found = PHRASES[kind_].subn(" ", " ".join(toks)) if kind_ in PHRASES else (" ".join(toks), 0)
    rest = rest.split()
    left = [t for t in rest if t not in WORDS[kind_]]
    return left if found or len(left) < len(rest) else None


def read(text):
    """The words of a message, with faces and long letters made plain."""
    signs = set(text.split() and "".join(text.split()))
    return [squeeze(t) for t in _tokens(text)] or [FACES[ch] for ch in text if ch in FACES] or (["what"] if signs and signs <= set("?!") and "?" in signs else [])


ASKS = set("what whats when whens where wheres which whos whose hows does".split())
NEAR = sorted(w for k in ANSWERS for w in WORDS[k] if len(w) >= 4)


def kind(text, known=None):
    """What kind of small talk is this whole message? "" if it's something else.
    known(word) = did you ever type this word? One that you never typed can be a typo of a small talk word."""
    toks = read(text)
    if not toks or len(toks) > 9:
        return ""
    if known is not None and not ASKS & set(toks):           # "whens ur bday" isn't a typo of "gday"
        real = lambda t: len(t) < 4 or t in KNOWN or t in SOFT or t in counting.CHATTY or known(t)
        toks = [t if real(t) else next((w for w in NEAR if one_off(t, w)), t) for t in toks]
    rest, seen = toks, []
    for k in ANSWERS:                                        # take out one kind after the other: "ok thanks bye" is all small talk
        left = left_over(rest, k)
        if left is not None:
            seen.append(k)
            rest = left
    strange = [t for t in rest if t not in SOFT]
    one_name = len(strange) == 1 and not ASKS & set(strange) and len(toks) <= 3 and seen and seen[0] in ("hello", "bye", "thanks", "animal")      # "thanks jon", "meow bawow"
    return seen[0] if seen and (not strange or one_name) else ""


def is_a(kind_, toks, text):
    """Can this line of yours be used as that kind of answer? Only if there's nothing else in it: no names, no numbers, no other topic."""
    if not WORDS[kind_].intersection(toks) and (kind_ not in PHRASES or not PHRASES[kind_].search(" ".join(toks))):
        return False
    if text.rstrip().endswith("?") and kind_ not in ("hello", "wow", "what"):
        return False
    if NOT_SAID & set(toks):
        return False
    left = left_over(toks, kind_)
    return left is not None and set(left) <= PLAIN | CROWD | ALSO.get(kind_, set()) and not (kind_ == "comfort" and {"lol", "haha", "lmao"} & set(toks))


def times(toks):
    return {TIME[t] for t in toks if t in TIME}


class Lines:
    """Your real short lines, sorted by what they can answer. everything = [(address, words)] of all your messages, oldest first."""

    def __init__(self, everything, rng=None):
        self.rng, self.vocabulary, self.short, self._kinds = rng or random.Random(), Counter(), {}, {}
        for addr, text in everything:
            bare = re.sub(r"^[\"' ]*@\w+[\s,:]*", "", text)  # the @name in front is only who you were talking to
            toks = _tokens(bare)
            self.vocabulary.update(set(toks))
            if 1 <= len(toks) <= 7 and "@" not in bare and "http" not in bare:
                key, old = " ".join(toks), self.short.get(" ".join(toks))
                self.short[key] = (addr, text, old[2] + 1 if old else 1, old[3] if old else [squeeze(t) for t in toks])      # the newest one, and how often

    def known(self, word):
        return self.vocabulary[word] > 1

    def kind(self, text):
        return kind(text, self.known)

    def of(self, kind_):
        """{words: (address, text, how often, plain words)} every line of yours that is this kind"""
        if kind_ not in self._kinds:                         # sorted out the first time it's needed
            self._kinds[kind_] = {key: x for key, x in self.short.items() if is_a(kind_, x[3], x[1])}
        return self._kinds[kind_]

    def answers(self, kind_, message=""):
        """[(address, words)] your lines that answer this kind of message, in the order to use them."""
        said = read(message)
        asked, mine = times(said), self.of(ANSWERS.get(kind_) or OTHER.get(kind_, kind_))
        mine = {k: v for k, v in mine.items() if times(k.split()) <= asked}
        def closer(want):                                    # only if you have one like that
            return {k: v for k, v in mine.items() if want & set(v[3])} or mine
        if asked:                                            # good morning -> good morning
            mine = {k: v for k, v in mine.items() if times(k.split())} or mine
        if kind_ == "animal":                                # a cat gets a cat
            mine = closer(CAT if CAT & set(said) else DOG if DOG & set(said) else set(said))
        if kind_ == "love":
            mine = closer({"miss"} if "miss" in said else {"love", "luv", "ily", "ilysm", "ilu"})
        def turn(item):                                      # said more often = more likely, but not always the same one
            key, (_, _, often, _) = item
            return bool(CROWD & set(key.split())), -self.rng.random() ** (1 / min(often, 30) ** 0.5)
        return [(addr, text) for _, (addr, text, *_) in sorted(mine.items(), key=turn)]
