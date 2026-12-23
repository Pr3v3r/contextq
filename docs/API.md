# HTTP contract

The browser uses the Next.js origin. Auth.js sets an HTTP-only session cookie. Client code sends no API key and cannot select a tenant. Mutations check the Origin header when present. Send a Content-Length for POST requests. All examples use fictional data.

| Browser endpoint | Input | Result |
|---|---|---|
| GET /api/ready | None | 200 ready or 503 unavailable |
| POST /api/upload | multipart file, application/pdf, ≤4 MiB | 202 job including document_id, filename, state, attempts, error and total_chunks. A duplicate returns its existing state. |
| GET /api/jobs?id=UUID | Document identifier | Owned job status. Poll about once per second until ready or failed. |
| GET /api/documents | Session | documents array with documentId, filename, createdAt, state and totalChunks. No payloads or vectors. |
| POST /api/ask-stream | JSON below, up to 16 KiB | text/event-stream |
| GET /api/messages?documentId=UUID | Owned identifier | messages array with id, role, content, sources and helpful, oldest first |
| POST /api/feedback | JSON with assistant message id and Boolean helpful | 204. Replaces earlier vote. |
| DELETE /api/documents?id=UUID | Owned identifier | 204. Removes stored row, vectors and related messages. Backups and historical external objects are separate. |

```json
{"document_id":"00000000-0000-0000-0000-000000000001","question":"When does the library open?","page":1}
```

Page is optional and one-based. The question must contain 1–1500 nonblank characters after trimming. An unknown field is rejected. A successful stream has one or more text events, one metadata event and a terminal marker. Each frame ends with a blank line.

```text
data: {"text":"The library opens at seven."}

data: {"id":"example","sources":[{"page":1,"chunk_index":0,"text":"The library opens at seven."}],"usage":{"calls":0,"tokens":0}}

data: [DONE]
```

Chunk indices are zero-based within the document. The UI displays them starting at one. An abstention carries an empty source list. In optional Gemini mode the references are the retrieved evidence supplied to the model. Do not interpret them as verified support for every generated claim. An interrupted answer may yield an error event, with no DONE. The client treats any incomplete stream as failed and does not write messages itself.

## Internal boundary

FastAPI only listens inside the Docker network. Next.js supplies Authorization Bearer with SERVICE_TOKEN and X-Owner from the verified session. GET /health is liveness. GET /ready checks the document table and a recent worker response in Redis after model startup. GET /metrics needs only the service credential. POST /process-pdf, GET /jobs/{key} and POST /ask-stream mirror the browser contract. POST /query returns up to five ranked chunks with page, chunk_index, text, similarity and ranking score. POST /ask returns the full answer and metadata and also writes history. Neither internal query nor synchronous ask is exposed as a browser route.

| Status | Action |
|---|---|
| 400, 413, 422 | Check MIME type, PDF signature, size, identifier and body schema. Encrypted, blank or oversized extractions can also fail asynchronously. |
| 401, 403 | Reauthenticate or check gateway credentials and origin. |
| 404 | Missing or inaccessible. Never reveal whether a different owner has the ID. |
| 409 | Wait for ready. Legacy rows retain history only. Re-upload if the index is missing or obsolete. |
| 429 | The shared owner budget is 20 uploads and 60 answers per clock minute. Wait for the next window. |
| 503 | Check database, worker heartbeat, Redis, service environment and model files. |

Job states are queued, processing, retry, ready, failed or legacy. Invalid PDFs fail immediately at the parse step. Temporary failures get at most three attempts. Remove a failed row before submitting identical bytes again. Deletion is immediate in the active database. A running task cannot recreate a deleted row.
