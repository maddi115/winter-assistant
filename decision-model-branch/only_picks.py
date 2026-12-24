"""NEVER FORGET, rule 3: nothing is generated. The AI can only answer with numbers.

This stands between Winter and the model. A reply that could hold a sentence is refused before the model is even asked.
"""
NUMBERS = {"integer", "boolean"}


class Generated(RuntimeError):
    """Something tried to make the AI write."""


def only_numbers(schema):
    kind = schema.get("type")
    if kind == "object":
        inside = schema.get("properties", {})
        return bool(inside) and all(only_numbers(x) for x in inside.values())
    if kind == "array":
        return only_numbers(schema.get("items", {}))
    return kind in NUMBERS


class OnlyPicks:
    def __init__(self, llm):
        self.llm = getattr(llm, "llm", llm) if isinstance(llm, OnlyPicks) else llm

    def chat_json(self, messages, schema, max_tokens=60, temperature=0.0):
        if not only_numbers(schema):
            raise Generated("the AI may only pick numbers (NEVER_FORGET.md, rule 3)")
        return self.llm.chat_json(messages, schema, max_tokens=max_tokens, temperature=temperature)

    def _no(self, *a, **k):
        raise Generated("the AI may not write anything (NEVER_FORGET.md, rule 3)")

    stream = generate = no_evidence_reply = _no

    def __getattr__(self, name):                             # model_name and so on
        return getattr(self.llm, name)
