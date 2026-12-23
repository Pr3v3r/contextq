"""Same private source and grading. No raw PDF bytes, excerpts or questions in results."""

import hashlib
import json
import time
from pathlib import Path

from backend.retrieval import encode, parse, search
from backend.selection import MODE
from evaluation.baseline import metadata
from evaluation.history import cases, ranks, summary


def run():
    data = Path("boschq.pdf").read_bytes()
    start = time.perf_counter()
    chunks = parse(data)
    vectors = encode([c["text"] for c in chunks])
    elapsed = time.perf_counter() - start
    results = []
    for mode in ("dense", "bm25", "rrf", MODE, "cross"):
        rows = []
        for case in cases():
            start = time.perf_counter()
            hits = search(case["question"], chunks, vectors, mode)
            ms = (time.perf_counter() - start) * 1000
            rows.append(
                dict(
                    id=case["id"],
                    ms=ms,
                    indices=[h["chunk_index"] for h in hits],
                    group_ranks=ranks([h["text"] for h in hits], case),
                )
            )
        results.append(
            dict(
                mode=mode, metrics=summary([r["group_ranks"] for r in rows]), rows=rows
            )
        )
    return dict(
        metadata=metadata(),
        pdf=hashlib.sha256(data).hexdigest(),
        chunks=len(chunks),
        index_s=elapsed,
        runs=results,
    )


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
