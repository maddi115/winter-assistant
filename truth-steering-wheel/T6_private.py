"""T6 - is anything private showing? Uses the private topics in config.json, plus passwords, keys and card numbers.

It never says which topic it was, because that would give it away.
"""
from marks import MATCH, NO_MATCH, Mark
from test_stack.brain.amygdala import private, secret


def check(text, topics):
    if private(text, topics) or secret(text):
        return Mark("T6", "nothing private", NO_MATCH, "something private was in it")
    return Mark("T6", "nothing private", MATCH)
