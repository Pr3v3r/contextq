"""Loopback-only k6 orchestration with per-run origin, sample and summary artifacts."""

import json
import os
import subprocess
import sys
import time
import uuid
from pathlib import Path

import httpx

from evaluation.web import URL, dataset, login, metadata, pdf

K6 = (
    "grafana/k6@sha256:e66db15b860113878fa74670e31f5e274830b7b6e42c8bff28b2f2d86a257603"
)


def command(*args):
    return subprocess.check_output(args, text=True).strip()


def run(out):
    out.mkdir(parents=True, exist_ok=False)
    with httpx.Client(base_url=URL, timeout=60) as c:
        login(c)
        pages, _ = dataset("dev")
        key = (
            c.post(
                "/api/upload",
                files={
                    "file": (
                        "load.pdf",
                        pdf(pages, uuid.uuid4().hex),
                        "application/pdf",
                    )
                },
            )
            .raise_for_status()
            .json()["document_id"]
        )
        try:
            for _ in range(120):
                if c.get("/api/jobs", params={"id": key}).json()["state"] == "ready":
                    break
                time.sleep(0.5)
            else:
                raise TimeoutError()
            for mode in ("unique", "repeated"):
                for n in (10, 25, 50, 100):
                    name = f"{mode}-{n}"
                    env = dict(
                        os.environ,
                        CLIENTS=str(n),
                        MODE=mode,
                        DOCUMENT=key,
                        RUN=uuid.uuid4().hex[:6],
                    )
                    args = [
                        "docker",
                        "run",
                        "--rm",
                        "--network",
                        "contextq2_default",
                        "-i",
                        "-v",
                        f"{out.resolve()}:/results",
                    ]
                    for field in [
                        "CLIENTS",
                        "MODE",
                        "DOCUMENT",
                        "SERVICE_TOKEN",
                        "RUN",
                    ]:
                        args += ["-e", field]
                    args += [
                        K6,
                        "run",
                        "--quiet",
                        "--out",
                        f"csv=/results/{name}.csv.gz",
                        "-",
                    ]
                    with Path("evaluation/load.js").open() as script:
                        proc = subprocess.Popen(
                            args,
                            env=env,
                            stdin=script,
                            stdout=subprocess.PIPE,
                            text=True,
                        )
                        time.sleep(1.5)
                        stats = command(
                            "docker",
                            "stats",
                            "--no-stream",
                            "--format",
                            "{{.Name}} {{.CPUPerc}} {{.MemUsage}}",
                            "contextq2-api-1",
                            "contextq2-redis-1",
                            "contextq2-postgres-1",
                        )
                        result = json.loads(proc.communicate(timeout=60)[0])
                    result.update(
                        metadata=metadata(),
                        clients=n,
                        mode=mode,
                        sample=stats,
                        exit=proc.returncode,
                    )
                    (out / (name + ".json")).write_text(json.dumps(result, indent=2))
                    print(name, result["metrics"]["http_reqs"]["values"], flush=True)
        finally:
            c.delete("/api/documents", params={"id": key}).raise_for_status()


if __name__ == "__main__":
    run(Path(sys.argv[1]))
