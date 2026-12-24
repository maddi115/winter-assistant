"""T7 - is this really what the tool said? Compares the screen to what the tool gave back, word for word.

It also checks what the tool was asked about: those words have to come from your message. So a small model can pick a
tool, but it can't make up what to look for.
"""
from marks import MATCH, NO_MATCH, Mark
from retrieval.gradient import stem
from transport.verdict import _tokens


def from_message(about, question):
    have = {stem(w) for w in _tokens(question)}
    return all(stem(w) in have for w in _tokens(about))


def check(tool, question, screen):
    address, about, lines = tool
    say = lambda result, why="": Mark("T7", "straight from the tool", result, why)
    if about and not from_message(about, question):
        return say(NO_MATCH, f'the tool was asked about "{about}", but you never said that')
    if not lines:
        return say(NO_MATCH, f"{address} gave nothing back")
    missing = [x for x in lines if x.strip() and x not in screen]
    return say(NO_MATCH, f"the screen doesn't show what {address} said") if missing else say(MATCH)
