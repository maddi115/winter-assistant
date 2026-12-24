"""Amygdala: spots what's private or dangerous, before anything is searched."""
from test_stack.brain.notes import SECRET
from transport import classify


def private(text: str, topics) -> bool:
    return classify.is_private(text, topics or [])


def secret(text: str) -> bool:
    return bool(SECRET.search(text))


def feel(t, topics):
    if private(t.question, topics):
        t.private = True
        t.flag("private topic, so I didn't look")
    return t
