"""Neon highlights in the terminal.

  neon pink      = pulled from a memory vessel (memory.txt / system.txt)
  neon green     = your own words from imported chat data
  rainbow        = the AI's own words (no evidence / general chat / a ✨ one-line summary of your quotes)

Colors only show in a real terminal; saved history and files stay plain text.
"""
import re
import sys

PINK = "\033[1;38;2;255;16;240m"    # #FF10F0
GREEN = "\033[1;38;2;57;255;20m"    # #39FF14
DIM = "\033[2m"
RESET = "\033[0m"
ENABLED = sys.stdout.isatty()


def pink(s: str) -> str:
    return f"{PINK}{s}{RESET}" if ENABLED else s


def green(s: str) -> str:
    return f"{GREEN}{s}{RESET}" if ENABLED else s


def dim(s: str) -> str:
    return f"{DIM}{s}{RESET}" if ENABLED else s


def strip(s: str) -> str:
    return re.sub(r"\033\[[0-9;]*m", "", s)


def _gradient(s: str, color_at) -> str:
    if not ENABLED or not s:
        return s
    n = max(1, len(s) - 1)
    out = []
    for i, ch in enumerate(s):
        if ch.isspace():
            out.append(ch)
            continue
        r, g, b = color_at(i / n)
        out.append(f"\033[1;38;2;{r};{g};{b}m{ch}")
    return "".join(out) + RESET


def rainbow(s: str) -> str:
    """The AI's own words."""
    import colorsys
    def at(t):
        r, g, b = colorsys.hsv_to_rgb(t * 0.85, 0.75, 1.0)
        return int(r * 255), int(g * 255), int(b * 255)
    return _gradient(s, at)


def blue(s: str) -> str:
    """The AI summarizing YOUR words."""
    def at(t):
        return int(30 + 20 * t), int(110 + 145 * t), 255     # deep blue -> cyan
    return _gradient(s, at)


def gold(s: str) -> str:
    """The AI summarizing YOUR words (gold, so it never looks like the graph's blue dither)."""
    def at(t):
        return 255, int(170 + 60 * t), int(20 + 60 * t)     # amber -> light gold
    return _gradient(s, at)


def pipeline(debug: dict, stability_min: float, confidence_min: float, route: str) -> str:
    """One dim line: how the answer was found (embeddings, both searches, probability stasis)."""
    fb = debug.get("found_by")
    if not fb and "stability" not in debug:
        return ""
    parts = [dim("embeddings")]
    if fb:
        parts.append(vector_mark(f" vector {fb['vector']} ") + dim(" · ") + gradient_mark(f"gradient {fb['gradient']}")
                     + dim(f" · both {fb['both']} (top {fb['top']})"))
    if "stability" in debug:
        st, cf = debug["stability"], debug["confidence"]
        parts.append(stasis_mark(f" stasis stability {st:.2f} {'✓' if st >= stability_min else '✗'} · "
                                 f"confidence {cf:.2f} {'✓' if cf >= confidence_min else '✗'} "))
    parts.append(dim(route))
    return "\n   " + dim("🔍 ") + dim(" → ").join(parts)


# ---------------------------------------------------------------- the green answer's three retrieval methods
BAYER = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]
NEON_RED = [(150, 0, 20), (210, 0, 40), (255, 20, 60), (255, 60, 90), (255, 110, 130)]       # vector search
LIGHT_ORANGE = [(255, 170, 90), (255, 185, 110), (255, 200, 130), (255, 215, 155), (255, 230, 180)]  # stasis


def _dither(s: str, palette, row: int = 0) -> str:
    """Background ordered dither (4x4 Bayer), left -> right through the palette."""
    if not ENABLED or not s:
        return s
    n, out = max(1, len(s) - 1), []
    for i, ch in enumerate(s):
        t = i / n * (len(palette) - 1)
        base, frac = int(t), t - int(t)
        step = frac > (BAYER[row % 4][i % 4] + 0.5) / 16
        c = palette[min(base + step, len(palette) - 1)]
        fg = "10;5;15" if 0.3 * c[0] + 0.6 * c[1] + 0.1 * c[2] > 110 else "255;245;245"
        out.append(f"\033[48;2;{c[0]};{c[1]};{c[2]}m\033[38;2;{fg}m{ch}")
    return "".join(out) + RESET


def vector_mark(s: str) -> str:
    """Vector search (meaning): neon red, dithered."""
    return _dither(s, NEON_RED)


def gradient_mark(s: str) -> str:
    """Gradient search (rare words): purple gradient."""
    def at(t):
        return int(120 + 100 * t), int(40 + 60 * t), 255          # deep violet -> light purple
    return _gradient(s, at)


def stasis_mark(s: str) -> str:
    """Probability stasis (rerank + gate): light orange, dithered."""
    return _dither(s, LIGHT_ORANGE)



def _short(text: str, n: int = 70) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= n else text[:n - 3] + "..."


def retrieval_block(debug: dict, stability_min: float, confidence_min: float) -> str:
    """What each of the green answer's three methods found BY ITSELF (display only, never saved)."""
    if not any(debug.get(k) for k in ("vector_top", "gradient_top", "stasis_top")):
        return ""
    lines = []
    if debug.get("vector_top"):
        lines.append("   " + vector_mark(" vector ") + dim("    by meaning"))
        lines += [f"      {i}. {dim(format(s, '.2f'))}  {_short(t)}" for i, (t, s) in enumerate(debug["vector_top"], 1)]
    if debug.get("gradient_top"):
        lines.append("   " + gradient_mark("gradient") + dim("    by rare words"))
        lines += [f"      {i}. {dim(format(s, '.2f'))}  {_short(t)}" for i, (t, s) in enumerate(debug["gradient_top"], 1)]
    if debug.get("stasis_top"):
        st, cf = debug.get("stability", 0), debug.get("confidence", 0)
        ok = st >= stability_min and cf >= confidence_min
        lines.append("   " + stasis_mark(" stasis ") + dim(f"    checked the top {len(debug['stasis_top'])} after merging · "
                                                       f"stability {st:.2f} · confidence {cf:.2f} · "
                                                       + ("PASS" if ok else "FAIL → idk")))
        lines += [f"      {i}. {dim(format(s, '.2f'))}  {_short(t)}" for i, (t, s) in enumerate(debug["stasis_top"], 1)]
    return "\n" + "\n".join(lines)
