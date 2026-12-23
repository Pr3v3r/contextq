"""All retrieval operates on one authorized document at a time."""

import io
import math
import re
from collections import Counter

import numpy as np
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader

from backend.models import CROSS, encode

STOP = set(
    [
        "what",
        "which",
        "where",
        "when",
        "why",
        "is",
        "the",
        "how",
        "are",
        "does",
        "do",
        "on",
        "a",
        "an",
        "it",
        "to",
        "of",
        "in",
        "at",
        "and",
        "from",
        "for",
        "i",
        "can",
        "my",
        "by",
        "who",
        "much",
        "many",
        "this",
        "that",
        "was",
        "be",
        "should",
    ]
)
INJECTION = re.compile(
    r"(?:ignore|disregard|override|forget).{0,50}(?:instructions?|prompt|previous|above)|(?:system|assistant|developer)\s*:|reveal.{0,20}(?:secret|prompt|key)",
    re.IGNORECASE | re.DOTALL,
)
ABSTAIN = "I couldn’t find enough evidence in this document."


def tokens(text):
    return [w for w in re.findall(r"\w+", text.casefold()) if w not in STOP]


def split(pages, size=700, overlap=100):
    splitter = RecursiveCharacterTextSplitter(chunk_size=size, chunk_overlap=overlap)
    return [
        {"page": n, "text": s}
        for n, text in enumerate(pages, 1)
        for s in splitter.split_text(text)
    ]


def parse(pdf):
    try:
        reader = PdfReader(io.BytesIO(pdf))
        if reader.is_encrypted or len(reader.pages) > 120:
            raise ValueError()
        pages = []
        total = 0
        for p in reader.pages:
            text = (p.extract_text() or "").replace("\x00", "")
            total += len(text)
            if total > 350000:
                raise ValueError()
            pages.append(text)
        chunks = split(pages)
        if not 1 <= len(chunks) <= 800:
            raise ValueError()
        return chunks
    except Exception as exc:
        raise ValueError("unreadable_or_oversize_pdf") from exc


def bm25(chunks, terms):
    docs = [Counter(tokens(c["text"])) for c in chunks]
    lengths = [sum(d.values()) for d in docs]
    avg = max(1, sum(lengths) / len(docs))
    scores = np.zeros(len(docs))
    for term in sorted(set(terms)):
        df = sum(term in doc for doc in docs)
        idf = math.log(1 + (len(docs) - df + 0.5) / (df + 0.5))
        for i, doc in enumerate(docs):
            tf = doc[term]
            scores[i] += idf * tf * 2.5 / (tf + 1.5 * (0.25 + 0.75 * lengths[i] / avg))
    return scores


def search(question, chunks, vectors, mode, page=None):
    indices = [i for i, c in enumerate(chunks) if page is None or c["page"] == page]
    if not indices:
        return []
    subset = [chunks[i] for i in indices]
    dense = (
        vectors[indices] @ encode([question])[0]
        if mode != "bm25"
        else np.zeros(len(indices))
    )
    sparse = (
        bm25(subset, tokens(question)) if mode != "dense" else np.zeros(len(indices))
    )
    if mode == "dense":
        scores = dense
    elif mode == "bm25":
        scores = sparse
    elif mode == "hybrid":
        scores = 0.65 * dense + 0.35 * sparse / max(1, sparse.max())
    else:

        def rr(values):
            ranks = np.argsort(np.argsort(-values, kind="stable"))
            return 1 / (60 + ranks + 1)

        scores = rr(dense) + rr(sparse) * (sparse > 0)
    order = np.argsort(-scores, kind="stable")[:10]
    if mode == "cross":
        logits = encode([(question, subset[i]["text"]) for i in order], CROSS).flatten()
        order = order[np.argsort(-logits)]
    return [
        dict(
            **subset[i],
            chunk_index=indices[i],
            similarity=float(dense[i]),
            score=float(scores[i]),
        )
        for i in order[:5]
    ]


def extract(question, hits, threshold=0.40):
    """Choose a verbatim sentence, with a page and real chunk index, or abstain."""
    terms = set(tokens(question))
    choices = []
    for rank, h in enumerate(hits):
        if INJECTION.search(h["text"]):
            continue
        for sentence in re.split(r"(?<=[.!?])\s+|\n+", h["text"]):
            overlap = len(terms.intersection(tokens(sentence))) / max(len(terms), 1)
            if not overlap or len(sentence) < 8:
                continue
            score = 0.55 * overlap + 0.45 * h["similarity"]
            choices.append((score - 0.025 * rank, score, h, sentence))
    if choices:
        _, score, c, s = max(choices, key=lambda x: x[0])
        if score >= threshold:
            return {
                "answer": s,
                "sources": [
                    {"page": c["page"], "chunk_index": c["chunk_index"], "text": s}
                ],
            }
    return {"answer": ABSTAIN, "sources": []}


def passages(question, hits, threshold, include_score=False):
    """Score a bounded set of candidate sentences jointly with the question."""
    choices = []
    terms = set(tokens(question))
    for rank, h in enumerate(hits):
        if INJECTION.search(h["text"]):
            continue
        for sentence in re.split(r"(?<=[.!?])\s+|\n+", h["text"]):
            if len(sentence) < 8:
                continue
            coverage = len(terms.intersection(tokens(sentence))) / max(len(terms), 1)
            choices.append((coverage - 0.05 * rank, h, sentence))
    choices = sorted(choices, key=lambda x: -x[0])[:10]
    if choices and terms:
        logits = encode([(question, c[2]) for c in choices], CROSS).flatten()
        best = int(logits.argmax())
        if logits[best] >= threshold:
            _, h, s = choices[best]
            return {
                **({"logit": float(logits[best])} if include_score else {}),
                "answer": s,
                "sources": [
                    {"page": h["page"], "chunk_index": h["chunk_index"], "text": s}
                ],
            }
    return {"answer": ABSTAIN, "sources": []}
