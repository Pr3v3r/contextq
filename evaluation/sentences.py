"""Reuse frozen page rankings for a second-stage sentence experiment."""

import json
import sys
import time
from pathlib import Path

import numpy as np

from backend.retrieval import passages
from evaluation.experiment import dataset, grade, metadata


def run(part, directory="results"):
    data = json.loads((Path(directory) / f"{part}.json").read_text())
    if data["split"] != part:
        raise ValueError("wrong data split")
    _, cases = dataset(part)
    run = next(r for r in data["runs"] if r["mode"] == "hybrid" and r["size"] == 700)
    rows = run["raw"]
    timings = []
    for (q, _, _), row in zip(cases, rows, strict=True):
        t = time.perf_counter()
        row["answer"] = passages(q, row["hits"], -100, include_score=True)
        timings.append((time.perf_counter() - t) * 1000)
    if part == "dev":
        grid = [-6, -4, -2, 0, 2, 4, 6]
    else:
        from backend.selection import THRESHOLD

        grid = [THRESHOLD]
    return dict(
        metadata=metadata(),
        split=part,
        grid={t: grade(cases, rows, t) for t in grid},
        ms=timings,
        percentiles=np.percentile(timings, [50, 95]).tolist(),
        predictions=[r["answer"] for r in rows],
    )


if __name__ == "__main__":
    print(json.dumps(run(*sys.argv[1:]), indent=2))
