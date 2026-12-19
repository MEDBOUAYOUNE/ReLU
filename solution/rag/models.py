"""Small int8 ONNX models on the processor: no GPU, no PyTorch."""
from functools import lru_cache
from pathlib import Path
from threading import Semaphore

import numpy as np
import onnxruntime as ort
from tokenizers import Padding, Tokenizer, Truncation


AT_ONCE = Semaphore(2)     # more at the same time is slower and can fill the memory (5 GB for 12 questions at once)
SMALL = 3                  # passages read together by the reranker


class Model:
    def __init__(self, folder: Path, length: int = 512):
        self.tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json")).compile()
        self.options = {"padding": Padding(pad_id=1, pad_token="<pad>"), "truncation": Truncation(length)}    # ids of XLM-RoBERTa
        options = ort.SessionOptions()
        options.intra_op_num_threads = 4
        self.session = ort.InferenceSession(str(folder / "model.onnx"), options, providers=["CPUExecutionProvider"])
        self.inputs = {i.name for i in self.session.get_inputs()}

    def run(self, texts: list) -> tuple[np.ndarray, np.ndarray]:
        encoded = self.tokenizer.encode_batch(texts, **self.options)
        mask = np.array([e.attention_mask for e in encoded], dtype=np.int64)
        feed = {"input_ids": np.array([e.ids for e in encoded], dtype=np.int64), "attention_mask": mask,
                "token_type_ids": np.array([e.type_ids for e in encoded], dtype=np.int64)}
        with AT_ONCE:
            return self.session.run(None, {k: v for k, v in feed.items() if k in self.inputs})[0], mask


@lru_cache
def load(folder: str) -> Model:
    return Model(Path(folder))


def embed(folder: str, texts: list[str], kind: str) -> np.ndarray:
    """E5 vectors (length 1). kind is "query" or "passage", as the model was trained."""
    parts = []
    for i in range(0, len(texts), 16):
        hidden, mask = load(folder).run([f"{kind}: {t}" for t in texts[i:i + 16]])
        mean = (hidden * mask[..., None]).sum(1) / mask.sum(1, keepdims=True)
        parts.append(mean / np.linalg.norm(mean, axis=1, keepdims=True))
    return np.concatenate(parts)


def rerank(folder: str, question: str, passages: list[str]) -> np.ndarray:
    """One score per passage. Passages of similar length are read together: short ones are not padded to the longest one."""
    scores = np.zeros(len(passages), dtype=np.float32)
    order = sorted(range(len(passages)), key=lambda i: len(passages[i]))
    for start in range(0, len(order), SMALL):
        part = order[start:start + SMALL]
        scores[part] = load(folder).run([(question, passages[i]) for i in part])[0].reshape(-1)
    return scores
