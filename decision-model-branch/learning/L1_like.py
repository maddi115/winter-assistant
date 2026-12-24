"""L1 - one correction helps questions that are nearly the same.

You said which line is right for "what coffee do you drink". Then for "which coffee do you usually drink" that line has to be in the fight, with 2 extra points.
A line you called wrong gets 2 points less there. It's a hint, not proof: only your own yes for this exact question makes something proven.

Nearly the same means all of these: the same kind of question, the same time, the same feeling (like isn't hate), mostly the same words, and close in meaning.
"""
from facts import key as topic
from marks import Pick
from retrieval.gradient import stem
from T5_answer_key import same_question
from test_stack.brain.thalamus import time_range
from transport import classify
from transport.verdict import NEG_VERBS, POS_VERBS, _tokens

WORDS, MEANING = 0.6, 0.75         # how many words they share, and how close they are for the embedding model
WORTH = 2                          # points on the bar
EMPTY = {stem(w) for w in "about on for with usually really always actually even ever mostly rn lately these days how out up in at back then".split()}
SAME = {stem(w): "opinion" for w in "think thoughts feel feelings opinion".split()}      # "what do you think about" is "how do you feel about"
CHAT = "chat: "                    # small talk has its own corrections


def shape(question):
    """What has to be exactly the same."""
    q = classify.unslang(question)
    toks, when = _tokens(q), time_range(q)
    feel = (any(w in POS_VERBS for w in toks), any(w in NEG_VERBS for w in toks), any(w in ("not", "never", "dont", "didnt", "no") for w in toks))
    kind = classify.question_type(q)
    asks = next((w for w in toks if w in ("where", "when", "who", "why")), "many" if "how many" in q or "how much" in q else "what")
    return kind if kind in ("yes_no", "compare") else asks, when[2] if when else "", feel


def close(a, b):
    """The words two questions share, 0 to 1"""
    a, b = ({SAME.get(w, w) for w in topic(x)} - EMPTY for x in (a, b))
    return len(a & b) / len(a | b) if a and b else 0.0


def find(question, corrections, encode):
    """({address: (words, the question you corrected)}, {words you said are wrong}). corrections = the answer key's data, encode(question) -> numbers"""
    right, wrong, mine, vector = {}, set(), shape(question), None
    for name, e in corrections.items():
        q = e["question"]
        if q.startswith(CHAT) or name == same_question(question) or close(q, question) < WORDS or shape(q) != mine:
            continue
        vector = encode(question) if vector is None else vector
        if float(encode(q) @ vector) < MEANING:
            continue
        for p in e["right"]:
            right.setdefault(Pick(*p).addr, (p[1], q))
        wrong |= {" ".join(w.split()).lower() for _, w in e["wrong"]}
    return right, wrong - {" ".join(w.split()).lower() for w, _ in right.values()}
