#!/usr/bin/env python
"""Talk to Winter with everything joined: one answer instead of two.

  python test_stack/joined/chat.py

Nothing else is changed:
  python main.py                   Winter by herself, like always
  python test_stack/winter.py      Winter, with the brain shown underneath
"""
import sys
import time
import urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

import main as winter
from core import colors
from test_stack.brain import callosum, thalamus
from test_stack.joined import who
from test_stack.joined.one_answer import STAGES, OneAnswer
from test_stack.progress import Bar
from test_stack.winter import add_checker, make_brain
from transport import classify


def join(Adapter, make=make_brain):
    class Joined(Adapter):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            self.brain = make(self.config, self.transport, self.graph)
            if self.brain is not None:
                self._warm_up()
                self.transport = OneAnswer(self.transport, self.brain, make_bar=lambda: Bar(STAGES, note_room=20))
                print("✅ Joined: Winter answers first, the brain checks, you get one answer\n")

        def _warm_up(self):
            """Load the reranker now, so your first question doesn't have to wait for it."""
            lazy = self.brain.lazy
            if not hasattr(lazy, "get"):
                return
            t0, r = time.time(), lazy.get()
            print(f"✅ Reranker ready on {getattr(r, 'device', 'cpu')} ({time.time() - t0:.0f}s)" if r is not None else
                  f"⚠️  No reranker ({lazy.problem}), so Winter's own answers are kept")

        def _about_her(self, text):
            kind = who.about_winter(text)
            if not kind or self.router.route(text)[0] or classify.is_private(text, self.config.private_topics):
                return ""
            messages = len(self.brain.h.store.rows) if self.brain is not None else 0
            if kind == "memory" and not messages:
                return ""
            return who.reply(kind, self.config.persona_name, self.config.model_name, messages, who.count_chats(self.storage))

        def _other_memory(self, text):
            """'what did i say about...' is about your messages too, but Winter's own rules only listen for "you"."""
            c = self.config
            return (thalamus.wants_memory(text, c.persona_name, c.owner_handles) and not classify.is_followup(text)
                    and not (classify.is_question(text) and classify.about_me(text, c.persona_name, c.owner_handles))
                    and not self.router.route(text)[0] and not classify.is_private(text, c.private_topics))

        def chat(self, user_input):
            text = user_input.strip()
            if self.brain is not None and (callosum.ADDRESS.fullmatch(text) or
                                           (callosum.parse(text) and text.lower().split()[0] in ("read", "open"))):
                yield self.brain.read(text) + "\n"
                return
            start, her = time.time(), self._about_her(text)
            if her:
                self.last_route, self.last_debug = "about_winter", {}
                self._save(user_input, her, start)
                yield colors.rainbow(her)
                yield f"\n\n⏱️  {time.time() - start:.2f}s · about Winter\n"
                return
            joined = isinstance(self.transport, OneAnswer)
            if joined:
                self.transport.last = None
            if joined and self._other_memory(text):
                try:
                    res = self.transport.answer(text)
                except Exception:
                    res = None                               # then it's a normal chat message
                if res is not None and res.used_ids:
                    self.shown, self.last_evidence_q = set(res.used_ids), text
                    self.last_route, self.last_debug = res.route, res.debug
                    self._save(user_input, res.text, start)
                    yield res.shown()
                    yield f"\n\n⏱️  {time.time() - start:.2f}s · {res.route}\n"
                    if self.transport.last is not None:
                        yield self.transport.block() + "\n"
                    return
                self.transport.last = None
            yield from super().chat(user_input)
            if joined and self.transport.last is not None:
                yield self.transport.block() + "\n"
    return Joined


def dory_is_running():
    """Dory and Winter don't fit on the GPU together. Then every answer times out, so say it now."""
    import urllib.request
    from test_stack.dory.server import PORT
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/health", timeout=2):
            return True
    except urllib.error.HTTPError:
        return True                                          # she's still loading
    except OSError:
        return False


if __name__ == "__main__":
    if dory_is_running():
        sys.exit("🐟 Dory is using the GPU. Let her finish (or press Ctrl+C in her window), then start Winter again.")
    winter.build_transport = add_checker(winter.build_transport)
    winter.ConversationAdapter = join(winter.ConversationAdapter)
    winter.main()
