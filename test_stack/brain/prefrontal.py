"""Prefrontal cortex: reads the best finds carefully, and keeps a small notepad.

It checks EVERY question. Skipping it when the two databases agreed was tested on 2026-12-23 and lost a lot of
right answers (50 against 63): agreeing on the topic isn't the same as answering the question.

The reranker is a tiny AI (Qwen3-Reranker-0.6B) that reads the question and ONE memory together, and says how well
it answers. It never writes anything. If it isn't downloaded, this part just uses the merged ranks.
"""
import numpy as np

from retrieval.stasis import gate

MODEL = "Qwen/Qwen3-Reranker-0.6B"
LOOK_AT = 20               # how many memories the reranker reads
NOTEPAD = 6                # how many the LLM is allowed to see
SURE = 0.5
TASK = "Given a question about a person, find the message or note written by that person that answers it"
PREFIX = ('<|im_start|>system\nJudge whether the Document meets the requirements based on the Query and the Instruct '
          'provided. Note that the answer can only be "yes" or "no".<|im_end|>\n<|im_start|>user\n')
SUFFIX = "<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"


class Reranker:
    def __init__(self, model=None, tokenizer=None, device=None):
        import torch
        self.torch = torch
        if model is None:
            import os
            from transformers import AutoModelForCausalLM, AutoTokenizer
            here = os.environ.get("WINTER_ALLOW_DOWNLOAD") != "1"
            free = torch.cuda.mem_get_info()[0] if torch.cuda.is_available() else 0
            device = "cuda" if free > 2.2e9 else "cpu"        # the chat model usually fills the GPU
            tokenizer = AutoTokenizer.from_pretrained(MODEL, padding_side="left", local_files_only=here)
            kind = torch.float16 if device == "cuda" else torch.float32
            try:
                model = AutoModelForCausalLM.from_pretrained(MODEL, dtype=kind, local_files_only=here)
            except TypeError:
                model = AutoModelForCausalLM.from_pretrained(MODEL, torch_dtype=kind, local_files_only=here)
            model = model.to(device).eval()
        self.model, self.tok, self.device = model, tokenizer, device or "cpu"
        self.yes, self.no = self.tok.convert_tokens_to_ids("yes"), self.tok.convert_tokens_to_ids("no")
        self.a = self.tok.encode(PREFIX, add_special_tokens=False)
        self.z = self.tok.encode(SUFFIX, add_special_tokens=False)
        self.cache = {}

    def scores(self, question, texts, batch=5):
        """0..1 for each text: how well it answers the question."""
        new = [x for x in dict.fromkeys(texts) if (question, x) not in self.cache]
        new.sort(key=len)                                      # similar lengths together = less wasted work
        for i in range(0, len(new), batch):
            part = new[i:i + batch]
            ids = [self.a + self.tok.encode(f"<Instruct>: {TASK}\n<Query>: {question}\n<Document>: {x}",
                                            add_special_tokens=False)[:600] + self.z for x in part]
            longest = max(map(len, ids))
            pad = self.tok.pad_token_id if self.tok.pad_token_id is not None else 0
            t = self.torch
            inp = t.tensor([[pad] * (longest - len(x)) + x for x in ids], device=self.device)
            mask = t.tensor([[0] * (longest - len(x)) + [1] * len(x) for x in ids], device=self.device)
            with t.no_grad():
                last = self.model(input_ids=inp, attention_mask=mask).logits[:, -1, :].float()
            p = t.softmax(t.stack([last[:, self.no], last[:, self.yes]], dim=1), dim=1)[:, 1]
            for x, s in zip(part, p.tolist()):
                self.cache[(question, x)] = s
        return [self.cache[(question, x)] for x in texts]


class Prefrontal:
    def __init__(self, hippocampus, reranker=None, stability=0.6, confidence=0.45, describe=None):
        self.h = hippocampus
        self.reranker = reranker           # an object with .scores(), or None
        self.limits = (stability, confidence)
        self.describe = describe or (lambda i: hippocampus.items[i]["text"])

    def _judge(self, t, hits):
        todo = [h for h in hits if h.judged is None]
        if todo:
            for h, s in zip(todo, self.reranker.scores(t.clean or t.question, [self.describe(h.item) for h in todo])):
                h.judged = s

    def focus(self, t):
        ranked = self.h.ranked(t)
        if t.on("reranker") and self.reranker is not None and ranked:
            self._judge(t, ranked[:LOOK_AT])
            ranked.sort(key=lambda h: (-(h.judged if h.judged is not None else -1), -h.score))
            t.sure = (ranked[0].judged or 0) >= SURE
        elif ranked:
            top = ranked[:5]
            vecs = np.stack([self.h.vectors[h.item] for h in top])
            sims = [float(self.h.vectors[h.item] @ t.vector) for h in top]
            t.sure = bool(gate(vecs, sims, any("rare words" in h.found for h in top), *self.limits)[0])
        t.order = ranked
        return t
