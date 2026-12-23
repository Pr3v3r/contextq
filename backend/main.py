"""Internal HTTP API. Only the authenticated Next.js gateway can assert an owner."""

import asyncio
import hashlib
import json
import os
import re
import secrets
import time
import uuid
from contextlib import asynccontextmanager, suppress
from typing import Annotated

import numpy as np
from fastapi import Depends, FastAPI, Header, HTTPException, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response, StreamingResponse
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from psycopg.types.json import Jsonb
from pydantic import BaseModel, ConfigDict, Field

from backend.answers import (
    AnswerError,
    generate,
    greeting,
    mode,
    retrieval_question,
    summary_request,
)
from backend.jobs import STATUS, cache, dispatch, pool, queue, register
from backend.models import CROSS, DENSE, load
from backend.retrieval import search
from backend.selection import INDEX_VERSION, MODE

provider = TracerProvider()
if os.getenv("OTEL_EXPORTER_OTLP_TRACES_ENDPOINT"):
    provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
tracer = provider.get_tracer("contextq")
requests = Counter("contextq_requests", "Responses", ["route", "code"])
seconds = Histogram("contextq_duration_seconds", "Time by stage", ["stage"])
hits = Counter("contextq_cache_hits", "Retrieval cache hits")
calls = Counter("contextq_provider_calls", "Completed model calls")
tokens = Counter("contextq_provider_tokens", "Provider reported tokens")


def log(event, **fields):
    print(json.dumps({"event": event, **fields}), flush=True)


async def sweeper():
    tick = 0
    while True:
        try:
            await asyncio.to_thread(dispatch)
            if tick % 10 == 0:
                alive = await asyncio.to_thread(queue.control.ping, timeout=1)
                if alive:
                    cache.setex("worker-alive", 30, 1)
        except Exception:
            log("dispatch_unavailable")
        tick += 1
        await asyncio.sleep(1)


@asynccontextmanager
async def lifespan(app):
    if len(os.getenv("SERVICE_TOKEN", "")) < 32:
        raise RuntimeError("Set SERVICE_TOKEN (32+ chars)")
    if mode() not in {"gemini", "extractive"}:
        raise RuntimeError("Invalid ANSWER_MODE")
    load(DENSE)
    load(CROSS)
    task = asyncio.create_task(sweeper())
    yield
    task.cancel()
    with suppress(asyncio.CancelledError):
        await task
    pool().close()
    pool.cache_clear()


app = FastAPI(
    title="ContextQ internal",
    lifespan=lifespan,
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)


@app.middleware("http")
async def telemetry(request: Request, call_next):
    start = time.perf_counter()
    with tracer.start_as_current_span("http.request", record_exception=False) as span:
        try:
            response = await call_next(request)
        except Exception:
            response = JSONResponse({"detail": "service_unavailable"}, 503)
        route = getattr(request.scope.get("route"), "path", "unknown")
        span.set_attribute("http.route", route)
        span.set_attribute("http.response.status_code", response.status_code)
        requests.labels(route, response.status_code).inc()
        if route not in ("/health", "/ready", "/metrics"):
            log(
                "request",
                route=route,
                status=response.status_code,
                headers_ms=round((time.perf_counter() - start) * 1000, 2),
            )
        response.headers["Cache-Control"] = "private, no-store"
        return response


@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    return JSONResponse({"detail": "invalid_request"}, 422)


def service(authorization: str = Header("")):
    if not secrets.compare_digest(
        authorization.encode(), ("Bearer " + os.environ["SERVICE_TOKEN"]).encode()
    ):
        raise HTTPException(401, "unauthorized")


def owner(request: Request, x_owner: str = Header(""), _=Depends(service)):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", x_owner):
        raise HTTPException(401, "unauthorized")
    # Shared, fixed-minute budgets for expensive public operations. /query is internal.
    route = request.scope["route"].path
    if route in {"/process-pdf", "/ask", "/ask-stream"}:
        bucket, limit = ("upload", 20) if route == "/process-pdf" else ("answer", 60)
        uid = hashlib.sha256(x_owner.encode()).hexdigest()
        key = f"budget:{bucket}:{uid}:{int(time.time()) // 60}"
        with cache.pipeline() as tx:
            count, _ = tx.incr(key).expire(key, 120).execute()
        if count > limit:
            raise HTTPException(429, "rate_limited", headers={"Retry-After": "60"})
    return x_owner


Owner = Annotated[str, Depends(owner)]


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/ready")
def ready():
    with pool().connection() as db:
        db.execute('SELECT state FROM "Document" LIMIT 0')
    if not cache.get("worker-alive"):
        raise HTTPException(503, "worker_unavailable")
    return {"status": "ready"}


@app.get("/metrics", dependencies=[Depends(service)])
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.post("/process-pdf", status_code=202)
def upload(file: UploadFile, user: Owner):
    data = file.file.read(4 * 1024 * 1024 + 1)
    if len(data) > 4 * 1024 * 1024:
        raise HTTPException(413, "too_large")
    if file.content_type != "application/pdf" or not data.startswith(b"%PDF-"):
        raise HTTPException(400, "invalid_pdf")
    return register(
        user, (file.filename or "upload.pdf").replace("\x00", "")[:180], data
    )


def owned(user, key, columns):
    with pool().connection() as db:
        row = db.execute(
            f'SELECT {columns} FROM "Document" WHERE "userId"=%s AND "documentId"=%s',
            (user, key),
        ).fetchone()
    if not row:
        raise HTTPException(404, "not_found")
    return row


@app.get("/jobs/{key}")
def status(key: str, user: Owner):
    return owned(user, key, STATUS)


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    question: str = Field(min_length=1, max_length=1500, pattern=r"^[^\x00]+$")
    document_id: str = Field(min_length=1, max_length=200)
    page: int | None = Field(default=None, ge=1, le=120)


def retrieve(q, user):
    row = owned(user, q.document_id, "id,state,version")
    if row["state"] != "ready" or row["version"] != INDEX_VERSION:
        raise HTTPException(409, "not_indexed")
    key = (
        "rank:"
        + hashlib.sha256(
            json.dumps(
                [user, row["id"], INDEX_VERSION, MODE, q.page, q.question]
            ).encode()
        ).hexdigest()
    )
    # Store only indices and scores. Deletion makes this key unreachable immediately.
    cached = cache.get(key)
    data = owned(user, q.document_id, "chunks" if cached else "chunks,vectors")
    chunks = data["chunks"]
    if cached:
        hits.inc()
        return row["id"], [
            dict(**chunks[h["chunk_index"]], **h) for h in json.loads(cached)
        ]
    with (
        seconds.labels("retrieval").time(),
        tracer.start_as_current_span("retrieve", record_exception=False),
    ):
        found = search(
            q.question,
            chunks,
            np.frombuffer(data["vectors"], "<f4").reshape(len(chunks), -1),
            MODE,
            q.page,
        )
    cache.setex(
        key,
        300,
        json.dumps(
            [{k: h[k] for k in ("chunk_index", "score", "similarity")} for h in found]
        ),
    )
    return row["id"], found


@app.post("/query")
def query(q: Question, user: Owner):
    return {"chunks": retrieve(q, user)[1]}


def prepare_answer(q, user):
    row = owned(user, q.document_id, "id,state,version")
    if row["state"] != "ready" or row["version"] != INDEX_VERSION:
        raise HTTPException(409, "not_indexed")
    history = []
    if mode() == "gemini":
        with pool().connection() as db:
            history = list(
                reversed(
                    db.execute(
                        'SELECT role,left(content,1200) AS content FROM "Message" WHERE "userId"=%s AND "documentId"=%s ORDER BY "createdAt" DESC LIMIT 6',
                        (user, row["id"]),
                    ).fetchall()
                )
            )
        if greeting(q.question):
            return row["id"], [], history
    key, found = retrieve(
        q.model_copy(update={"question": retrieval_question(q.question, history)}), user
    )
    if mode() == "gemini" and summary_request(q.question) and q.page is None:
        chunks = owned(user, q.document_id, "chunks")["chunks"]
        indices = list(
            dict.fromkeys(
                int(i) for i in np.linspace(0, len(chunks) - 1, min(20, len(chunks)))
            )
        )
        merged = {h["chunk_index"]: h for h in found}
        for i in indices:
            merged.setdefault(i, dict(chunks[i], chunk_index=i))
        found = list(merged.values())
    return key, found, history


def answer_events(q, user, key, found, history=()):
    with (
        seconds.labels("answer").time(),
        tracer.start_span("answer", record_exception=False),
    ):
        text = ""
        for event in generate(q.question, found, history, summary_request(q.question)):
            if "text" in event:
                text += event["text"]
                yield event
            else:
                meta = event
        if not text.strip():
            raise RuntimeError("empty_answer")
        usage = meta["usage"]
        calls.inc(usage["calls"])
        tokens.inc(usage.get("totalTokenCount", 0))
        if text.strip() == "INSUFFICIENT":
            meta["sources"] = []
        message = str(uuid.uuid4())
        with pool().connection() as db:
            db.execute(
                """INSERT INTO "Message"(id,"documentId","userId",role,content,"createdAt")
            VALUES (%s,%s,%s,'user',%s,clock_timestamp())""",
                (str(uuid.uuid4()), key, user, q.question),
            )
            db.execute(
                """INSERT INTO "Message"(id,"documentId","userId",role,content,sources,answered,usage,"createdAt")
            VALUES (%s,%s,%s,'assistant',%s,%s,%s,%s,clock_timestamp()+interval '1 millisecond')""",
                (
                    message,
                    key,
                    user,
                    text,
                    Jsonb(meta["sources"]),
                    bool(meta["sources"]),
                    Jsonb(usage),
                ),
            )
        yield {"id": message, **meta}


@app.post("/ask")
def ask(q: Question, user: Owner):
    try:
        events = list(answer_events(q, user, *prepare_answer(q, user)))
    except AnswerError as exc:
        raise HTTPException(
            429 if str(exc) == "gemini_quota" else 503, str(exc)
        ) from None
    return {"answer": "".join(e.get("text", "") for e in events), **events[-1]}


@app.post("/ask-stream")
def stream(q: Question, user: Owner):
    key, found, history = prepare_answer(q, user)

    def frames():
        try:
            for event in answer_events(q, user, key, found, history):
                yield "data: " + json.dumps(event) + "\n\n"
            yield "data: [DONE]\n\n"
        except AnswerError as exc:
            yield "data: " + json.dumps({"error": str(exc)}) + "\n\n"
        except Exception:
            log("answer_failed")
            yield 'data: {"error":"answer_failed"}\n\n'

    return StreamingResponse(
        frames(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no"}
    )
