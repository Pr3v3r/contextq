"""Opt-in tests use disposable users and local services only."""

import os
import time
import uuid

import httpx
import pytest

from backend import jobs
from backend.tests.test_core import pdf

pytestmark = pytest.mark.skipif(
    os.getenv("STACK_TEST") != "1",
    reason="requires local database, API, worker and Redis",
)


@pytest.fixture
def account():
    assert os.environ["FASTAPI_URL"] == "http://127.0.0.1:58000"
    user = "test-" + uuid.uuid4().hex
    with jobs.pool().connection() as db:
        db.execute('INSERT INTO "User"(id,"updatedAt") VALUES(%s,now())', (user,))
    try:
        with httpx.Client(
            base_url=os.environ["FASTAPI_URL"],
            headers={
                "Authorization": "Bearer " + os.environ["SERVICE_TOKEN"],
                "X-Owner": user,
            },
            timeout=20,
        ) as c:
            yield c
    finally:
        with jobs.pool().connection() as db:
            db.execute('DELETE FROM "User" WHERE id=%s', (user,))


def post(c, data):
    r = c.post("/process-pdf", files={"file": ("study.pdf", data, "application/pdf")})
    assert r.status_code == 202
    return r.json()["document_id"]


def wait(c, key):
    for _ in range(400):
        r = c.get("/jobs/" + key).json()
        if r["state"] in ("ready", "failed"):
            return r
        time.sleep(0.1)
    raise AssertionError("worker timeout")


def test_e2e(account):
    c = account
    assert c.get("/ready").status_code == 200
    assert c.get("/metrics", headers={"Authorization": "wrong"}).status_code == 401
    assert (
        c.post(
            "/query",
            json={"question": "anything", "document_id": "x"},
            headers={"Authorization": ""},
        ).status_code
        == 401
    )
    data = pdf(["The library closes at midnight.", "The shuttle departs at sunrise."])
    key = post(c, data)
    assert post(c, data) == key
    assert wait(c, key)["state"] == "ready"
    q = {"question": "When does the library close?", "document_id": key}
    a = c.post("/query", json=q).json()
    assert c.post("/query", json=q).json() == a
    assert c.post("/query", json=q | {"page": 2}).json()["chunks"][0]["page"] == 2
    for path in ("/query", "/ask", "/ask-stream"):
        assert c.post(path, json=q, headers={"X-Owner": "other"}).status_code == 404
    assert c.get("/jobs/" + key, headers={"X-Owner": "other"}).status_code == 404
    assert c.post("/query", json=q | {"owner": "other"}).status_code == 422
    assert "midnight" in c.post("/ask", json=q).json()["answer"]
    answer = c.post("/ask-stream", json=q)
    assert (
        "midnight" in answer.text
        and "[DONE]" in answer.text
        and "sources" in answer.text
    )
    assert "contextq_cache_hits_total" in c.get("/metrics").text
    with jobs.pool().connection() as db:
        row = db.execute(
            'SELECT payload,attempts FROM "Document" WHERE id=%s', (key,)
        ).fetchone()
        assert row == {"payload": None, "attempts": 1}
        assert (
            db.execute(
                'SELECT count(*) n FROM "Message" WHERE "documentId"=%s', (key,)
            ).fetchone()["n"]
            == 4
        )


def test_invalid(account):
    assert wait(account, post(account, b"%PDF-malformed"))["error"] == "invalid_pdf"


def test_retry(account, monkeypatch):
    # Reserve before making the job visible to the real dispatcher.
    key = str(uuid.uuid4())
    with jobs.pool().connection() as db:
        db.execute(
            """INSERT INTO "Document"
          (id,"documentId","userId",filename,"totalChunks",state,payload,deadline)
          VALUES (%s,%s,%s,'test.pdf',0,'queued',%s,now()+interval '30 seconds')""",
            (
                key,
                key,
                account.headers["X-Owner"],
                pdf(["A sentence about public transit."]),
            ),
        )

    def fail(_):
        raise RuntimeError()

    with monkeypatch.context() as patch:
        patch.setattr(jobs, "encode", fail)
        jobs.ingest.run(key)
    assert account.get("/jobs/" + key).json()["state"] == "retry"
    assert wait(account, key)["attempts"] == 2
    assert account.get("/jobs/" + key).json()["state"] == "ready"
