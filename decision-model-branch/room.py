"""Room on the graphics card. Winter's two small models go on it first, then Qwen gets what's left.

Ollama keeps Qwen on the card for 30 minutes after his last answer. If all of him is still there when Winter starts,
the small models don't fit ("CUDA out of memory") and she starts without your messages. So then he's taken off first. He's back in about 5 seconds.
"""
import subprocess
import time

NEED = 3e9                                                   # bytes: the two small models, and some room to work


def free():
    """Bytes free on the card, or None if there's no card."""
    import torch
    return torch.cuda.mem_get_info()[0] if torch.cuda.is_available() else None


def stop(name):
    subprocess.run(["ollama", "stop", name], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15, check=True)


def unload(names, client=None, stop=stop):
    """Takes these models off the card, if they're on it. Any other model stays. Gives the ones it took off."""
    if client is None:
        import ollama
        client = ollama.Client(timeout=15)
    on = {str(m.get("model") or m.get("name")) for m in client.ps()["models"]}
    out = sorted(on & set(names))
    for name in out:
        stop(name)
    return out


def make(names, client=None, left=free, wait=10, pause=0.25, stop=stop):
    """Before Winter loads anything. True = Qwen was taken off. A problem here never stops her."""
    try:
        now = left()
        if now is None or now >= NEED or not unload(names, client, stop):
            return False
        end = time.time() + wait
        while left() < NEED and time.time() < end:           # it takes a moment before the card is really empty
            time.sleep(pause)
        return True
    except Exception:
        return False
