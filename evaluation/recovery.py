"""Opt-in local failure drill. Restores the owned worker even on failure."""

import json
import subprocess
import time
import uuid

import httpx

from evaluation.web import URL, login, metadata, pdf


def stack(*args):
    subprocess.run(["scripts/stack", *args], check=True, stdout=subprocess.DEVNULL)


def ready(c):
    for _ in range(90):
        if c.get("/api/ready").is_success:
            return
        time.sleep(1)
    raise TimeoutError()


def run():
    with httpx.Client(base_url=URL, timeout=60) as c:
        login(c)
        ready(c)
        data = pdf(
            ["The campus library opens at seven in the morning."], uuid.uuid4().hex
        )

        def upload():
            return (
                c.post(
                    "/api/upload",
                    files={"file": ("recovery.pdf", data, "application/pdf")},
                )
                .raise_for_status()
                .json()
            )

        stack("stop", "worker")
        try:
            start = time.perf_counter()
            first = upload()
            ack = time.perf_counter() - start
            key = first["document_id"]
            assert upload()["document_id"] == key
            time.sleep(2)
            assert c.get("/api/jobs", params={"id": key}).json()["state"] == "queued"
        finally:
            resume = time.perf_counter()
            stack("start", "worker")
        for _ in range(300):
            job = c.get("/api/jobs", params={"id": key}).json()
            if job["state"] == "ready":
                break
            time.sleep(0.2)
        finished = time.perf_counter()
        assert job["state"] == "ready" and job["attempts"] == 1
        stack("restart", "api")
        ready(c)
        r = c.post(
            "/api/ask-stream",
            json={"document_id": key, "question": "When does the campus library open?"},
        )
        assert "seven" in r.text and "[DONE]" in r.text
        c.delete("/api/documents", params={"id": key}).raise_for_status()
        return dict(
            metadata=metadata(),
            ack_ms=ack * 1000,
            from_worker_start_ms=(finished - resume) * 1000,
            total_ms=(finished - start) * 1000,
            attempts=job["attempts"],
            duplicate_same_job=True,
            post_api_restart_answer=True,
        )


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
