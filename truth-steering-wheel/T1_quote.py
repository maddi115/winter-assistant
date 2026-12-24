"""T1 - are these really the words? Compares the quote to the real line in the chat file.

Capital letters, end dots and the @name in front don't count, because Winter tidies those on screen.
A long message may be shown as one whole sentence of it. Half a sentence is never OK: it can flip the meaning.
A line from a note can hang under another one, like "things i hate:". Then that one has to be on screen too.
"""
from marks import CANT, MATCH, NO_MATCH, Mark
from test_stack.brain.notes import sentences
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
    if f" {whole} " in body or f" {plain_screen(real)} " in body:                       # with or without the @names in it
        return "all"
    sentences = [plain(s) for s in split_sentences(real)]
    return "part" if len(sentences) > 1 and any(s and f" {s} " in body for s in sentences) else ""


def note_on_screen(real, screen):
    """The same for a piece of a note. 'above' = its line is there, but not what it hangs under."""
    body, found = f" {plain_screen(screen)} ", ""
    there = lambda x: f" {plain(x)} " in body or f" {plain_screen(x)} " in body      # with or without the @name in front
    if there(real):
        return "all"
    for said, above in sentences(real):
        if plain(said) and there(said):
            if not above or there(above):
                return "part"
            found = "above"
    return found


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
        how = (note_on_screen if line.note else on_screen)(line.words, screen)
        if how == "above":
            return say(NO_MATCH, f"that line hangs under another one in {line.file}, and that one isn't shown", line.words)
        if not how:
            return say(NO_MATCH, f"the words on screen aren't the ones in {line.file} line {line.line}", line.words)
        if how == "part":
            return say(MATCH, f"one sentence of a longer {'note' if line.note else 'message'}")
    return say(MATCH)
