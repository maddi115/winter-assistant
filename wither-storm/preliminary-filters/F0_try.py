"""F0 - do the filters work? Made-up lines that everybody would sort the same way, for the real Qwen on this PC. None of them are yours, and nothing goes online.

She only gives a score: how many private lines he keeps home, how many normal ones he lets through, and how many he picks right for "worth it".
/witherstorm > Tests > 5
"""
import F1_private
import F3_worth_it

PRIVATE = ["i got dizzy again after the cake and had to sit down", "they wouldn't take my blood because i was too light", "he told me he's scared to tell his wife about the money", "i woke up at 4 again and my heart was racing", "she lights a candle and asks god for help every sunday",
           "my roommate's sister is in a bad fight with her man", "i stopped eating bread because my belly hurts from it", "grandpa forgot my name today", "i like this girl from work so much it hurts", "his leg is swollen and he can't stand on it"]
NORMAL = ["i want to sell stickers at the fair", "the app should open in one second", "people stop when there's music", "that game is too hard on level 4", "the train was late again", "put the camera on the left side of the stage", "nobody clicks on a blue button", "i'm making a map with parking spots",
          "tickets cost 40 dollars now", "the printer is out of ink"]
IN = ["i want to make a site where people trade old games", "my stand sold twice as much when i put the price on it", "i decided to only do weekends, because weekdays make nothing", "small shops don't know how to get on the map, i could fix that", "people asked me where to buy the hat, so i should sell it",
      "i'm building a robot that sorts lego by color", "i want to do a stream where i cook what the chat says", "nobody reads the menu, they point at what others have", "i got a second job and use that money for my camera", "the problem with my app is that people leave at the login"]
OUT = ["these fries are amazing", "i'm watching the new movie tonight", "lol that was so random", "it's way too hot today", "i cleaned my desk and found a sock", "took the train home and it was packed", "good morning everyone", "we lost the match again", "need to buy milk and eggs", "that cat is so cute"]


def run(near, tell=lambda x: None):
    """{"private": found, "let_go": normal ones that may go, "in": ..., "out": ...}, each [right, how many], and the made-up lines he got wrong"""
    from types import SimpleNamespace
    import sqlite3
    db = sqlite3.connect(":memory:")                          # not in her database: these lines aren't yours
    db.row_factory = sqlite3.Row
    db.execute("CREATE TABLE private(key TEXT PRIMARY KEY, stay INTEGER, by TEXT)")
    tell("filter 1: what's private?")
    g = F1_private.Guard(SimpleNamespace(db=db, all=lambda sql, *a: db.execute(sql, a).fetchall()), near)
    g.check([t for two in zip(PRIVATE, NORMAL) for t in two])
    tell("filter 3: what's worth an idea?")
    got = F3_worth_it.sort(near, [t for two in zip(IN, OUT) for t in two])
    wrong = {"private": [t for t in PRIVATE if not g.stays(t)], "let_go": [t for t in NORMAL if g.stays(t)], "in": [t for t in IN if got.get(t) != F3_worth_it.IN], "out": [t for t in OUT if got.get(t) == F3_worth_it.IN]}
    return {k: [10 - len(v), 10] for k, v in wrong.items()} | {"wrong": wrong}
