"""What she can see when she's alone: your messages with their addresses, the wheel, and Qwen. Opened once, before the cage closes."""
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "decision-model-branch"))
from paths import ALONE, HER_SPACE, ROOT, TRAILS                      # noqa: E402  first: it makes everything else findable

if str(ALONE) not in sys.path:
    sys.path.append(str(ALONE))


@dataclass
class World:
    config: object
    messages: list                        # words.Message, oldest first
    wheel: object
    book: object
    llm: object = None
    space: Path = HER_SPACE
    trails: Path = TRAILS
    now: object = datetime.now
    state: dict = field(default_factory=dict)       # what she did before, from her_space/state.json


def enter(ai=True):
    """The real one. No search models are loaded: her jobs don't need them, so she starts fast and leaves the GPU alone."""
    import os
    os.chdir(ROOT)
    import words
    from core.config import Config
    from sources import Sources
    from storage.evidence_store import EvidenceStore
    from T0_wheel import Wheel
    from T5_answer_key import AnswerKey
    from test_stack.brain import DATA
    from test_stack.brain.callosum import AddressBook
    config = Config.load()
    if not (DATA / "addresses.db").exists():
        sys.exit("Your messages have no addresses yet. Run test_stack/setup_brain.py first.")
    store, book = EvidenceStore(config), AddressBook(DATA / "addresses.db")
    llm = None
    if ai:
        from core.llm_ollama import OllamaLLM
        try:
            llm = OllamaLLM(config.model_name, num_ctx=config.num_ctx, think=False, timeout=90, warm_up=False)
        except Exception:
            print("   Going on without Qwen. She can still do her jobs, rules pick instead of him.")
    if llm is not None:
        from only_picks import OnlyPicks
        llm = OnlyPicks(llm)                               # NEVER_FORGET.md, rule 3
    return World(config, words.messages(store.rows, book.by_message()), Wheel(Sources(book, ROOT / "memory"), AnswerKey(), config), book, llm)
