"""Colors, signs, folding and the welcome box. Pink is her color, green is your own real words, everything else is quiet grey."""
import re
import shutil
from datetime import datetime

import pink
from core import colors
from test_stack.progress import RESET, _fg, pink_at

SOFT, YELLOW, RED, GOOD = "\033[38;5;245m", "\033[38;5;221m", "\033[38;5;203m", "\033[38;5;114m"
WIDEST = 110                                                 # longer lines are hard to read, also in a very wide window
SGR = re.compile(r"\033\[[0-9;]*m")

CAT = ["#..........#", "##........##", "############", "############", "##.######.##", "############", ".####..####.", "..########.."]


def width():
    return min(WIDEST, max(30, shutil.get_terminal_size((90, 30)).columns - 1))


def tint(color, text):
    return f"{color}{text}{RESET}" if colors.ENABLED and text else text


def soft(text):
    return tint(SOFT, text)


def hot(text, bold=True):
    return tint(("\033[1m" if bold else "") + _fg((255, 60, 180)), text)


def size(text):
    return sum(map(pink.wide, SGR.sub("", text)))


def wrap(text, room):
    """Break at spaces, never in the middle of a word unless it's longer than a line. Colors go on over the line break."""
    out = []
    for line in text.split("\n"):
        lead = re.match(r" *", SGR.sub("", line)).group()
        cur, on, first = "", "", True
        for word in re.findall(r"\s+|\S+", line):
            while size(word) > room:                         # a very long link
                cut, used, plain = 0, 0, re.findall(r"\033\[[0-9;]*m|.", word)
                for cut, ch in enumerate(plain):
                    used += size(ch)
                    if used > room - size(cur):
                        break
                out.append(cur + "".join(plain[:cut]) + (RESET if on else ""))
                word, cur, first = "".join(plain[cut:]), on, False
            if size(cur) + size(word.rstrip()) > room and size(cur) > len(lead):
                out.append(cur.rstrip() + (RESET if on else ""))
                cur, first, word = on + lead, False, word.lstrip()
            cur += word
            for s in SGR.findall(word):
                on = "" if s in (RESET, "\033[m") else on + s
        out.append(cur.rstrip())
    return out


def hang(sign, text, room=None):
    """The sign in front, and every next line starts under the first word."""
    n = size(sign)
    lines = wrap(text, (room or width()) - n)
    return "\n".join([sign + lines[0]] + [" " * n + x if x else "" for x in lines[1:]])


def cat():
    """Two rows of dots in every line, in the same dithered pink as her bar."""
    out = []
    for y in range(0, len(CAT), 2):
        line = ""
        for x, (a, b) in enumerate(zip(CAT[y], CAT[y + 1])):
            shade = lambda row: _fg(pink_at(0.25 + 0.6 * x / 11, x, row))
            line += " " if a + b == ".." else (shade(y) + "▀" if b == "." else shade(y + 1) + "▄" if a == "." else
                                               shade(y) + "\033[48;2;%d;%d;%dm" % pink_at(0.25 + 0.6 * x / 11, x, y + 1) + "▀") + RESET
        out.append(line if colors.ENABLED else colors.strip(line))
    return out


def box(rows, room=None):
    """A thin box around these lines."""
    room = min(room or 64, width())
    out = [soft("╭" + "─" * (room - 2) + "╮")]
    for r in rows:
        r = r if size(r) <= room - 4 else pink.fit(colors.strip(r), room - 4)
        out.append(soft("│") + " " + r + " " * (room - 3 - size(r)) + soft("│"))
    return "\n".join(out + [soft("╰" + "─" * (room - 2) + "╯")])


def welcome(name, facts):
    """facts = up to three short lines next to the cat."""
    if width() < 64:
        return box([hot(name)] + [soft(x) for x in facts])
    room = min(width(), max([64] + [size(x) + 19 for x in facts]))         # 12 for the cat, 3 next to it, 4 for the box. It grows with what's in it
    side = [hot(name)] + [soft(x if size(x) <= room - 19 else pink.fit(x, room - 19)) for x in facts]
    return box([a + "   " + b for a, b in zip(cat(), side + [""] * 4)], room)


def you(text):
    """What you typed, on a soft grey line."""
    lines = wrap(text, width() - 3)
    if not colors.ENABLED:
        return "\n".join(("> " if n == 0 else "  ") + x for n, x in enumerate(lines))
    return "\n".join("\033[48;5;236m\033[38;5;255m" + (" \033[38;2;255;60;180m❯\033[38;5;255m " if n == 0 else "   ") + x + " " * (width() - 3 - size(x)) + RESET
                     for n, x in enumerate(lines))


# ---------------------------------------------------------------- folding: the answer stays, the evidence goes into one line
TIMER = re.compile(r"\n*⏱️?\s+([\d.]+)s([^\n]*)\n?")
DAY = re.compile(r"\b(20\d\d-\d\d-\d\d)\b")


def nice_day(day):
    d = datetime.strptime(day, "%Y-%m-%d")
    return f"{d:%b} {d.day}, {d.year}"


def fold(text):
    """(answer, one short line about it or "", the rest)"""
    text = text.strip("\n")
    m = TIMER.search(text)
    if not m:
        return text, "", ""
    answer, rest = text[:m.start()], text[m.end():].strip("\n")
    chat = re.search(r"\n(?:\s|\033\[[0-9;]*m)*(?:🧵|\[\d+\] \S+ · \d{4}-\d\d-\d\d)", answer)
    if chat:                                                 # the chat around each line
        answer, rest = answer[:chat.start()], answer[chat.start():].strip("\n") + "\n\n" + rest
    plain, bits = colors.strip(rest), []
    if "✅ proven" in plain:
        bits.append(tint(GOOD, "✓ proven"))
    elif "🟡 best pick" in plain:
        bits.append(tint(YELLOW, "○ best pick"))
    elif "🟡 not proven" in plain:
        bits.append(tint(YELLOW, "○ not proven"))
    elif "🛑" in plain:
        bits.append(tint(RED, "✗ not sure"))
    source = re.search(r"✅ proven: (.+)", plain)
    if source and "🔧" in plain:
        bits.append(source[1].strip())
    lines = len(re.findall(r"^   \[\d\]\s+0x", plain, re.M))
    if lines:
        bits.append("1 of your lines" if lines == 1 else f"{lines} of your lines")
    said = re.search(r"your real words from (\S+)", plain)
    if said:
        bits.append("your words" + (f", {nice_day(said[1])}" if DAY.fullmatch(said[1]) else ""))
    if "🩹 healed" in plain:
        bits.append("healed")
    bits.append(f"{m[1]}s")
    hint = next((x.strip() for x in plain.split("\n") if "I only know what you said" in x), "")
    dot = soft(" · ")
    one = dot.join(b if "\033" in b else soft(b) for b in bits)
    return answer.strip("\n"), one + (soft("\n" + hint) if hint else ""), rest


def answer(text, sign="●"):
    return hang(hot(sign, False) + " ", text)


def under(text):
    """The small line under an answer."""
    return hang(soft("  ⎿  "), text)


def rule(words=""):
    line = "─" * max(3, width() - (size(words) + 4 if words else 0))
    return soft(f"── {words} " + line if words else line)
