"""Pinned model downloads are explicit. Inference never needs the network."""

import hashlib
import os
import urllib.request
from functools import lru_cache
from pathlib import Path

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

ROOT = Path(os.environ.get("MODEL_DIR", ".local/models"))
DENSE = "sentence-transformers"
CROSS = "cross-encoder"
SPECS = {
    DENSE: (
        "all-MiniLM-L6-v2",
        "1110a243fdf4706b3f48f1d95db1a4f5529b4d41",
        "6fd5d72fe4589f189f8ebc006442dbb529bb7ce38f8082112682524616046452",
        "be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037",
    ),
    CROSS: (
        "ms-marco-MiniLM-L6-v2",
        "233902d25c440f23af6f7d6e94d2946bac0bee0a",
        "5d3e70fd0c9ff14b9b5169a51e957b7a9c74897afd0a35ce4bd318150c1d4d4a",
        "d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66",
    ),
}


def download(kind):
    name, rev, model, tokenizer = SPECS[kind]
    ROOT.mkdir(parents=True, exist_ok=True)
    for file, sha in (("onnx/model.onnx", model), ("tokenizer.json", tokenizer)):
        target = ROOT / f"{kind}-{Path(file).name}"
        if not target.exists():
            tmp = target.with_suffix(".part")
            urllib.request.urlretrieve(
                f"https://huggingface.co/{kind}/{name}/resolve/{rev}/{file}", tmp
            )
        else:
            tmp = target
        if hashlib.sha256(tmp.read_bytes()).hexdigest() != sha:
            raise ValueError(f"Checksum mismatch for {target}")
        if tmp != target:
            tmp.replace(target)


@lru_cache
def load(kind):
    tok = Tokenizer.from_file(str(ROOT / f"{kind}-tokenizer.json"))
    tok.enable_truncation(max_length=256 if kind == DENSE else 512)
    tok.enable_padding()
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    options.inter_op_num_threads = 1
    session = ort.InferenceSession(
        str(ROOT / f"{kind}-model.onnx"), options, providers=["CPUExecutionProvider"]
    )
    return tok, session


def encode(texts, kind=DENSE):
    tok, session = load(kind)
    batches = []
    for i in range(0, len(texts), 8):
        batch = tok.encode_batch(texts[i : i + 8])
        inputs = {
            name: np.array([getattr(b, attr) for b in batch], dtype=np.int64)
            for name, attr in (
                ("input_ids", "ids"),
                ("attention_mask", "attention_mask"),
                ("token_type_ids", "type_ids"),
            )
        }
        out = session.run(None, {k.name: inputs[k.name] for k in session.get_inputs()})[
            0
        ]
        if kind == DENSE:
            mask = inputs["attention_mask"][:, :, None].astype(np.float32)
            out = (out * mask).sum(1) / mask.sum(1)
            out /= np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-9)
        batches.append(out)
    return np.concatenate(batches)


if __name__ == "__main__":
    import sys

    download(DENSE)
    if "--cross" in sys.argv:
        download(CROSS)
