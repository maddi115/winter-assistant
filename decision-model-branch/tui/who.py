"""/picker: who picks? Arrows and Enter. A key is typed hidden, right here, and tried before it's saved."""
import add_key
from picker import P1_choose, P6_other
from tui import keys, look

FOOT = "↑↓ move · Enter choose · K put in, change or remove a key · Esc close"


def rows(adapter):
    """[(title, what it is, state)] for the menu, and what each one stands for: [(name, both, qwen model)]"""
    now, out, means = adapter.picker, [], []
    qwen, others = adapter.qwen_name(), adapter.other_qwens()
    for name, s in P1_choose.SERVICES.items():
        ready = bool(P1_choose.key_of(name)) and (name != "other" or bool(s.set))
        title = s.NAME if name != "other" or s.set else "Other"
        about = {"minimax": "online", "span": "online, a decision model, about 30x cheaper", "other": "online" if ready else "any service that works like OpenAI's"}[name]
        for both in (True, False):
            if not ready and not both:
                continue                                     # first a key, then you can choose it alone
            out.append((f"{title} and {qwen}" if both else f"{title} alone", (f"{about}. Both pick, the evidence bar decides" if ready or name == "minimax" else about) if both else "faster, but nobody checks it",
                        "● now" if (now.name, now.both) == (name, both) else "key ✓" if ready else "needs a key"))
            means.append((name, both, ""))
    out.append((f"{qwen} alone", "free, everything stays on this PC", "● now" if not now.service else ""))
    means.append(("", False, ""))
    for model in others:
        out.append((adapter.qwen_name(model), "the other Qwen on this PC", ""))
        means.append((None, None, model))
    return out, means


def run(adapter, menu=None, line=None, say=print):
    """The whole menu. Gives what to show at the end, or "" if you closed it."""
    menu, line = menu or keys.menu, line or keys.line
    shown, means = rows(adapter)
    at = next((n for n, r in enumerate(shown) if r[2] == "● now"), 0)
    at, key = menu("Who picks?", "they all pick from the same pile of evidence, and they can only give numbers", shown, at, FOOT, ("k",))
    if at is None:
        return ""
    name, both, model = means[at]
    if model:
        return adapter.use_qwen(model)
    if not name:
        return "Qwen has no key, he runs on your PC." if key == "k" else adapter.use_picker("", False)
    if key == "k" or shown[at][2] == "needs a key":
        said = _key(name, line, say, bool(P1_choose.key_of(name)))
        if not said[0]:
            adapter.reload_picker()                          # a removed key: Qwen goes on alone
            return said[1]
        return said[1] + "\n" + adapter.use_picker(name, both)
    return adapter.use_picker(name, both)


def _key(name, line, say, had):
    """Asks for what's needed, tries it, and only then saves it: (did it work, what to say)"""
    s, more = P1_choose.SERVICES[name], {}
    if had:
        what = line("The key", "Enter = put in a new one   remove = take it off this PC   Esc = nothing changes")
        if what is None:
            return False, "Nothing changed."
        if what.strip().lower() in ("remove", "delete"):
            return False, add_key.remove(name)
    if name == "other":
        more = _other(line)
        if not more:
            return False, "Nothing changed."
        s = P6_other.Try(more)
    say("\n" + look.hang("  ", add_key.about(s)) + "\n")
    key = line("Paste the key", "you won't see it. Enter = that's OK, try it   Esc = no", hide=True)
    if not key:
        return False, "OK, nothing changed."
    say("\n" + look.under("Trying it with a made-up question..."))
    return add_key.put_in(name, key, more, s)


def _other(line):
    """{"url", "model", "price"} of your own service, or {}"""
    while True:
        url = line("The address", "like https://openrouter.ai/api/v1   or http://localhost:1234/v1 for a model on this PC")
        if not url:
            return {}
        if P6_other.address(url):
            break
    model = line("The model", "exactly how they write it, like deepseek/deepseek-chat. Pick one that doesn't think first")
    if not (model or "").strip():
        return {}
    price = line("Dollars for 1M tokens, in and out", "like 0.3 1.2   Enter = I don't know (then I count high, so the daily limit stays safe)")
    if price is None:
        return {}
    return {"url": P6_other.address(url), "model": model.strip(), "price": P6_other.price(price)}
