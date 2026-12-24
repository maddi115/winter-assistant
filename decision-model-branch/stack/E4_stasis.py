"""E4 - your probability stasis, two ways.

  the gate       do your best 5 results agree with each other? stability and confidence (retrieval/stasis.py)
  every line     StasisScore = mean / (1 + variance), over everything that has an opinion about that line (test_stack/brain/stasis.py)
"""
import numpy as np

from retrieval.stasis import gate


def look(brain, t, off=()):
    t.stasis = agree(brain, getattr(t, "own", [])) if "stasis" not in off else None


def agree(brain, own):
    """{"passed", "stability", "confidence", "top"} for your best 5, or None if there's nothing to look at"""
    top = ([c for c in own if c["first_person"] and not c["is_question"]] or own)[:brain.c.vessels_k]       # like your transport model does it
    if not top:
        return None
    ok, stability, confidence = gate(np.stack([c["vector"] for c in top]), [c["sem"] for c in top], any(c["kw"] > 0 for c in top),
                                     brain.c.stability_min, brain.c.confidence_min)
    return {"passed": bool(ok), "stability": round(stability, 2), "confidence": round(confidence, 2), "top": top}
