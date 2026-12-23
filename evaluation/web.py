"""Black-box local Auth.js + Next + worker + streamed Q&A benchmark."""

import json
import re
import sys
import time
import uuid

import httpx
import numpy as np

from backend.tests.test_core import pdf
from evaluation.baseline import metadata
from evaluation.experiment import dataset

URL = "http://localhost:3000"


def login(c):
    assert c.get("/api/documents").status_code == 401
    probe = {"id": str(uuid.uuid4())}
    assert (
        c.get("/api/jobs", params=probe, headers={"X-Owner": "forged"}).status_code
        == 401
    )
    page = c.get("/login").text
    assert "Open local study space" in page
    action = re.search(r'name="(\$ACTION_ID_[^"]+)"', page)[1]
    r = c.post("/login", files={action: (None, "")}, headers={"Origin": URL})
    assert r.status_code in [302, 303], r.status_code
    assert c.get("/dashboard").status_code == 200
    assert c.get("/api/documents").status_code == 200
    assert (
        c.get(
            "/api/jobs", params=probe, headers={"Origin": "https://example.invalid"}
        ).status_code
        == 403
    )


def measure(count):
    pages, questions = dataset("dev")
    jobs = []
    answers = []
    with httpx.Client(base_url=URL, timeout=60) as c:
        login(c)
        assert c.get("/api/ready").is_success
        for _ in range(count):
            data = pdf(pages, uuid.uuid4().hex)
            start = time.perf_counter()
            r = c.post(
                "/api/upload", files={"file": ("Campus.pdf", data, "application/pdf")}
            )
            ack = time.perf_counter() - start
            assert r.status_code == 202, r.status_code
            key = r.json()["document_id"]
            for _ in range(600):
                job = c.get("/api/jobs", params={"id": key}).raise_for_status().json()
                if job["state"] in ("ready", "failed"):
                    break
                time.sleep(0.1)
            elapsed = time.perf_counter() - start
            if not jobs:
                # The gateway must replace browser-supplied identity with the session owner.
                assert (
                    c.get(
                        "/api/jobs", params={"id": key}, headers={"X-Owner": "forged"}
                    ).status_code
                    == 200
                )
            jobs.append(
                dict(
                    bytes=len(data),
                    ack_ms=ack * 1000,
                    completion_ms=elapsed * 1000,
                    attempts=job["attempts"],
                    state=job["state"],
                    chunks=job["total_chunks"],
                )
            )
            assert job["state"] == "ready"
            if len(jobs) == count:
                for q, gold, p in questions[: min(30, count * 4)]:
                    t = time.perf_counter()
                    first = None
                    with c.stream(
                        "POST",
                        "/api/ask-stream",
                        json={"question": q, "document_id": key},
                    ) as s:
                        s.raise_for_status()
                        done = False
                        for line in s.iter_lines():
                            if not line.startswith("data: "):
                                continue
                            if line == "data: [DONE]":
                                done = True
                                break
                            event = json.loads(line[6:])
                            if "text" in event and first is None:
                                first = (time.perf_counter() - t) * 1000
                            if "id" in event:
                                meta = event
                    assert done and first and meta["usage"]["calls"] == 0
                    answers.append(
                        dict(
                            first_text_ms=first,
                            complete_ms=(time.perf_counter() - t) * 1000,
                            usage=meta["usage"],
                            sources=len(meta["sources"]),
                        )
                    )
                history = (
                    c.get("/api/messages", params={"documentId": key})
                    .raise_for_status()
                    .json()["messages"]
                )
                assert len(history) == 2 * len(answers) and history[1]["sources"]
                assert (
                    c.post(
                        "/api/feedback", json={"id": history[1]["id"], "helpful": True}
                    ).status_code
                    == 204
                )
            assert c.delete("/api/documents", params={"id": key}).status_code == 204
            assert c.get("/api/jobs", params={"id": key}).status_code == 404
    metrics = {
        k: np.percentile([r[k] for r in rows], [50, 95]).tolist()
        for rows in [jobs, answers]
        for k in rows[0]
        if k.endswith("_ms")
    }
    return dict(
        metadata=metadata(),
        provider="extractive",
        jobs=jobs,
        answers=answers,
        percentiles=metrics,
        serial_docs_s=len(jobs) * 1000 / sum(r["completion_ms"] for r in jobs),
    )


if __name__ == "__main__":
    print(json.dumps(measure(int(sys.argv[1])), indent=2))
