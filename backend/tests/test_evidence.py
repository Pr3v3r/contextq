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
