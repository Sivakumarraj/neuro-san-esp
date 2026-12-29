"""Optional offline retrieval baseline. Only the pinned FLAN-T5 Small weights are accepted.

NumPy inference for short English examples on a CPU. No downloads, pickle, plugin
loading, provider SDKs or access to the answer key during generation.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import struct
import time
import unicodedata
from functools import lru_cache
from pathlib import Path

import numpy as np

REVISION = "0fc9ddf78a1e988dac52e2dac162b0ede4fd74ab"
HASHES = {
    "model.safetensors": "495fa51e204676f1a857a9fc13c4c89f3f5ba9f480b898cebca02add25e6d749",
    "tokenizer.json": "fe2ebbbbde2985be723e0ce18217853e4020c5e9d35bd07be2c27ab9d3ead57a",
}
SPACE = "\u2581"


def folder():
    default = Path.home() / ".cache/huggingface/hub/models--google--flan-t5-small/snapshots"
    return Path(os.environ.get("ESP_FLAN_DIR", default / REVISION))


def available():
    return all((folder() / name).is_file() for name in HASHES)


def _bias(weights, size, encoder):
    # T5 buckets exact short distances and logarithmically groups distant keys.
    positions = np.arange(size)
    distances = positions[:, None] - positions
    limit = 16 if encoder else 32
    cutoff = limit // 2
    d = abs(distances) if encoder else np.maximum(distances, 0)
    scale = np.log(np.maximum(d, cutoff) / cutoff) / np.log(128 / cutoff)
    bucket = np.where(d < cutoff, d, np.minimum(limit - 1, cutoff + (scale * cutoff).astype(int)))
    if encoder:
        bucket += (distances < 0) * limit
    result = weights[bucket].transpose(2, 0, 1)
    if not encoder:
        result[:, distances < 0] = -np.inf
    return result


def _norm(x, scale):
    return x * scale / np.sqrt(np.mean(x * x, axis=1, keepdims=True) + 1e-6)


def _attention(w, prefix, query, source, bias):
    def heads(x, name):
        return (x @ w[prefix + name].T).reshape(len(x), 6, 64).transpose(1, 0, 2)

    scores = heads(query, "q") @ heads(source, "k").transpose(0, 2, 1)
    scores += bias
    prob = np.exp(scores - scores.max(axis=-1, keepdims=True))
    prob /= prob.sum(axis=-1, keepdims=True)
    joined = (prob @ heads(source, "v")).transpose(1, 0, 2).reshape(len(query), -1)
    return joined @ w[prefix + "o"].T


class SmallT5:
    def __init__(self, path):
        for name, expected in HASHES.items():
            with (path / name).open("rb") as handle:
                if hashlib.file_digest(handle, "sha256").hexdigest() != expected:
                    raise ValueError(f"Unrecognized FLAN-T5 artifact: {name}")
        self.w = {}
        model = path / "model.safetensors"
        with model.open("rb") as handle:
            (length,) = struct.unpack("<Q", handle.read(8))
            header = json.loads(handle.read(length))
        data = np.memmap(model, mode="r", dtype="<f4", offset=8 + length)
        for name, meta in header.items():
            if name == "__metadata__":
                continue
            start, end = meta["data_offsets"]
            self.w[name.removesuffix(".weight")] = data[start // 4 : end // 4].reshape(
                meta["shape"]
            )
        self.vocab = json.loads((path / "tokenizer.json").read_text("utf8"))["model"]["vocab"]
        self.pieces = {s: (i, score) for i, (s, score) in enumerate(self.vocab) if i >= 3}
        self.width = max(map(len, self.pieces))

    def encode(self, text):
        # Unigram Viterbi segmentation for the checkpoint's English vocabulary.
        text = SPACE + SPACE.join(unicodedata.normalize("NFKC", text).split())
        best = [0.0] + [-np.inf] * len(text)
        previous = {}
        for start in range(len(text)):
            for end in range(start + 1, min(len(text), start + self.width) + 1):
                piece = self.pieces.get(text[start:end])
                if not piece and end != start + 1:
                    continue
                token, score = piece or (2, -100)
                if best[start] + score > best[end]:
                    best[end] = best[start] + score
                    previous[end] = (start, token)
        ids, end = [], len(text)
        while end:
            end, token = previous[end]
            ids.append(token)
        return [*ids[::-1][:511], 1]

    def stack(self, ids, encoded=None):
        w = self.w
        root = "encoder" if encoded is None else "decoder"
        x = w["shared"][ids]
        bias = _bias(
            w[root + ".block.0.layer.0.SelfAttention.relative_attention_bias"],
            len(ids),
            encoded is None,
        )
        for i in range(8):
            layer = f"{root}.block.{i}.layer."
            y = _norm(x, w[layer + "0.layer_norm"])
            x = x + _attention(w, layer + "0.SelfAttention.", y, y, bias)
            if encoded is not None:
                y = _norm(x, w[layer + "1.layer_norm"])
                x += _attention(w, layer + "1.EncDecAttention.", y, encoded, 0)
            ff = layer + ("1." if encoded is None else "2.")
            y = _norm(x, w[ff + "layer_norm"])
            dense = ff + "DenseReluDense."
            z = y @ w[dense + "wi_0"].T
            gelu = 0.5 * z * (1 + np.tanh(0.79788456 * (z + 0.044715 * z**3)))
            x += (gelu * (y @ w[dense + "wi_1"].T)) @ w[dense + "wo"].T
        return _norm(x, w[root + ".final_layer_norm"])

    def generate(self, prompt):
        ids = self.encode(prompt)
        encoded = self.stack(ids)
        output = [0]
        for _ in range(24):
            state = self.stack(output, encoded)[-1]
            token = int(np.argmax(self.w["lm_head"][: len(self.vocab)] @ state))
            output.append(token)
            if token == 1:
                break
        pieces = (self.vocab[i][0] for i in output if i > 1)
        return "".join(pieces).replace(SPACE, " ").strip(), len(ids), len(output) - 1


@lru_cache(maxsize=1)
def _model(path):
    return SmallT5(path)


def linked_context(question: str) -> tuple[list[str], str]:
    """Follow the synthetic corpus's foreign keys without consulting the task bank."""
    from esp.eval.corpus_tool import _DOCS, search

    refs = re.findall(r"\b(?:INC-\d{4}|C-\d{4}|D\d{2})\b", question.upper())
    if refs:
        ref = refs[0]
        kind = {"I": "incident", "C": "contract", "D": "depot"}[ref[0]]
        name = f"{kind}-{ref}.txt"
    else:
        matches = search(question, 1)
        name = matches[0]["document"] if matches else ""
    names = []
    while name in _DOCS and name not in names and len(names) < 3:
        names.append(name)
        link = re.search(r"^(?:Affected contract|Serviced by depot): (C-\d+|D\d+)$",
                         _DOCS[name], re.MULTILINE)
        if not link:
            break
        ref = link[1]
        name = ("contract-" if ref.startswith("C") else "depot-") + ref + ".txt"

    # Focus the small reader on the requested column when it exists.
    fields = [(r"city|location|located", "Location"), (r"manager|manages", "Depot manager"),
              (r"loading bays", "Loading bays"), (r"goods", "Goods")]
    context = "\n".join(_DOCS[n] for n in names)
    for pattern, label in fields:
        if re.search(rf"\b(?:{pattern})\b", question, re.I):
            line = next((s for s in context.splitlines() if s.startswith(label + ": ")), None)
            if line:
                context = line
                break
    return names, f"question: {question} context: {context}"


def answer(question: str, width: int = 1):
    from esp.eval.corpus_tool import search
    from esp.eval.tasks import BENCHMARK_PROTOCOL, benchmark_grade, grade
    from esp.serving import graded

    start = time.perf_counter()
    model = _model(folder())
    docs = search(question, width)
    context = "\n".join(d["content"] for d in docs)
    reply, inputs, outputs = model.generate(f"question: {question} context: {context}")
    task = graded(question)
    return {
        "answer": reply,
        "provider": "local",
        "model": "google/flan-t5-small",
        "network": "retrieval baseline",
        "model_calls": 1,
        "tokens": inputs + outputs,
        "seconds": round(time.perf_counter() - start, 3),
        "input_tokens": inputs,
        "output_tokens": outputs,
        "documents": [d["document"] for d in docs],
        "expected": task.answer if task else None,
        "correct": grade(task, reply) if task else None,
        "benchmark_protocol": BENCHMARK_PROTOCOL,
        "benchmark_correct": benchmark_grade(task, reply) if task else None,
    }
