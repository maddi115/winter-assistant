"""The brain: one small file per brain part. Each part reads the Thought, adds its piece, and passes it on.

  brainstem       wakes everything up
  thalamus        what kind of question is this? which time is it about?
  amygdala        private or secret? stop
  sensory         question -> numbers (embedding)
  hippocampus     finds memories by meaning, by the moment around them, and by rare words
  temporal_lobe   follows the graph's links to more memories
  callosum        the address book: one address shared by both databases, pointing at the real file
  cingulate       do the two databases agree? (easy path / hard path)
  prefrontal      reads the best finds with the reranker, keeps a small notepad
  basal_ganglia   picks what to show, or says "not sure"
  language        the LLM: picks line numbers first, then one short sentence (hard path only)
  motor           shows it, and opens an address
  hypothalamus    the token budget
  cerebellum      keeps your yes/no judgements, for the tests

Nothing here writes to Winter's databases. Everything new lives in test_stack/brain_data/.
"""
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "brain_data"
