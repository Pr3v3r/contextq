# ContextQ codebase guide

Start with the [working demo](../README.md). Keep the [flow diagrams](ARCHITECTURE_DECISIONS.md), [HTTP contracts](API.md) and [benchmark report](BENCHMARK_REPORT.md) open. Follow a single document ID through each layer before studying the model math.

## 1. Website and identity

| Source | What to follow |
|---|---|
| [Layout](../src/app/layout.tsx), [globals](../src/app/globals.css), [theme](../src/components/ThemeToggle.tsx) | Root session provider, theme class and design variables. Theme preference survives reload. The layout starts theme selection before hydration. |
| [Home](../src/app/page.tsx), [login](../src/app/login/page.tsx) | Navigation, feature copy, sample screenshots and server actions. The local action passes a generated secret server-side. About, contact, privacy and terms are independent public routes. The manifest and icon script supply install metadata, not offline PDF processing. |
| [Auth](../src/auth.ts), [proxy](../src/proxy.ts), [dashboard entry](../src/app/dashboard/page.tsx) | The proxy redirects likely unauthenticated page requests. The real check is auth() on the server. Google OAuth maps through the Prisma adapter. The JWT callback copies the user ID into the token, and the session callback exposes that ID. Session strategy is JWT even though a Session table exists. Type augmentation lives in src/types. |
| [Prisma client](../src/lib/prisma.ts), [schema](../prisma/schema.prisma) | PrismaPg uses the connection string. Development reuses a single client across reloads. User owns documents and provider accounts. Document has separate database and external IDs for compatibility. Message references the database ID. Cascade deletion removes chat. New rows happen to use the same UUID for both document IDs. Never assume legacy IDs do. |

**Exercise** — Follow an unsigned browser request to /dashboard and /api/documents. Explain why a fabricated cookie might pass proxy routing but cannot furnish an authenticated owner.

## 2. Upload and background work

1. [ClientDashboard](../src/app/dashboard/ClientDashboard.tsx) tracks selection, profile state and navigation. [Sidebar](../src/components/Sidebar.tsx) refreshes on documents-changed and polls while work is pending. [UploadSection](../src/components/UploadSection.tsx) coordinates the upload callback. [FileUpload](../src/components/FileUpload.tsx) handles drag/drop, the sample, client validation, multipart submission and polling. ToastContainer routes lifecycle notifications. DocumentList is a legacy component, outside the mounted dashboard.
2. [Gateway](../src/lib/gateway.ts) verifies session and origin, bounds the body and constructs new forwarding headers. Next API route files map upload, jobs and stream to a fixed internal path. Documents, messages and feedback reach PostgreSQL through Prisma and never select the embedding payload. The client cannot submit a completed assistant message.
3. [FastAPI](../backend/main.py) loads both models at startup. service compares the internal token, owner validates identity and applies request budgets. upload checks signature, MIME type and size. [register](../backend/jobs.py) inserts or reuses an owner-scoped SHA-256 digest. A unique index arbitrates concurrent requests without a separate check-then-insert race.
4. dispatch leases due rows with SKIP LOCKED. ingest atomically claims a queued job. It writes an incrementing attempt number before embedding. A stale worker cannot overwrite a newer success because finalization checks the attempt and state. Each DB transaction is short. Inference runs outside locks. Redis carries a job key, so queue inspection does not reveal the PDF.
5. [parse and split](../backend/retrieval.py) preserve the physical page even when earlier pages are blank. The document row stores ordered chunk objects and a contiguous matrix. If extraction returns nothing or exceeds limits the worker records a terminal error. No OCR runs. A hard timeout needs the prefork worker.

**Exercise** — Draw transitions for broker loss after the database transaction, then worker loss immediately after claiming. Identify why wait times differ. Verify with [the recovery drill](../evaluation/recovery.py) on a disposable stack.

## 3. Inference and retrieval

- [models.download](../backend/models.py) fetches pinned ONNX and tokenizer files and checks hashes. load caches one tokenizer and runtime per model per process. encode batches inputs, pads them and pools token embeddings using an attention mask. Normalization makes a dot product equivalent to cosine similarity. The cross-encoder instead reads pairs and returns relevance logits.
- [search](../backend/retrieval.py) first selects allowed page indices. Dense retrieval scores query-to-chunk similarity. BM25 computes term frequencies, inverse document frequencies, saturation and length normalization. Exact ranking scans one bounded document. Sparse statistics are recomputed on misses. This trades CPU for simpler persistence and invalidation.
- Hybrid adds differently scaled signals after normalizing the lexical score. RRF only needs rank positions. Both can be tested with the same passage IDs. A chunk cross-encoder variant rescored ten whole chunks. The chosen path reranks sentences instead. Read backend/selection.py for the frozen method, gate and index version.
- retrieve checks ownership before cache access. Redis caches only offsets and scores. Vector shape is inferred from the chunk count. Database corruption or incompatible dimensions should fail closed. Never unpickle data from the database.
- [generate](../backend/answers.py) starts with passages. Without enough evidence it yields a refusal. Without a hosted provider it yields one verbatim sentence. With Gemini enabled it streams text and reports provider usage. The prompt labels evidence as untrusted and avoids giving the model tools. Regex filtering cannot prove safety. The quote path avoids acting on document instructions.

**Exercise** — Compare the retrieval ranks and selected quote for a dev question. If the correct page is in the top three but the answer is wrong, investigate candidate segmentation, lexical pruning and logit threshold before changing the page retriever.

## 4. Streaming and feedback

[answer_events](../backend/main.py) accumulates text and commits a user/assistant pair in one transaction after complete generation. The SSE endpoint serializes text, sources, usage and terminal marker. [ChatInterface](../src/components/ChatInterface.tsx) uses TextDecoderStream to preserve split UTF-8 characters, buffers incomplete frames and requires a saved message ID and DONE. Switching documents remounts the component and aborts pending network activity. Plain text rendering prevents embedded images and scripts. The feedback handler verifies message ownership and role, then updates one nullable Boolean.

**Exercise** — Explain why an initial 200 is insufficient and why a dropped connection after persistence can still leave a saved answer. A future idempotent chat request ID could prevent duplicate pairs on retry.

## 5. Evaluation, tests and operations

| Area | Read these files and check this invariant |
|---|---|
| Private regrade | evaluation/history.py parses data without running old Python. Normalize text, match each group, then take the latest required rank. A missed group gives zero reciprocal rank. |
| Comparisons | evaluation/baseline.py keeps original markers. evaluation/manual.py uses page-aware chunks. Neither exports source text. evaluation/experiment.py builds disjoint handbooks and calculates ranks. evaluation/sentences.py reuses frozen rankings and applies gates. |
| Verification | backend/tests/test_core.py tests parsing, gates, injection examples, validation and mocked provider events. test_stack.py uses actual PostgreSQL, Redis, worker and FastAPI. test_evidence.py recomputes published metrics. evaluation/web.py additionally passes through Auth.js, Next and the SSE gateway. |
| Load | evaluation/load.py creates an owned fixture, runs evaluation/load.js in Docker and removes the fixture. Check the five-result assertion, request counts, duration, CPU snapshot and tail latency. The generator does not validate answer quality. |
| Operations | Dockerfiles allowlist inputs through .dockerignore. scripts/configure.py generates secrets. scripts/stack and scripts/host separate execution modes. docker-compose.yml wires migrations and health dependencies. scripts/usage.sql uses only aggregate output. GitHub Actions verifies code and packages tagged releases. |

## Debugging map

| Symptom | First checks |
|---|---|
| Login loop | AUTH_URL scheme and hostname, OAuth callback, AUTH_SECRET, session user ID, Prisma migration status |
| 202 but no progress | Poll the same ID, inspect state and deadline, worker heartbeat, Redis connectivity and API dispatcher logs |
| PDF failed | Check signature, encryption, text selection, byte/page limits and error code. Use synthetic fixtures for debugging. |
| No evidence after restart | Check DB volume and index version. Legacy in-memory vectors were never durable. Re-upload if needed. |
| 200 but empty answer | Look for metadata and DONE, reverse-proxy buffering, provider termination reason and DB transaction failures |
| Good first hit, poor answer | Inspect candidate ranking separately. A real quote can still answer the wrong question. |
| More clients but flat throughput | Compare p95 with CPU usage and pool timeouts. Add bounded admission or measured capacity before adding more workers. |

## Interview practice

1. **What exactly did LangChain do?** Only recursive character splitting. pypdf, NumPy, tokenizers, ONNX Runtime and application code handle the rest.
2. **Why choose PostgreSQL over an ANN service?** At most 800 vectors in one authorized document. Exact search is simple and avoids managing a second durable index. Benchmark anew for many-document search.
3. **Why can an async upload be slower overall?** The request ends after persistence. Broker delay, polling, scheduling and model warmup still count toward completion.
4. **What if Redis delivers a job twice?** The unique digest prevents duplicate rows. A conditional claim and attempt check prevent duplicate finalization.
5. **Where is the tenant boundary?** Verified user ID at Next, authenticated internal service, owner predicates before database and cache reads, plus tests using another owner.
6. **Why does a high Hit@5 coexist with wrong answers?** Hit measures candidate availability. Sentence selection, sufficiency and support are additional decisions.
7. **How was leakage limited?** Distinct topics, frozen dataset, dev-only threshold search and a recorded selection commit before test. The manual was already known.
8. **What broke the historical 100% claim?** A substring evaluator accepted a rating inside an unrelated year. Boundary-aware rescoring changed one complete hit to a miss.
9. **Why is citation precision below verbatim support?** A quote can be copied exactly while being irrelevant. Unsupported prompts count against citation precision when answered.
10. **What would improve refusal behavior?** Gather new difficult negatives, annotate ambiguous cases, calibrate on new dev data and evaluate once on a new holdout.
11. **What does the 100-client test prove?** A specific six-second local workload returned well-formed search responses. It says nothing about sustained real-user chat capacity.
12. **What would block launch?** Unverified provider terms, legacy storage access, missing backups, untested multi-account OAuth, no approved infrastructure or insufficient abuse controls.
