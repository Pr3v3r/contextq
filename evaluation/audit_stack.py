"""Local only. Requires the empty, dedicated Compose validation project below."""

import hashlib
import json
import os
import subprocess
import sys
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

import httpx

from backend import jobs
from backend.tests.test_core import pdf
from evaluation.baseline import metadata

URL = "http://127.0.0.1:58000"
WORKER = [
    "celery",
    "-A",
    "backend.jobs:queue",
    "worker",
    "--pool=solo",
    "--concurrency=1",
    "--without-gossip",
    "--without-mingle",
    "--loglevel=WARNING",
]
API = [
    "uvicorn",
    "backend.main:app",
    "--port",
    "58000",
    "--host",
    "127.0.0.1",
    "--no-access-log",
]


def guard():
    assert os.environ["FASTAPI_URL"] == URL and not os.getenv("GEMINI_MODEL")
    assert os.environ["REDIS_URL"] == "redis://127.0.0.1:56379/0"
    assert "@127.0.0.1:55432/contextq" in os.environ["DATABASE_URL"]
    ids = subprocess.check_output(
        [
            "docker",
            "ps",
            "--filter",
            "label=com.docker.compose.project=cq-final-audit",
            "--format",
            "{{.Ports}}",
        ],
        text=True,
    )
    assert all(f"127.0.0.1:{p}->" in ids for p in [55432, 56379])
    with jobs.pool().connection() as db:
        assert not db.execute('SELECT id FROM "User" LIMIT 1').fetchone()


@contextmanager
def process(args):
    with Path(".local/validation-services.log").open("a") as output:
        p = subprocess.Popen(
            [sys.executable, "-m", *args], stdout=output, stderr=output
        )
        try:
            yield p
        finally:
            if p.poll() is None:
                p.terminate()
                p.wait(timeout=30)


@contextmanager
def tenant():
    owner = "test-" + uuid.uuid4().hex
    with jobs.pool().connection() as db:
        db.execute('INSERT INTO "User"(id,"updatedAt") VALUES(%s,now())', (owner,))
    try:
        with httpx.Client(
            base_url=URL,
            headers={
                "Authorization": "Bearer " + os.environ["SERVICE_TOKEN"],
                "X-Owner": owner,
            },
            timeout=30,
            trust_env=False,
        ) as c:
            yield c
    finally:
        with jobs.pool().connection() as db:
            db.execute('DELETE FROM "User" WHERE id=%s', (owner,))


def ready(c):
    for _ in range(150):
        try:
            if c.get("/ready").status_code == 200:
                return
        except httpx.TransportError:
            pass
        time.sleep(0.2)
    raise TimeoutError("Stack readiness")


def crash():
    guard()
    data = pdf(["The campus library closes at midnight. " * 10] * 110)
    with tenant() as c:
        with process(API):
            with process(WORKER) as worker:
                ready(c)
                args = dict(files={"file": ("synthetic.pdf", data, "application/pdf")})
                key = (
                    c.post("/process-pdf", **args)
                    .raise_for_status()
                    .json()["document_id"]
                )

                def status():
                    return c.get("/jobs/" + key).raise_for_status().json()

                for _ in range(1000):
                    if status()["state"] == "processing":
                        break
                    time.sleep(0.01)
                else:
                    raise AssertionError("worker never claimed job")
                worker.kill()
                worker.wait(5)
                t = time.monotonic()
                before = status()
                assert before["state"] == "processing" and before["attempts"] == 1
                assert c.post("/process-pdf", **args).json()["document_id"] == key
                print(
                    "Worker killed after claim. Waiting for the real 180 s lease.",
                    file=sys.stderr,
                    flush=True,
                )
            with process(WORKER):
                for _ in range(450):
                    end = status()
                    if end["state"] in ["failed", "ready"]:
                        break
                    time.sleep(0.5)
                elapsed = time.monotonic() - t
                assert end["state"] == "ready" and end["attempts"] == 2, end["state"]
                q = {"document_id": key, "question": "When does the library close?"}
                assert (
                    "midnight"
                    in c.post("/query", json=q)
                    .raise_for_status()
                    .json()["chunks"][0]["text"]
                )
        with process(WORKER), process(API):
            ready(c)
            # Use a different cache key and a metadata filter after process restarts.
            after = (
                c.post("/query", json=q | {"page": 110})
                .raise_for_status()
                .json()["chunks"]
            )
            assert after and after[0]["page"] == 110 and "midnight" in after[0]["text"]
            with jobs.pool().connection() as db:
                row = db.execute(
                    'SELECT count(*) AS n FROM "Document" WHERE id=%s AND payload IS NULL AND vectors IS NOT NULL',
                    (key,),
                ).fetchone()
                assert row["n"] == 1
    return {
        "metadata": metadata(),
        "sha256": hashlib.sha256(data).hexdigest(),
        "pages": 110,
        "interrupted": "processing",
        "worker_exit": worker.returncode,
        "retry_seconds_to_ready": elapsed,
        "attempts": end["attempts"],
        "chunks": end["total_chunks"],
        "same_id_on_resubmit": True,
        "durable_rows": row["n"],
        "fresh_page_110_after_restart": True,
    }


if __name__ == "__main__":
    print(json.dumps(crash(), indent=2))
