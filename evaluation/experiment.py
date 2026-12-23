"""Run the dev grid before selecting a single configuration for test."""

import hashlib
import json
import math
import sys
import time
from pathlib import Path

import numpy as np

from backend.retrieval import encode, extract, search, split
from evaluation.baseline import metadata

DATA = Path("evaluation/campus.txt")


def dataset(part):
    pages = []
    cases = []
    active = False
    for line in DATA.read_text().splitlines():
        if line.startswith("["):
            active = line.startswith("[" + part + "|")
            n = 0
        elif active and line.startswith("?"):
            cases.append((line[1:], None, None))
        elif active:
            text, answer, q = line.split("|")
            if n % 2 == 0:
                pages.append("")
            pages[-1] += text + "\n"
            cases.append((q, answer, len(pages)))
            n += 1
    assert len(cases) == 60 and len(pages) == 24
    return pages, cases


def grade(cases, rows, threshold):
    rank = []
    correct = []
    citations = []
    faith = []
    tp = fp = fn = 0
    for (q, gold, page), row in zip(cases, rows, strict=True):
        hits = row["hits"]
        if "answer" in row:
            answer = (
                row["answer"]
                if row["answer"].get("logit", -100) >= threshold
                else {"answer": "", "sources": []}
            )
        else:
            answer = extract(q, hits, threshold)
        abstained = not answer["sources"]
        row["predicted"] = answer
        if gold:
            r = next(
                (
                    i
                    for i, h in enumerate(hits, 1)
                    if h["page"] == page and gold in h["text"]
                ),
                None,
            )
            rank.append(r)
            correct.append(
                not abstained
                and gold in answer["answer"]
                and page == answer["sources"][0]["page"]
            )
        if not abstained:
            c = answer["sources"][0]
            citations.append(bool(gold and c["page"] == page and gold in c["text"]))
            faith.append(
                any(
                    h["chunk_index"] == c["chunk_index"]
                    and answer["answer"] in h["text"]
                    for h in hits
                )
            )
        tp += abstained and not gold
        fp += int(abstained and bool(gold))
        fn += int(not abstained and not gold)

    def mean(values):
        return sum(values) / max(len(values), 1)

    hit = {k: mean([bool(r and r <= k) for r in rank]) for k in (1, 3, 5)}
    return dict(
        hit=hit,
        recall=hit,
        mrr=mean([1 / r if r else 0 for r in rank]),
        ndcg5=mean([1 / math.log2(1 + r) if r else 0 for r in rank]),
        correct=mean(correct),
        citation_precision=mean(citations),
        verbatim_support=mean(faith),
        abstention=dict(
            tp=tp,
            fp=fp,
            fn=fn,
            precision=tp / max(tp + fp, 1),
            recall=tp / max(tp + fn, 1),
            f1=2 * tp / max(1, 2 * tp + fp + fn),
        ),
    )


def run(part, mode, size, overlap, thresholds):
    pages, cases = dataset(part)
    chunks = split(pages, size, overlap)
    vectors = encode([c["text"] for c in chunks]) if mode != "bm25" else None
    search("practice", chunks, vectors, mode)
    rows = []
    for q, _, _ in cases:
        start = time.perf_counter()
        hits = search(q, chunks, vectors, mode)
        rows.append(dict(hits=hits, ms=1000 * (time.perf_counter() - start)))
    metrics = {t: grade(cases, rows, t) for t in thresholds}
    # Hits plus dataset fully reconstruct each prediction at every threshold.
    for r in rows:
        r.pop("predicted")
    return dict(
        mode=mode,
        size=size,
        overlap=overlap,
        metrics=metrics,
        latency_ms=np.percentile([r["ms"] for r in rows], [50, 95]).tolist(),
        raw=rows,
    )


if __name__ == "__main__":
    part = sys.argv[1]
    if part == "dev":
        grid = [(m, 700, 100) for m in ("dense", "bm25", "hybrid", "rrf", "cross")] + [
            ("dense", 90, 15),
            ("hybrid", 90, 15),
        ]
        thresholds = [0.35, 0.4, 0.45, 0.5, 0.55]
    elif part == "test":
        from backend.selection import MODE

        grid = [("dense", 700, 100), (MODE, 700, 100)]
        thresholds = [0.4]
    else:
        raise ValueError(part)
    print(
        json.dumps(
            dict(
                split=part,
                dataset=hashlib.sha256(DATA.read_bytes()).hexdigest(),
                runs=[run(part, *cfg, thresholds) for cfg in grid],
                metadata=metadata(),
            ),
            separators=(",", ":"),
        )
    )
