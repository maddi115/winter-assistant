"""T1 - are these really the words? Compares the quote to the real line in the chat file.

Capital letters, end dots and the @name in front don't count, because Winter tidies those on screen.
A long message may be shown as one whole sentence of it. Half a sentence is never OK: it can flip the meaning.
"""
from marks import CANT, MATCH, NO_MATCH, Mark
from transport.packer import cosmetic, split_sentences
from transport.verdict import _tokens


def one_line(text):
    return " ".join((text or "").split())


def plain(text):
    return " ".join(_tokens(cosmetic(text)))


def on_screen(real, screen):
    """'all', 'part' (a whole sentence of it), or '' if the real words aren't on the screen."""
    body = f" {plain_screen(screen)} "
    whole = plain(real)
    if not whole:                                            # only emojis or signs, nothing to compare word by word
        return "all"
    if f" {whole} " in body:
        return "all"
    sentences = [plain(s) for s in split_sentences(real)]
    return "part" if len(sentences) > 1 and any(s and f" {s} " in body for s in sentences) else ""


def plain_screen(screen):
    return " ".join(_tokens(screen))


def check(pick, sources, screen=""):
    say = lambda result, why="", fix="": Mark("T1", "real words", result, why, fix)
    line = sources.line(pick.addr)
    if line.words is None:
        return say(CANT, line.problem)
    if one_line(pick.words) != one_line(line.words):
        return say(NO_MATCH, f"{line.file} line {line.line} says something else", line.words)
    if screen:
        how = on_screen(line.words, screen)
        if not how:
            return say(NO_MATCH, f"the words on screen aren't the ones in {line.file} line {line.line}", line.words)
        if how == "part":
            return say(MATCH, "one sentence of a longer message")
    return say(MATCH)
