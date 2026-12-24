"""Counting words the same way everywhere: for the tools, and for what she does on her own. Rules only."""
import re
from collections import Counter, defaultdict
from dataclasses import dataclass

from retrieval.gradient import content_terms, stem, tokenize
from transport.classify import private_pattern

# words people use all the time in chat. They say nothing about WHAT you talk about
CHATTY = set("""
able absolutely ago ain aint almost alone alot already alright always amazing anybody anymore anyone anything anyway anyways
apparently aren arent ask asked asking awesome away awhile bad bae barely basic be became because become been beg begin behind being
believe best bet big bit bitch bitches both bout boy bring bro broke brother bruh btw bunch call called calling came cannot cant
care case catch cause change chat check chill clear close come comes coming completely cool couldnt couple course crap crazy cuz
damn day days dead deal decide deep def definitely didnt different doesnt doing done dont dope doubt dude dudes each early easy
either else end enough entire especially etc every everybody everyday everyone everything everywhere exactly except excited exist
expect fact fair fake fast favorite feel feeling feels felt few figure final finally find fine first five for forever forget forgot
form found four free freaking friend friends from front fuck fucked fucking fuckin full fun funny future gave getting girl girls give
gives giving glad god goes gone good goodnight gosh gotta great guess guy guys had half hang happen happened happening happens
happy hard hasnt havent having hear heard hell hello help her heres hey high him himself his hit hold hole holy honest honestly
hope hopefully hour hours huge huh human idea idk ill imagine imma ima important instead interesting isnt ive joke keep kept kill
kinda knew knowing known knows lame last late lately later laugh learn least leave left less let lets level life liked line listen
little live lmao lmfao long longer look looked looking looks lose lost loud loved low luck mad made makes making man mean means
meant meet men mention message might min mind mine minute minutes miss moment moments mood morning move moving must myself name near
need needed needs never new next nice night nobody none normal nothing notice number obviously oh old omg once ones only open opinion
ooh orders own part past pay people perfect perhaps person place plan plus point poor possible post probably problem proud put question
quick quit random rather read ready real realize reason remember rest rich right run sad safe same saw saying says scared second seem
seems seen send sense serious seriously set she shes shit shits shitty short should shouldnt show shut sick side sit six small smart
smh somebody somehow someone something sometime sometimes somewhere soon sorry sound sounds start started starting starts stay step
stick stop stopped story straight strong stuck stupid super suppose supposed sure swear take taken takes taking talk talked talking
tbh ten than thank thanks that thats the their them themselves theres they theyre thing think thinking though thought thoughts three
throw time times tired today together told tomorrow ton tonight took top totally tough toward tried trip true trust truth try trying
turn turned two type ugh understand unless until upset use used using usual usually wait waiting wake walk walking wants wasnt
waste wasted week weeks weird welcome well went werent whatever whats whenever whether while whole whos wild win wish within without woke
woman women won wonder wont word words worked worry worse worst worth wouldnt wow write wrong wtf year years yesterday yo you young
youre yourself yup yea yeh nah naw nope hahaha haha hahah lolol ngl fr rn omfg dawg homie bruv sup aye ayy ahh ohh hmm mhm uhh umm
yooo yoo pls plz gon gona wana dat dis dem cus coz kno thx ppl someones everyones anyones whose lemme gimme gotten lots sir maam
""".split())
CHATTY |= {stem(w) for w in CHATTY}                # "always" is counted as "alway", so that has to be on the list too
FEEL = re.compile(r"[\"']?@\w+[\s,:]*")


@dataclass(frozen=True)
class Message:
    text: str
    addr: str
    when: str                                     # "2025-07-11 12:00:00"
    channel: str = ""

    @property
    def day(self):
        return self.when[:10]


def messages(rows, by_message):
    """Winter's messages with their addresses, oldest first. rows = her evidence, by_message = {number: address}."""
    out = [Message(r["text"], by_message.get(int(r["id"]), ""), r.get("ts") or r.get("date") or "", r.get("channel") or "") for r in rows]
    return sorted(out, key=lambda m: m.when)


def every_message(sources, topics):
    """All your messages from the real files, oldest first, also the one-word ones that Winter doesn't keep. Private ones are left out, like she does."""
    from test_stack.brain.amygdala import secret
    hidden = private_pattern(topics)
    return [Message(text, addr, when, chat) for addr, text, when, chat in sources.everything() if not (hidden and hidden.search(text)) and not secret(text)]


def clean(text):
    """Without the @name of who you were talking to."""
    return " ".join(FEEL.sub(" ", text).split())


def topics(text):
    """The words that say what a message is about."""
    return [w for w in content_terms(clean(text)) if w not in CHATTY and not w.isdigit() and len(w) >= 3]


def names(msgs):
    """Channel names and @names: people, not topics."""
    out = {m.channel.lower() for m in msgs if m.channel}
    for m in msgs:
        out |= {n.lower() for n in re.findall(r"@(\w+)", m.text)}
    return {stem(n) for n in out} | out


def by_day(msgs, private=()):
    """{topic: {days it came up}}. Days are counted, not messages, so one long rant isn't a favorite topic."""
    people, hidden, out = names(msgs), private_pattern(list(private)), defaultdict(set)
    for m in msgs:
        for w in set(topics(m.text)):
            if w not in people and not (hidden and hidden.search(w)):
                out[w].add(m.day)
    return out


def as_typed(word, msgs):
    """'burrito' or 'burritos'? The way you write it most."""
    seen = Counter(t for m in msgs for t in tokenize(clean(m.text)) if stem(t) == word)
    return seen.most_common(1)[0][0] if seen else word


def says(about, msgs):
    """Every message with these words next to each other. Plurals count as the same word."""
    want = [stem(w) for w in tokenize(about)]
    if not want:
        return []
    out = []
    for m in msgs:
        toks = [stem(w) for w in tokenize(m.text)]
        if any(toks[i:i + len(want)] == want for i in range(len(toks) - len(want) + 1)):
            out.append(m)
    return out


def count(n, one, many=None):
    return f"{n:,} {one if n == 1 else many or one + 's'}"
