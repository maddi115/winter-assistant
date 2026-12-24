"""You ask "what did you buy?", but you typed "i bought ...". This finds the lines where you did the thing that's asked. Rules only.

It's ordinary English: buy, buys, buying, bought. Only for questions that ask for nothing else, like "what did you eat in july?".
"""
import re

from retrieval.gradient import STOP_WORDS, stem, tokenize
from transport import classify

SAME = """buy buys buying bought order orders ordering ordered|eat eats eating ate eaten|drink drinks drinking drank drunk|go goes going went gone|
 see sees seeing saw seen|watch watches watching watched|play plays playing played|make makes making made|cook cooks cooking cooked|get gets getting got gotten|
 find finds finding found|lose loses losing lost|break breaks breaking broke broken|forget forgets forgetting forgot forgotten|wear wears wearing wore worn|
 drive drives driving drove driven|ride rides riding rode ridden|read reads reading|write writes writing wrote written|sleep sleeps sleeping slept|
 wake wakes waking woke woken|meet meets meeting met|win wins winning won|learn learns learning learned learnt|start starts starting started began begin|
 quit quits quitting stopped stop|dream dreams dreaming dreamed dreamt|sell sells selling sold|send sends sending sent|build builds building built|
 pay pays paying paid spend spent|teach teaches teaching taught|catch catches catching caught|draw draws drawing drew drawn|sing sings singing sang sung|
 give gives giving gave given|take takes taking took taken|bring brings bringing brought|leave leaves leaving left|hear hears hearing heard|
 hurt hurts hurting|choose chooses choosing chose chosen|fall falls falling fell fallen|run runs running ran|swim swims swimming swam|speak speaks speaking spoke spoken"""
FORMS = {w: frozenset(group.split()) for group in SAME.replace("\n", " ").split("|") for w in group.split()}
SKIP = set("think feel say said talk mean know do did like have be happen use used need tell call mention believe guess".split())       # these don't ask what you did
ASKED = re.compile(r"^(?:what|where|who|when|how|which)(?: \w+)? (?:do|did|does|are|were|is|was|have|has) (?:i|you|u|\w+) (?:\w+ly |even |just |still )?(\w+)(?: (?:to|up|out|on|for|at|with))?$")
VERBS = {"go", "get", "make", "see", "want", "hate", "love", "prefer", "enjoy"}                 # too common to search for alone, but fine after "i"
ALWAYS = {"read", "hurt", "quit", "cut", "put", "hit", "set"}                                        # the same word now and then
NEAR = r"\b(?:i|im|ive|we|were)\b(?: \w+){0,2}? "
MOST = 30


def forms(verb):
    e = verb[:-1] if verb.endswith("e") else verb
    y = verb[:-1] + "i" if re.search(r"[^aeiou]y$", verb) else e
    double = verb + verb[-1] if re.fullmatch(r"\w?[^aeiou][aeiou][bdgmnpt]", verb) else e
    return FORMS.get(verb) or {verb, verb + "s", y + "es", e + "ing", y + "ed", double + "ing", double + "ed"}


def asked(clean):
    """(the verb that's asked about, all its forms), or None. clean = the question without the time in it"""
    m = ASKED.match(classify.norm(clean).rstrip("? ").strip())
    return (m[1], forms(m[1])) if m and m[1] not in SKIP and m[1] not in STOP_WORDS - VERBS and len(m[1]) > 1 else None


def find(h, t):
    """The places of your messages where you say you did it, best first. A question you asked someone isn't one of them."""
    verb, words = asked(t.clean) or ("", ())
    if not verb:
        return []
    any_of, now_only = "|".join(sorted(words)), "|".join({verb, verb + "s"} - ALWAYS or {"\x00"})       # "play chess" isn't you saying that you play
    now = {verb, verb + "s"} - ALWAYS if "did" in classify.norm(t.clean).split() else set()       # "what DID you buy": "we buy" comes after "we bought"
    said = re.compile(rf"(?:{NEAR}|^(?:just |finally |also |then )?(?!(?:{now_only})\b))({any_of})\b(?: (\w+))?")
    ok, out, t.did = h.allowed(t), [], set()
    for i in range(h.n_messages):
        text = h.items[i]["text"]
        if ok[i] and not text.rstrip().endswith("?"):
            m = said.search(" ".join(tokenize(text)))
            if m:
                if m[2] and m[1] not in {verb, verb + "s"} - ALWAYS:
                    t.did.add(h.same[i])                     # "i went to ..." really says it
                out.append((m[1] in now and not re.search(r"\b(?:did|used to)\b", m[0]), not m[2], -float(t.sims["meaning"][i]), i))       # first the ones that say what
    return h._unique([i for *_, i in sorted(out)], MOST)


def never_heard(h, t, notes=True):
    """You ask what they think about a thing (or "do you like it?"), and that word isn't in any message or note. Then a line has to be really good to count."""
    from test_stack.answer_checker import ask_about
    from test_stack.brain.thalamus import ASKING
    ask = ask_about(t.clean)
    if ASKING.search(classify.norm(t.clean)):
        topic = [stem(w) for w in tokenize(t.words) if w not in STOP_WORDS and len(w) > 2]
    elif ask["yes_no"] and ask["feeling"]:
        topic = ask["subject"]
    else:
        return False
    known = h.__dict__.setdefault("heard", {})
    if notes not in known:
        known[notes] = {w for toks in h.words.doc_tokens[:None if notes else h.n_messages] for w in toks}
    return bool(topic) and not any(w == x or (len(x) > 4 and w.startswith(x[:max(4, len(x) - 2)])) for x in topic for w in known[notes])
