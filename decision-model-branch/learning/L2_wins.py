"""L2 - past wins: 1 or 2 questions that look like this one, with the line that was right. Qwen sees them before he picks a number.

They only show him what a right answer looks like. He still can't write a word, and the example itself is never an answer.
It's off until the truth test shows that it helps. These examples never go online.
"""
from T5_answer_key import same_question

MOST, LONGEST = 2, 30              # examples, and words in one


def pick(question, wins, encode, fine=lambda words: True):
    """wins = [(question, line)]. Returns the closest ones."""
    good = {}
    for q, line in wins:
        if same_question(q) != same_question(question) and len(line.split()) <= LONGEST and fine(line) and fine(q):
            good.setdefault(same_question(q), (q, " ".join(line.split())))
    if not good:
        return []
    v = encode(question)
    return sorted(good.values(), key=lambda x: -float(encode(x[0]) @ v))[:MOST]


def yours(corrections, chat="chat: "):
    """[(question, line)] of everything you called right."""
    return [(e["question"], w) for e in corrections.values() if not e["question"].startswith(chat) for _, w in e["right"][:1]]
