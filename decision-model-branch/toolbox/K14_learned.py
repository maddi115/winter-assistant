"""K14 - what she learned from your files (wither-storm/). One tool that opens all the tools she made herself.

It only steps in when she has a topic about your question. Otherwise everything goes the way it always went.
"""
import re
import sys

ADDRESS, NEEDS = "K14", True
SAYS = "one thing you can do, from what she learned in your files"
TRY = "k14 what should i do about my photo idea"
ASK = re.compile(r"^(?:so |ok |hey |winter |well )*(?:should i\b|what (?:should|can|could) i do (?:about|with|for|next)\b|what(?:s| is) (?:the|my) next step\b|what (?:did|have) you learn(?:ed)?\b.*\babout\b)")


def _storm():
    from paths import ROOT
    folder = str(ROOT / "wither-storm")
    if folder not in sys.path:
        sys.path.append(folder)
    import storm
    return storm


def match(q, text, before):
    if not ASK.search(q):
        return None
    try:
        return text if _storm().knows_about(text) else None
    except Exception:                                         # her folder isn't there: Winter works like before
        return None


def run(kit, about):
    from toolbox.box import Out
    storm = _storm()
    boss = storm.Boss(kit.config, kit.log)
    return Out(tuple(storm.answer(boss.run("ask", asked=about))), source="your own lines, in wither-storm/what_I_learned")
