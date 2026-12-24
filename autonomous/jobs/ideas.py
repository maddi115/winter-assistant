"""Ideas: an old idea of yours from your chat messages, that she hasn't brought up yet. Your notes aren't used."""
import ideas as finder
import words
from A4_check import HARD
from transport.classify import private_pattern

NAME, EVERY = "ideas", 6
MOST = 3


def look(world):
    used, hidden = set(world.state.get("used", {}).get(NAME, [])), private_pattern(list(world.config.private_topics))
    return [m for m in finder.find(world.messages) if m.addr and m.addr not in used and not HARD.search(m.text) and not (hidden and hidden.search(m.text))]


def do(world, found):
    from jobs import Note, quote
    show = found[:MOST]
    return Note(f"{words.count(len(show), 'idea')} you had" if len(show) > 1 else "An idea you had", [f"{m.day}  {quote(m)}" for m in show],
                [(m.addr, m.text) for m in show], used=[m.addr for m in show])
