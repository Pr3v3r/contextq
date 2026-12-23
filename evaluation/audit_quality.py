"""Post-selection checks. No model or threshold tuning. Manual outputs omit source text."""

import csv
import gzip
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import numpy as np

from backend import models, retrieval
from backend.answers import generate
from backend.selection import MODE, THRESHOLD
from backend.tests.test_core import pdf
from evaluation.baseline import metadata, original
from evaluation.experiment import DATA, dataset
from evaluation.history import cases, ranks, summary


def read(path):
    return json.loads(Path(path).read_text())


def sha(data):
    return hashlib.sha256(data).hexdigest()


def manual():
    history = read("results/history.json")
    for name, h in history["sha256"].items():
        assert sha(Path(name).read_bytes()) == h
    archived = read("official_baseline.json")["results"]
    chunks = original()
    seen = {}
    for name, old in history.items():
        if name == "sha256":
            continue
        for a, b, case, groups in zip(
            archived, read(name)["results"], cases(), old["group_ranks"], strict=True
        ):
            assert a["question"] == b["question"] == case["question"]
            assert a["retrieved_chunks"] == b["retrieved_chunks"]
            assert ranks([c["text"] for c in a["retrieved_chunks"]], case) == groups
            for c in a["retrieved_chunks"]:
                i = c["metadata"]["chunk_index"]
                assert seen.setdefault(i, c["text"]) == c["text"]
    pages = retrieval.parse(Path("boschq.pdf").read_bytes())
    original_docs = [{"text": s} for s in chunks]
    cfg = {}

    def record(name, docs, orders):
        rows = []
        for case, ids in zip(cases(), orders, strict=True):
            groups = ranks([docs[i]["text"] for i in ids], case)
            rows.append({"id": case["id"], "indices": ids, "ranks": groups})
        cfg[name] = {
            "metrics": summary([r["ranks"] for r in rows]),
            "misses": [r["id"] for r in rows if None in r["ranks"]],
            "rows": rows,
        }

    configs = [("original", original_docs), ("page", pages)]
    legacy = {}
    if "--chroma" in sys.argv:
        code = """import io,json,sys,pypdf,importlib.metadata
from langchain_text_splitters import RecursiveCharacterTextSplitter
raw=""
for n,p in enumerate(pypdf.PdfReader(io.BytesIO(sys.stdin.buffer.read())).pages,1):
    t=p.extract_text()
    if t:raw+=f"\\n[Page {n}]\\n{t}"
print(json.dumps([pypdf.__version__,importlib.metadata.version('langchain-text-splitters'),RecursiveCharacterTextSplitter(chunk_size=1000,chunk_overlap=200).split_text(raw)]))"""
        reader, splitter, old_chunks = json.loads(
            subprocess.check_output(
                [
                    "docker",
                    "run",
                    "--rm",
                    "--pull=never",
                    "--network",
                    "none",
                    "-i",
                    "--entrypoint",
                    "python",
                    "contextq-fastapi:latest",
                    "-c",
                    code,
                ],
                input=Path("boschq.pdf").read_bytes(),
            )
        )
        legacy = {
            "reader": reader,
            "splitter": splitter,
            "n": len(old_chunks),
            "archive_matches": sum(
                i < len(old_chunks) and old_chunks[i] == s for i, s in seen.items()
            ),
        }
        configs.append(("legacy_parser", [{"text": s} for s in old_chunks]))
    for label, docs in configs:
        vec = models.encode([c["text"] for c in docs])
        for mode in ["dense", "hybrid", "bm25"]:
            record(
                label + "_" + mode,
                docs,
                [
                    [
                        h["chunk_index"]
                        for h in retrieval.search(q["question"], docs, vec, mode)
                    ]
                    for q in cases()
                ],
            )
        if label != "page":
            queries = [models.encode([q["question"]])[0] for q in cases()]
            record(
                label + "_l2",
                docs,
                [
                    np.argsort(np.sum((vec - v) ** 2, axis=1))[:5].tolist()
                    for v in queries
                ],
            )
            if "--chroma" in sys.argv:
                # Former local application image, no network, no keys passed, explicit vectors.
                program = """import json,sys,chromadb
v,q=json.load(sys.stdin)
client=chromadb.Client()
coll=client.get_or_create_collection(name='documents')
coll.add(embeddings=v,metadatas=[{'document_id':'boschq','chunk_index':i} for i in range(len(v))],ids=[f'boschq_chunk_{i}' for i in range(len(v))])
print(json.dumps([chromadb.__version__,[[x['chunk_index'] for x in coll.query(query_embeddings=[z],where={'document_id':'boschq'},n_results=5)['metadatas'][0]] for z in q]]))"""
                ver, orders = json.loads(
                    subprocess.check_output(
                        [
                            "docker",
                            "run",
                            "--rm",
                            "--pull=never",
                            "--network",
                            "none",
                            "-e",
                            "ANONYMIZED_TELEMETRY=false",
                            "-i",
                            "--entrypoint",
                            "python",
                            "contextq-fastapi:latest",
                            "-c",
                            program,
                        ],
                        input=json.dumps([vec.tolist(), np.array(queries).tolist()]),
                        text=True,
                    )
                )
                record(label + "_chroma_" + ver, docs, orders)
    return {
        "pdf_sha256": history["sha256"]["boschq.pdf"],
        "legacy_parser": legacy,
        "original_chunks": len(chunks),
        "page_chunks": len(pages),
        "archived_results_identical": True,
        "distinct_archived_chunks": len(seen),
        "byte_identical_at_original_index": sum(
            chunks[i] == s for i, s in seen.items()
        ),
        "archive_mismatches": [i for i, s in seen.items() if chunks[i] != s],
        "archived_ranks": history["official_baseline.json"]["group_ranks"],
        "comparisons": cfg,
    }


def campus():
    assert not os.getenv("GEMINI_MODEL")
    models.download(models.DENSE)
    models.download(models.CROSS)
    pages, tests = dataset("test")
    reference = read("results/test.json")
    assert sha(DATA.read_bytes()) == reference["dataset"]
    docs = retrieval.parse(pdf(pages))
    assert docs == retrieval.split(pages)
    vec = models.encode([d["text"] for d in docs])
    raw = read("results/sentences-test.json")["predictions"]
    archived = next(r for r in reference["runs"] if r["mode"] == MODE)["raw"]
    correct_sentences = [
        line.split("|")[0]
        for line in DATA.read_text().split("[test|", 1)[1].splitlines()
        if line.count("|") == 2
    ]
    assert len(set(correct_sentences)) == 48
    rows = []

    def quote(page, text):
        return {"page": page, "text": text}

    def from_response(r):
        if not r["sources"]:
            return None
        return quote(r["sources"][0]["page"], r["answer"])

    for n, ((question, gold, page), pre, old) in enumerate(
        zip(tests, archived, raw, strict=True), 1
    ):
        target = correct_sentences.pop(0) if gold else None
        assert not gold or (gold in target and target in pages[page - 1].splitlines())
        hits = retrieval.search(question, docs, vec, MODE)
        assert [h["chunk_index"] for h in hits] == [
            h["chunk_index"] for h in pre["hits"]
        ]
        pairs = []

        def observe(texts, kind):
            assert kind == models.CROSS
            scores = models.encode(texts, kind)
            assert scores.shape == (len(texts), 1)
            for (q, s), v in zip(texts, scores, strict=True):
                assert q == question
                source = next(h for h in hits if s in h["text"].splitlines())
                pairs.append(dict(**quote(source["page"], s), logit=float(v[0])))
            return scores

        with patch.object(retrieval, "encode", observe):
            events = list(generate(question, hits))
        assert events[-1]["usage"]["calls"] == 0 and len(pairs) == 10
        top = max(pairs, key=lambda x: x["logit"])
        assert abs(top["logit"] - old["logit"]) < 1e-4 and top["text"] == old["answer"]
        output = from_response(
            {"answer": events[0]["text"], "sources": events[-1]["sources"]}
        )
        best = quote(top["page"], top["text"])
        assert output == (best if top["logit"] >= THRESHOLD else None)
        predictions = {
            "overlap": from_response(retrieval.extract(question, hits, 0.4)),
            "overlap_no_gate": from_response(retrieval.extract(question, hits, -100)),
            "first_candidate": quote(pairs[0]["page"], pairs[0]["text"]),
            "cross_no_gate": best,
            "deployed": output,
        }
        scores = {}
        for name, v in predictions.items():
            metric = bool(gold and v and page == v["page"] and gold in v["text"])
            exact = bool(target and v and page == v["page"] and target == v["text"])
            scores[name] = {
                "phrase_page": metric,
                "exact_sentence": exact,
                "abstained": not v,
            }
        rows.append(
            dict(
                id=n,
                question=question,
                gold=gold,
                page=page,
                target=target,
                candidates=pairs,
                outputs=predictions,
                scores=scores,
                events=events,
            )
        )
    totals = {}
    for name in rows[0]["scores"]:
        a = [(r["gold"], r["scores"][name]) for r in rows]
        tp = sum(x["abstained"] for g, x in a if not g)
        fp = sum(x["abstained"] for g, x in a if g)
        fn = 12 - tp
        hits = sum(x["phrase_page"] for g, x in a)
        totals[name] = dict(
            phrase_matches=hits,
            exact_matches=sum(x["exact_sentence"] for g, x in a),
            tp=tp,
            fp=fp,
            fn=fn,
            f1=2 * tp / (2 * tp + fp + fn),
            all_correct=hits + tp,
        )
    tok, session = models.load(models.CROSS)
    sample = tok.encode(rows[0]["question"], rows[0]["candidates"][0]["text"])
    return dict(
        dataset=reference["dataset"],
        models=models.SPECS,
        threshold=THRESHOLD,
        runtime=session.get_providers(),
        inputs=[i.name for i in session.get_inputs()],
        outputs=[i.name for i in session.get_outputs()],
        segments=sorted(set(sample.type_ids)),
        totals=totals,
        rows=rows,
    )


def load():
    runs = []
    for path in sorted(Path("results/k6").glob("*.json")):
        d = read(path)
        with gzip.open(path.with_suffix(".csv.gz"), "rt") as f:
            rows = list(csv.DictReader(f))

        def values(metric):
            return [
                float(r["metric_value"]) for r in rows if r["metric_name"] == metric
            ]

        checks = values("checks")
        requests = values("http_reqs")
        errors = values("http_req_failed")
        ms = values("http_req_duration")
        assert (
            len(checks)
            == len(errors)
            == len(ms)
            == len(requests)
            == d["metrics"]["http_reqs"]["values"]["count"]
        )
        assert sum(errors) == 0 and sum(checks) == len(checks)
        assert all(
            r["status"] == "200" for r in rows if r["metric_name"] == "http_reqs"
        )
        stats = np.percentile(ms, [50, 95])
        assert np.allclose(
            stats,
            [d["metrics"]["http_req_duration"]["values"][k] for k in ["med", "p(95)"]],
            atol=0.001,
        )
        runs.append(
            dict(
                file=path.stem,
                requests=len(requests),
                rps=len(ms) * 1000 / d["duration_ms"],
                p50_p95=stats.tolist(),
                http_error_rate=sum(errors) / len(errors),
                failed_checks=len(checks) - sum(checks),
                sample=d["sample"],
            )
        )
    return {"runs": runs, "requests": sum(r["requests"] for r in runs)}


if __name__ == "__main__":
    action = {"manual": manual, "campus": campus, "k6": load}[sys.argv[1]]
    print(json.dumps(dict(results=action(), metadata=metadata()), indent=2))
