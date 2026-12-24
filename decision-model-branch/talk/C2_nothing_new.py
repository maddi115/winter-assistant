"""C2 - a reply may not bring up something new. "Thanks for the big lamp bob" is no reply to "mow": nobody said anything about bob or a lamp.

Everything special in the line (a topic, a name, a number) has to be in your message too. Rules only.
"""
import re

import words
from retrieval.gradient import stem
from talk.C1_kinds import HURT, one_off
from transport.classify import norm
from transport.verdict import _tokens


def new_things(line, message):
    """What this line brings up that isn't in the message."""
    said = [stem(w) for w in _tokens(message)]
    out = [w for w in words.topics(line) if w not in said and not any(len(w) > 3 and len(s) > 3 and one_off(w, s) for s in said)]
    out += [n for n in re.findall(r"\d+", line) if n not in message]
    out += re.findall(r"https?://\S+|@\w+", words.clean(line))
    return out


def fits(line, message):
    return bool(_tokens(line)) and not new_things(line, message) and not HURT.search(norm(line))
