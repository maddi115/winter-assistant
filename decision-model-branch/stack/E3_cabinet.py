"""E3 - your cabinet: localjev's fact drawers. "games.json" knows that valorant is a game, so it finds messages a search can't.

The drawer is picked by your code (retrieval/cabinet_system.py). A fact is only used to FIND your real messages.
"""


def look(brain, t, off=()):
    if "cabinet" not in off and brain.cabinet.ready:
        brain.cabinet.link(t)


def drawer(brain, question):
    """(the name of the drawer that fits, its facts), or ("", [])"""
    return brain.cabinet.facts(question) if brain.cabinet.ready else ("", [])
