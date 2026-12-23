"""Postgres owns job state. Redis delivery is repeatable and contains only a UUID."""

import hashlib
import logging
import os
import uuid
from functools import lru_cache

from celery import Celery
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool
from redis import Redis

from backend.retrieval import encode, parse
from backend.selection import INDEX_VERSION

logging.getLogger("pypdf").disabled = True
logging.getLogger("pypdf").setLevel(logging.CRITICAL)
BROKER = os.getenv("REDIS_URL", "redis://localhost:6379/0")
cache = Redis.from_url(BROKER, socket_timeout=2, socket_connect_timeout=2)
queue = Celery("contextq", broker=BROKER)
queue.conf.update(
    task_ignore_result=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_time_limit=150,
    task_serializer="json",
    accept_content=["json"],
    broker_transport_options={"visibility_timeout": 200, "max_retries": 1},
    task_publish_retry=False,
)
MAX_ATTEMPTS = 3


@lru_cache
def pool():
    return ConnectionPool(
        os.environ["DATABASE_URL"],
        min_size=1,
        open=True,
        max_size=8,
        timeout=5,
        kwargs={"row_factory": dict_row, "connect_timeout": 4},
    )


STATUS = """id,"documentId" AS document_id,filename,state,attempts,error,"totalChunks" AS total_chunks"""


def register(owner, name, data):
    key = str(uuid.uuid4())
    digest = hashlib.sha256(data).hexdigest()
    with pool().connection() as db:
        return db.execute(
            f"""INSERT INTO "Document"
          (id,"documentId","userId",filename,"totalChunks",state,digest,payload,deadline)
          VALUES (%s,%s,%s,%s,0,'queued',%s,%s,now())
          ON CONFLICT ("userId",digest) DO UPDATE SET digest=EXCLUDED.digest
          RETURNING {STATUS}""",
            (key, key, owner, name, digest, data),
        ).fetchone()


def dispatch():
    # Only reserve due rows. A crash between commit and publish delays, never loses, work.
    with pool().connection() as db:
        db.execute(
            """UPDATE "Document" SET state='failed',error='attempts_exhausted',payload=NULL
                   WHERE deadline<=now() AND state='processing' AND attempts>=%s""",
            (MAX_ATTEMPTS,),
        )
        rows = db.execute("""UPDATE "Document" SET deadline=now()+interval '30 seconds',state='queued'
          WHERE id IN (SELECT id FROM "Document" WHERE state IN ('queued','processing','retry')
          AND deadline<=now() ORDER BY deadline LIMIT 16 FOR UPDATE SKIP LOCKED) RETURNING id""").fetchall()
    for r in rows:
        ingest.delay(r["id"])


@queue.task
def ingest(key):
    with pool().connection() as db:
        job = db.execute(
            """UPDATE "Document" SET attempts=attempts+1,state='processing',
             deadline=now()+interval '180 seconds' WHERE id=%s AND state='queued'
             RETURNING payload,attempts""",
            (key,),
        ).fetchone()
    if not job:
        return
    attempt = job["attempts"]
    try:
        chunks = parse(job["payload"])
        vectors = encode([c["text"] for c in chunks]).astype("<f4").tobytes()
    except Exception as exc:
        invalid = (
            isinstance(exc, ValueError) and str(exc) == "unreadable_or_oversize_pdf"
        )
        retry = not invalid and attempt < MAX_ATTEMPTS
        with pool().connection() as db:
            db.execute(
                """UPDATE "Document" SET state=%s,error=%s,
              deadline=now()+make_interval(secs=>%s),payload=CASE WHEN %s THEN payload END
              WHERE id=%s AND state='processing' AND attempts=%s""",
                (
                    "retry" if retry else "failed",
                    "invalid_pdf" if invalid else "index_failed",
                    2**attempt,
                    retry,
                    key,
                    attempt,
                ),
            )
        return
    with pool().connection() as db:
        db.execute(
            """UPDATE "Document" SET state='ready',payload=NULL,chunks=%s,vectors=%s,
              "totalChunks"=%s,version=%s,deadline=NULL,error=NULL,"finishedAt"=now()
              WHERE id=%s AND state='processing' AND attempts=%s""",
            (Jsonb(chunks), vectors, len(chunks), INDEX_VERSION, key, attempt),
        )
