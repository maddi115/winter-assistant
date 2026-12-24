"""P3 - Span-02 (Respan) picks. It's a decision model: it can't write at all. It gives every line a %, and "none" is a choice too.

It can also check the lines of an answer (H4): one question with 4 choices for every line, all in one go.
"""
import re

from picker.P2_minimax import _trouble, post

NAME, KEY, URL = "Span-02", "RESPAN_API_KEY", "https://gateway.respan.ai/api/v1/systemone"
JOBS = ("line", "check")                                               # a tool also needs words picked from your message. Qwen does that
PRICE = (0.01, 0.0)
ALSO, MOST = 0.25, 3                                             # a second line counts too if it gets this much


def ask(key, messages, schema, job, send=post):
    user = messages[-1]["content"]
    lines = dict(re.findall(r"^\[(\d+)\] (.*)$", user, re.M))
    head = user[:user.index("\n\n[1] ")] if "\n\n[1] " in user else user
    task = messages[0]["content"].split("\n")[0]
    if job == "check":
        return _check(key, lines, head, send)
    d = send(URL, key, {"model": "span-02", "state": {"task": task, "asked": head}, "questions": {"pick": {
        "type": "choice", "instructions": "Which line answers it best? A line that only has the same topic doesn't answer it. If none does, pick none.",
        "criteria": lines | {"none": "None of these lines fits"}}}})
    try:
        p = d["answers"]["pick"]["probabilities"]
        best = sorted(((float(x), k) for k, x in p.items() if k in lines or k == "none"), reverse=True)
        used = (int((d.get("usage") or {}).get("input_tokens", 0)), 0)
        if not best:
            raise KeyError
    except (KeyError, TypeError, ValueError, AttributeError):
        raise _trouble("its answer made no sense") from None
    if best[0][1] == "none":
        return {"pick": []}, used
    return {"pick": [int(k) for n, (x, k) in enumerate(best) if k != "none" and (n == 0 or x >= ALSO)][:MOST]}, used


def _check(key, lines, head, send):
    """Every line gets its own question, with the 4 choices from H4."""
    from S5_pick import GRADES
    ask = {f"line{n}": {"type": "choice", "instructions": f'Someone sees this chat line as the answer. What is it? The line: "{x}"', "criteria": {str(k): v for k, v in GRADES.items()}}
           for n, x in lines.items()}
    d = send(URL, key, {"model": "span-02", "state": {"asked": head}, "questions": ask})
    try:
        said = [max(d["answers"][f"line{n}"]["probabilities"].items(), key=lambda x: float(x[1]))[0] for n in lines]
        return {"check": [int(x) for x in said]}, (int((d.get("usage") or {}).get("input_tokens", 0)), 0)
    except (KeyError, TypeError, ValueError, AttributeError):
        raise _trouble("its answer made no sense") from None
