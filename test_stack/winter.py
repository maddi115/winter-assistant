#!/usr/bin/env python
"""Winter exactly as usual, plus the test stack:

  - the pink bar and answer checker on her own answers (v2)
  - the brain, shown under each answer about you, with the address and file of every memory (v3)
  - type   read 0x01:1A2F   to open a memory

  python test_stack/winter.py

To go back, just run  python main.py  like always. Nothing of Winter's is changed.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import main as winter
from test_stack.answer_checker import STAGES, CheckedTransport
from test_stack.brain import brainstem, callosum, thalamus
from test_stack.progress import Bar


def new_bar():
    print()                                # the bar gets its own line, on top of the answer
    return Bar(STAGES)


def add_checker(build):
    def build_checked(config, storage, llm):
        transport, style = build(config, storage, llm)
        if transport is None:
            return transport, style
        print("✅ Test stack ready: answer checker + pink bar\n")
        return CheckedTransport(transport, new_bar), style
    return build_checked


def make_brain(config, transport, graph):
    """The brain, sharing the models and data Winter already loaded. None if setup_brain.py hasn't run."""
    if transport is None:
        return None
    try:
        s = transport.searcher
        brain = brainstem.Brain(config, s.store, s.embedder, graph.walker if graph is not None else None, transport.llm)
        if not brain.ready:
            print("ℹ️  The brain is off. Set it up with test_stack/setup_brain.py\n")
            return None
        print(f"✅ Brain ready: {brain.status()}\n")
        return brain
    except Exception as e:
        print(f"⚠️  Brain off: {e}\n")
        return None


def add_brain(Adapter, bar=lambda: Bar(brainstem.STAGES, note_room=20)):
    class WithBrain(Adapter):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            self.brain = make_brain(self.config, self.transport, self.graph)

        def chat(self, user_input):
            if self.brain and callosum.parse(user_input) and user_input.lower().split()[0] in ("read", "open") \
                    or self.brain and callosum.ADDRESS.fullmatch(user_input.strip()):
                yield self.brain.read(user_input) + "\n"
                return
            yield from super().chat(user_input)
            c = self.config
            if not self.brain or not thalamus.wants_memory(user_input, c.persona_name, c.owner_handles):
                return
            try:
                with bar() as b:
                    t = self.brain.think(user_input, bar=b)
                    b.finish(keep=False)
                yield self.brain.block(t) + "\n"
            except Exception as e:
                yield f"\n🧠 the brain hit an error: {e}\n"
    return WithBrain


if __name__ == "__main__":
    winter.build_transport = add_checker(winter.build_transport)
    winter.ConversationAdapter = add_brain(winter.ConversationAdapter)
    winter.main()
