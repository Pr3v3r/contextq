"""Local dense reference with original page markers and chunk settings."""

import hashlib
import json
import platform
import resource
import subprocess
from pathlib import Path
from time import perf_counter

import numpy as np
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader

from backend.models import DENSE, SPECS, encode
from evaluation.history import cases, ranks, summary


def metadata():
    return dict(
        commit=subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        platform=platform.platform(),
        python=platform.python_version(),
        cpu=platform.machine(),
        peak_rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        utc=__import__("datetime")
        .datetime.now(__import__("datetime").timezone.utc)
        .isoformat(),
    )


def original():
    raw = ""
    for n, p in enumerate(PdfReader("boschq.pdf").pages, 1):
        t = p.extract_text()
        if t:
            raw += f"\n[Page {n}]\n{t}"
    return RecursiveCharacterTextSplitter(
        chunk_size=1000, chunk_overlap=200
    ).split_text(raw)


if __name__ == "__main__":
    start = perf_counter()
    chunks = original()
    vectors = encode(chunks)
    elapsed = perf_counter() - start
    rows = []
    for q in cases():
        start = perf_counter()
        scores = vectors @ encode([q["question"]])[0]
        order = np.argsort(-scores)[:5].tolist()
        ms = (perf_counter() - start) * 1000
        rows.append(
            dict(
                id=q["id"],
                indices=order,
                ms=ms,
                group_ranks=ranks([chunks[i] for i in order], q),
            )
        )
    print(
        json.dumps(
            dict(
                metadata=metadata(),
                model=SPECS[DENSE],
                pdf=hashlib.sha256(Path("boschq.pdf").read_bytes()).hexdigest(),
                chunks=len(chunks),
                index_s=elapsed,
                results=rows,
                metrics=summary([r["group_ranks"] for r in rows]),
            ),
            indent=2,
        )
    )
