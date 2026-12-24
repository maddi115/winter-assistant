"""K7 - math. Small models get sums wrong, a calculator doesn't."""
import ast
import operator
import re

ADDRESS, NEEDS, TRY = "K7", True, "k7 15% of 230"
SAYS = "a calculation with numbers (needs the calculation)"

OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.Mod: operator.mod,
       ast.Pow: operator.pow, ast.USub: operator.neg, ast.UAdd: operator.pos}
START = re.compile(r"^(?:so |ok |okay |hey |yo )?(?:what is|whats|what's|how much is|calculate|solve|compute|work out)?\s*")
SAID = [(r"(?<=\d),(?=\d{3}\b)", ""), (r"\$", ""), (r"(\d+(?:\.\d+)?)\s*(?:%|percent) (?:off|off of) (\d+(?:\.\d+)?)", r"(\2-\2*\1/100)"),
        (r"(\d+(?:\.\d+)?)\s*(?:%|percent) of ", r"\1/100*"), (r"\bplus\b", "+"), (r"\bminus\b", "-"), (r"\b(?:times|multiplied by)\b|×", "*"),
        (r"(?<=\d)\s*x\s*(?=\d)", "*"), (r"\b(?:divided by|over)\b|÷", "/"), (r"\bto the power of\b|\^", "**"), (r"\bsquared\b", "**2")]


def expression(text):
    """'what's 15% of 230?' -> '15/100*230', or None if it isn't only a sum."""
    s = START.sub("", " ".join(text.lower().split()).rstrip("?!=. "))
    for a, b in SAID:
        s = re.sub(a, b, s)
    if not re.fullmatch(r"[\d\s.+\-*/()%]+", s) or not re.search(r"\d\s*[)]*\s*(?:\*\*|[+\-*/%])\s*[(]*\s*-?\d", s):
        return None
    return s.strip() if not re.fullmatch(r"\d{1,4}\s*[-/]\s*\d{1,2}\s*[-/]\s*\d{1,4}", s.strip()) else None      # a date


def work_out(node):
    if isinstance(node, ast.Expression):
        return work_out(node.body)
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return node.value
    if isinstance(node, ast.UnaryOp) and type(node.op) in OPS:
        return OPS[type(node.op)](work_out(node.operand))
    if isinstance(node, ast.BinOp) and type(node.op) in OPS:
        a, b = work_out(node.left), work_out(node.right)
        if isinstance(node.op, ast.Pow) and (abs(b) > 100 or abs(a) > 1e6):
            raise ValueError("that number is too big for me")
        return OPS[type(node.op)](a, b)
    raise ValueError("I can only do sums with numbers")


def match(q, text, before):
    return text.strip() if expression(text) else None


def run(kit, about):
    from toolbox.box import Out
    e = expression(about)
    if not e:
        return Out(("I can only do sums with numbers, like 15% of 230.",), source="calculator")
    try:
        r = work_out(ast.parse(e, mode="eval"))
    except ZeroDivisionError:
        return Out(("You can't divide by zero.",), source="calculator")
    except (ValueError, SyntaxError, OverflowError) as err:
        return Out((f"I can't work that out: {str(err)[:60]}.",), source="calculator")
    r = round(r, 6)
    return Out((f"{e} = {int(r):,}" if r == int(r) else f"{e} = {r:,}",), source="calculator")
