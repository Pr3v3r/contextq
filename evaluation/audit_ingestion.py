"""Paired local control. Never run against a deployed database or expose this test server."""

import hashlib
import json
import time
from contextlib import contextmanager

import numpy as np
from fastapi import UploadFile

from backend import jobs, main
from backend.tests.test_core import pdf
from evaluation.audit_stack import API, WORKER, guard, process, ready, tenant
from evaluation.baseline import metadata
from evaluation.experiment import dataset

# Register the reference handler only within the disposable benchmark server.
if __name__ == "evaluation.audit_ingestion":

    @main.app.post("/validation-inline")
    def inline(file: UploadFile, user: main.Owner):
        task = main.upload(file, user)
        jobs.ingest.run(task["id"])
        return main.status(task["document_id"], user)

    app = main.app


@contextmanager
def observer():
    with jobs.pool().connection() as db:
        db.execute("""
        CREATE TABLE audit_marks (id text,stage text, ts timestamptz DEFAULT clock_timestamp());
        CREATE FUNCTION audit_transition() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
         IF TG_OP='INSERT' OR NEW.state IS DISTINCT FROM OLD.state THEN
           INSERT INTO audit_marks(id,stage) VALUES (NEW.id,NEW.state);
         END IF;
         IF TG_OP='INSERT' AND NEW.filename='inline.pdf' THEN
            NEW.deadline=clock_timestamp()+interval '1 hour';
         END IF;
         RETURN NEW;
        END $$;
        CREATE TRIGGER measure_ingest BEFORE INSERT OR UPDATE ON "Document"
          FOR EACH ROW EXECUTE FUNCTION audit_transition();
        """)
    try:
        yield
    finally:
        with jobs.pool().connection() as db:
            db.execute(
                'DROP TRIGGER measure_ingest ON "Document"; DROP FUNCTION audit_transition(); DROP TABLE audit_marks;'
            )


def once(c, arm, data):
    sync = arm == "inline"
    t = time.perf_counter()
    response = c.post(
        "/validation-inline" if sync else "/process-pdf",
        files={"file": (arm + ".pdf", data, "application/pdf")},
    )
    ack = time.perf_counter() - t
    assert response.status_code == (200 if sync else 202)
    job = response.json()
    assert job["state"] == ("ready" if sync else "queued")
    key = job["document_id"]
    while job["state"] not in ("ready", "failed") and time.perf_counter() - t < 30:
        time.sleep(0.01)
        job = c.get("/jobs/" + key).raise_for_status().json()
    elapsed = time.perf_counter() - t
    assert (
        job["state"] == "ready" and job["attempts"] == 1 and job["total_chunks"] == 24
    )
    with jobs.pool().connection() as db:
        marks = db.execute(
            "SELECT stage,ts FROM audit_marks WHERE id=%s ORDER BY ts", (key,)
        ).fetchall()
        buf = db.execute(
            'SELECT vectors FROM "Document" WHERE id=%s', (key,)
        ).fetchone()["vectors"]
    assert [m["stage"] for m in marks] == ["queued", "processing", "ready"]
    q, s, e = [m["ts"] for m in marks]
    return {
        "status": response.status_code,
        "http_ms": ack * 1000,
        "observed_ms": elapsed * 1000,
        "queued_to_claim_ms": (s - q).total_seconds() * 1000,
        "claim_to_ready_ms": (e - s).total_seconds() * 1000,
        "queued_to_ready_ms": (e - q).total_seconds() * 1000,
        "db_events": {m["stage"]: m["ts"].isoformat() for m in marks},
        "vector_hash": hashlib.sha256(buf).hexdigest(),
        "chunks": job["total_chunks"],
        "attempts": job["attempts"],
    }


def compare():
    guard()
    server = API.copy()
    server[1] = "evaluation.audit_ingestion:app"
    pages, _ = dataset("dev")
    with (
        observer(),
        process(server),
        process(WORKER),
        tenant() as left,
        tenant() as right,
    ):
        ready(left)
        pairs = []
        for i in range(13):
            data = pdf(pages, "validation-pair-" + str(i))
            pair = {
                "pair": i,
                "warmup": i == 0,
                "bytes": len(data),
                "pdf": hashlib.sha256(data).hexdigest(),
            }
            order = ["inline", "async"] if i % 2 == 0 else ["async", "inline"]
            pair["order"] = order
            for arm in order:
                pair[arm] = once(left if arm == "inline" else right, arm, data)
            assert pair["inline"]["vector_hash"] == pair["async"]["vector_hash"]
            pairs.append(pair)
    metrics = {}
    for arm in ["inline", "async"]:
        metrics[arm] = {
            k: np.percentile([p[arm][k] for p in pairs[1:]], [50, 95]).tolist()
            for k in pairs[0][arm]
            if k.endswith("_ms")
        }
    return {"metadata": metadata(), "arm_percentiles_ms": metrics, "pairs": pairs}


if __name__ == "__main__":
    print(json.dumps(compare(), indent=2))
