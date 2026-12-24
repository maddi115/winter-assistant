"""P2 - MiniMax M3 picks. Thinking is off, and its answer may only be numbers.

One question with 6 lines is about 400 tokens. The key is only ever sent to MiniMax itself.
"""
import json
import re
import urllib.error
import urllib.request

NAME, KEY, URL = "MiniMax M3", "MINIMAX_API_KEY", "https://api.minimax.io/v1/chat/completions"
JOBS = ("line", "tool", "check")
PRICE = (0.30, 1.20)                                             # dollars for 1M tokens, in and out (December 2026)
MOST = 60                                                        # tokens in an answer. There's no room for a story
WAIT = 20
SAYS = {1004: ("the key isn't right", True), 1008: ("there are no credits left", True), 2013: ("it didn't understand the question", True), 1002: ("it's too busy", False)}


def _trouble(*a):
    from picker.P1_choose import Trouble
    return Trouble(*a)


class _NoDetour(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):                         # never carry the key to another address
        return None


def post(url, key, body, wait=WAIT):
    """The answer as a dict. Every problem becomes a short reason, and the key is never in it."""
    req = urllib.request.Request(url, json.dumps(body).encode(), {"Authorization": f"Bearer {key}", "Content-Type": "application/json", "User-Agent": "winter/10"})
    try:
        with urllib.request.build_opener(_NoDetour).open(req, timeout=wait) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        raise _trouble(*{401: ("the key isn't right", True), 403: ("the key may not do this", True), 402: ("there are no credits left", True), 429: ("it's too busy", False),
                         504: ("it took too long", False)}.get(e.code, (f"it answered with error {e.code}", 400 <= e.code < 500))) from None
    except ValueError:
        raise _trouble("its answer made no sense") from None
    except OSError:
        raise _trouble("no internet, or it didn't answer") from None


def ask(key, messages, schema, job, send=post):
    """(what it said, (tokens in, tokens out))"""
    d = send(URL, key, {"model": "MiniMax-M3", "messages": messages, "thinking": {"type": "disabled"}, "max_completion_tokens": MOST})
    code = (d.get("base_resp") or {}).get("status_code", 0)
    if code:
        raise _trouble(*SAYS.get(code, (f"it answered with error {code}", False)))
    return read(d)


def read(d):
    """The numbers in an answer: (what it said, (tokens in, tokens out)). Every word around them is thrown away."""
    try:
        text = d["choices"][0]["message"]["content"] or ""
    except (KeyError, IndexError, TypeError):
        raise _trouble("its answer made no sense") from None
    u = d.get("usage") or {}
    used = (int(u.get("prompt_tokens") or u.get("total_tokens") or 0), int(u.get("completion_tokens") or 0))
    for x in reversed(re.findall(r"\{[^{}]*\}", text)):
        try:
            return json.loads(x), used
        except ValueError:
            pass
    return {}, used
