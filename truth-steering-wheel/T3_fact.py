"""T3 - is the saved fact still what the file says? Compares it to memory.txt / system.txt right now.

For facts about Winter's own models the real source is config.json, because that's what really runs.
A saved fact can get old, a setting that's in use can't.
"""
from marks import CANT, MATCH, NO_MATCH, Mark


def running(config):
    """{fact name: (the word that has to be in it, how to say it)} for facts config.json knows better."""
    return {"AI_MODEL": (config.model_name, f"{config.model_name} through Ollama"),
            "AI_EMBEDDING": (config.embedding_model, config.embedding_model)}


def check(fact, sources, config=None):
    file, name, value = fact
    say = lambda result, why="", fix="": Mark("T3", "saved fact", result, why, fix)
    real = running(config).get(name) if config is not None else None
    if real and real[0].lower() not in value.lower():
        return say(NO_MATCH, f"{file} says {value}, but config.json really runs {real[0]}", real[1])
    if real:
        return say(MATCH)
    now, problem = sources.fact(file, name)
    if now is None:
        return say(CANT, problem)
    if now != value:
        return say(NO_MATCH, f"{file} now says {now}", now)
    return say(MATCH)
