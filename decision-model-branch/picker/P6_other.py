"""P6 - your own choice of picker: any service that works like OpenAI's (OpenRouter, Groq, DeepSeek, Mistral, LM Studio and many more).

You set it up in the chat with /picker: the address, the model, the key and the price. Only numbers can come back, like from every picker.
"""
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

GUESS = (5.0, 25.0)                                              # dollars for 1M tokens if you don't know the price. High, so the daily limit stays safe
MOST = 60                                                        # tokens in an answer


def address(text):
    """The full address, or "" if it can't be one. Only https, or your own computer."""
    text = text.strip().strip("\"'").rstrip("/")
    if text and "://" not in text:
        text = "https://" + text
    try:
        u = urlsplit(text)
        host = (u.hostname or "").lower()
        port = u.port                                            # breaks if it isn't a number
    except ValueError:
        return ""
    home = host in ("localhost", "127.0.0.1", "::1")
    if u.scheme not in ("https", "http") or (u.scheme == "http" and not home) or not host or (port is None and not home and "." not in host) or u.username or u.query or u.fragment:
        return ""
    return text if text.endswith("/chat/completions") else text + ("/chat/completions" if re.search(r"/v\d+\w*$|/openai$|/api$", u.path) else "/v1/chat/completions")


def price(text):
    """"0.3 1.2" -> [0.3, 1.2]. Anything else = a high guess"""
    found = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", text.replace(",", "."))]
    return found[:2] if len(found) >= 2 else list(GUESS)


class Other:
    """Looks like P2_minimax to the rest of Winter, with the address and the model from picker.json."""
    KEY, JOBS = "OTHER_API_KEY", ("line", "tool", "check")

    def __init__(self, file):
        self.file = Path(file)

    @property
    def set(self):
        """{"url", "model", "price"}, or {} if it isn't set up"""
        try:
            d = json.loads(self.file.read_text(encoding="utf-8")).get("other") or {}
            return d if d.get("url") and d.get("model") else {}
        except (OSError, ValueError, AttributeError):
            return {}

    @property
    def NAME(self):
        return str(self.set.get("model") or "Other").split("/")[-1][:40]

    @property
    def URL(self):
        return self.set.get("url", "")

    @property
    def PRICE(self):
        try:
            a, b = (float(x) for x in self.set["price"])
            return (a, b) if a >= 0 and b >= 0 else GUESS
        except (KeyError, TypeError, ValueError):
            return GUESS

    def ask(self, key, messages, schema, job, send=None):
        """(what it said, (tokens in, tokens out))"""
        from picker.P2_minimax import _trouble, post, read
        send, d = send or post, self.set
        if not d or not address(d["url"]):
            raise _trouble("it isn't set up yet", True)
        body = {"model": d["model"], "messages": messages}
        try:
            got = send(d["url"], key, body | {"temperature": 0, "max_tokens": MOST})
        except Exception as e:
            if "error 400" not in str(e):
                raise
            got = send(d["url"], key, body | {"max_completion_tokens": MOST})       # some want the new name, and no temperature
        return read(got)


class Try(Other):
    """The same, for something you just typed in and that isn't saved yet."""
    def __init__(self, what):
        self.what = what

    @property
    def set(self):
        return self.what
