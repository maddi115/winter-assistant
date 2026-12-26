"""K13 - what the pickers did: who picked, which address, how many tokens, and what it cost."""
import re

ADDRESS, NEEDS = "K13", False
SAYS = "the history of what the AI picked, and what it cost"

ASK = re.compile(r"^(?:(?:show|open)(?: me)? )?(?:the |your |ur )?(?:pick(?:er|s|ing)? history|history of (?:your |the )?picks|picks)$|"
                 r"\bwhat (?:did|has) (?:the (?:picker|ai)|minimax|span|qwen) (?:pick|picked|do|done|cost)\b|\bhow much (?:did|has) (?:the picker|minimax|span) cost\b")


def match(q, text, before):
    return "" if ASK.search(q) else None


def money(x):
    return "free" if not x else f"${x:.5f}" if x < 0.01 else f"${x:.2f}"


def run(kit, about):
    from toolbox.box import Out
    from words import count
    rows, sums = kit.log.picks() if kit.log else [], kit.log.picks_total() if kit.log else {}
    if not rows:
        return Out(("Nothing was picked yet. Ask me something first.",), source="the pick history")
    lines = ["The last picks:"]
    for r in rows:
        check = r["job"] == "check"
        silent = r["why"] and r["who"] != "Qwen"             # the online one was asked, and nothing came
        at = "wrote or picked for the wither storm" if r["job"] == "storm" else "no answer" if silent else (", " if check else " ").join(r["addresses"]) or ("no tool" if r["job"] == "tool" else "couldn't tell" if check else "none of them")
        lines.append(f"  {r['time'][5:16]}  {r['who']} {'checked' if check else '→'} {at}" + (f"   from {count(r['offered'], 'line')}" if r["offered"] and not check else "") + (f" · {r['tokens']} tokens · {money(r['cost'])}" if r["tokens"] else ""))
        lines.append(f"      {r['question']}" + (f"   ({'' if silent else 'Qwen, because '}{r['why']})" if r["why"] and r["why"] != "you chose Qwen" else ""))
    lines += ["All together:"] + [f"  {who}: {n} pick{'' if n == 1 else 's'}, {t:,} tokens, {money(c)}" for who, (n, t, c) in sorted(sums.items())]
    return Out(tuple(lines), source="the pick history")
