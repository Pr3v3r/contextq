"""Recompute published aggregate facts without models, cloud credentials or private texts."""

import csv
import gzip
import hashlib
import json
from pathlib import Path

from evaluation.experiment import DATA, dataset, grade
from evaluation.history import summary

ROOT = Path("results")


def read(name):
    return json.loads((ROOT / name).read_text())


def test_historical_ranks():
    for name, run in read("history.json").items():
        if name != "sha256":
            assert summary(run["group_ranks"]) == run["rescored"]
            assert run["rescored"]["hit@5"] == 17 / 18


def test_domain():
    reference = read("dense.json")
    manual = read("manual.json")
    assert reference["pdf"] == manual["pdf"]
    assert summary([r["group_ranks"] for r in reference["results"]])["hit@5"] == 13 / 18
    for run in manual["runs"]:
        assert summary([r["group_ranks"] for r in run["rows"]]) == run["metrics"]


def test_campus():
    for part in ("dev", "test"):
        doc = read(part + ".json")
        assert doc["dataset"] == hashlib.sha256(DATA.read_bytes()).hexdigest()
        _, cases = dataset(part)
        for variant in doc["runs"]:
            for threshold, metrics in variant["metrics"].items():
                actual = grade(cases, variant["raw"], float(threshold))
                assert json.loads(json.dumps(actual)) == metrics
        selected = read(f"sentences-{part}.json")
        rows = next(
            r["raw"] for r in doc["runs"] if r["mode"] == "hybrid" and r["size"] == 700
        )
        for row, pred in zip(rows, selected["predictions"], strict=True):
            row["answer"] = pred
        for threshold, metrics in selected["grid"].items():
            assert (
                json.loads(json.dumps(grade(cases, rows, float(threshold)))) == metrics
            )


def test_load():
    total = 0
    for mode in ["unique", "repeated"]:
        for n in [10, 25, 50, 100]:
            name = f"k6/{mode}-{n}"
            metrics = read(name + ".json")["metrics"]
            with gzip.open(ROOT / (name + ".csv.gz"), "rt") as f:
                samples = [
                    row
                    for row in csv.DictReader(f)
                    if row["metric_name"] == "http_reqs"
                ]
            assert len(samples) == metrics["http_reqs"]["values"]["count"]
            assert all(s["status"] == "200" for s in samples)
            assert metrics["checks"]["values"]["fails"] == 0
            total += len(samples)
    assert total == 17215


def test_selection_audit():
    early = read("validation/preselection-dev.json")
    dev = read("sentences-dev.json")
    test = read("sentences-test.json")
    for k in ["predictions", "grid", "split"]:
        assert early[k] == dev[k]
    assert early["metadata"]["utc"] < test["metadata"]["utc"]
    data = read("validation/campus.json")["results"]
    assert list(test["grid"]) == [str(data["threshold"])]
    assert data["dataset"] == hashlib.sha256(DATA.read_bytes()).hexdigest()
    _, cases = dataset("test")
    counts = [0, 0, 0, 0]
    for (q, gold, page), row in zip(cases, data["rows"], strict=True):
        assert row["question"] == q and row["gold"] == gold
        first = row["candidates"][0]
        best = max(row["candidates"], key=lambda c: c["logit"])
        text, meta = row["events"]
        assert meta["usage"]["calls"] == 0
        assert bool(meta["sources"]) == (best["logit"] >= data["threshold"])
        if meta["sources"]:
            assert text["text"] == best["text"] == meta["sources"][0]["text"]
            assert meta["sources"][0]["page"] == best["page"]
        if gold:

            def correct(c):
                return c["page"] == page and gold in c["text"]

            counts[0] += correct(first)
            counts[1] += correct(best)
            counts[2] += bool(meta["sources"]) and correct(best)
        else:
            counts[3] += not meta["sources"]
    assert counts == [35, 47, 45, 6]


def test_ingestion_pairs():
    import numpy as np

    trials = read("validation/ingestion.json")
    pairs = [p for p in trials["pairs"] if not p["warmup"]]
    assert len(pairs) == len({p["pdf"] for p in pairs}) == 12
    assert sum(p["order"][0] == "inline" for p in pairs) == 6
    for p in pairs:
        assert p["inline"]["vector_hash"] == p["async"]["vector_hash"]
    for arm, stats in trials["arm_percentiles_ms"].items():
        for k, percentiles in stats.items():
            assert np.allclose(
                np.percentile([p[arm][k] for p in pairs], [50, 95]), percentiles
            )
        for p in pairs:
            r = p[arm]
            assert r["attempts"] == 1 and r["chunks"] == 24
            assert np.isclose(
                r["queued_to_ready_ms"],
                r["queued_to_claim_ms"] + r["claim_to_ready_ms"],
            )
