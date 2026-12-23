# Architecture decisions

## 1. Keep one public origin

The browser authenticates with Auth.js and posts to Next.js. The server checks a signed session and forwards its user ID with a private bearer credential. FastAPI trusts only that gateway. Its data endpoints require both values. Every read first restricts the document by owner. Random identifiers prevent filename collisions. Publicly exposing the internal API, accepting a client owner header or sharing the service token would break this design. The local credentials provider only activates for a localhost URL with a generated secret and deliberately has one identity.

```mermaid
sequenceDiagram
    participant B as Browser
    participant N as Next.js
    participant A as FastAPI
    participant P as PostgreSQL
    participant R as Redis
    B->>N: POST /api/ask-stream
    N->>N: Verify session, origin and size
    N->>A: Question, owner and service credential
    A->>P: Require owned, ready document at current version
    A->>R: Lookup ranking for owner, document, query and page
    A->>P: Read chunks and optional vector bytes
    A->>A: Rank on miss, select sentence or abstain
    A-->>N: Text events
    A->>P: Commit question and complete reply together
    A-->>N: Message ID, sources and DONE
    N-->>B: Forward stream without buffering
```

Only completed pairs persist. A disconnected client can miss a committed reply. Refresh history before retrying. The API supplies retrieved evidence for optional generation. Generated citations are not independently verified. The web client renders plain text so retrieved content cannot create HTML or trigger image requests.

## 2. Durable jobs with a single source of truth

```mermaid
flowchart TD
    F[PDF] --> G[Session and file checks]
    G --> U{Owner and SHA-256 already present?}
    U -->|yes| Old[Return existing job]
    U -->|no| D[(Queued row with PDF bytes)]
    D --> S[Dispatcher reserves due rows]
    S --> R[Redis task with UUID]
    R --> W[Claim queued row and increment attempt]
    W --> E[Parse by page, split, embed]
    E -->|success| V[(Atomic ready row with chunks and vectors)]
    E -->|invalid input| X[Failed]
    E -->|transient error| T[Retry after 2 or 4 seconds]
    T --> S
    W -->|lease expires| S
    V --> C[Discard raw bytes]
    X --> C
```

A database commit precedes the 202. An in-process sweeper scans eligible rows every second, uses row locking with SKIP LOCKED, leases delivery for 30 seconds and publishes outside the transaction. Worker claims extend that lease to 180 seconds. Only the current attempt may finalize. Duplicate deliveries are harmless because claiming is conditional on queued state. Worker hard timeout is 150 seconds under prefork. After three unsuccessful attempts the document is terminal. The solo development worker lacks prefork timeout enforcement. A stopped API suspends dispatch until restart. Queue wait and polling often exceed the processing time of tiny PDFs.

PostgreSQL holds immutable per-document chunk JSON and little-endian float32 vectors. At most 800 × 384 × 4 bytes of vector data per PDF. Filtering by user and document first keeps exact search tractable. Avoiding a separate vector service removes a consistency boundary. A larger cross-document corpus would merit a benchmark with pgvector or a dedicated vector index. The temporary PDF lives in a private database row until terminal status. This avoids an extra object-store write and orphaned public links. Introduce private S3-compatible storage if source previews, long retention or larger inputs justify the operational cost. No legacy Supabase objects were modified.

## 3. Separate finding a passage from choosing an answer

Only LangChain's recursive text splitter is used. Page boundaries preserve page numbers. Exact dense cosine helps paraphrases. BM25 rewards rare identifiers. The measured weighted blend is 0.65 cosine + 0.35 × BM25 / max(1, maximum BM25). RRF uses reciprocal ranks with a constant of 60 and suppresses zero lexical hits. A sentence candidate list keeps at most ten results from the first five passages. Lexical coverage and retrieval position order the shortlist. A cross-encoder scores question/sentence pairs and abstains below −2. This score is an uncalibrated logit. Page filters run before ranking. See the [trade-off data](BENCHMARK_REPORT.md) for the dev winner, held-out regression and the cost of reranking entire chunks.

Both [all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) and [ms-marco-MiniLM-L6-v2](https://huggingface.co/cross-encoder/ms-marco-MiniLM-L6-v2) are Apache-2.0 according to their model cards. The code pins revisions and SHA-256 for ONNX and tokenizer files. No model binaries are in Git. The dense path uses attention-mask mean pooling and L2 normalization with a 256-token cap. The cross-encoder sees up to 512 tokens. Long or dense pages can lose detail. [BEIR](https://arxiv.org/abs/2104.08663) motivates including sparse baselines and measuring reranking cost. [Artificial Analysis](https://artificialanalysis.ai/) is useful for comparing hosted generation offers. Its general model charts do not establish accuracy or speed for these local retrieval tasks. No hosted model was chosen on leaderboard rank.

The default returns an extractive quote. A suspicious instruction pattern excludes an entire chunk from answering. This can reject benign text and cannot detect every injection. Optional [Gemini streaming](https://ai.google.dev/api/generate-content) separates system guidance from untrusted evidence, supplies no tools and requires an explicit model and key. Budget and privacy review precede enabling it. An output can still be misleading.

## 4. Cache and operational limits

Redis holds ranked indices and scores for 300 seconds. The key hashes owner, UUID, index version, method, page and question. No raw questions or passages are cached. Deletion denies future reads before cache lookup. Replacement gets a new UUID. Bump the version for tokenizer, embedding or chunk changes, and re-index affected files. Exact lookup still fetches chunk JSON on a hit. A cache hit cannot bypass ownership.

API logs identify route templates, response status and time until headers. Prometheus histograms separately track uncached retrieval and answer work. The stream can fail after HTTP 200, so clients require DONE. Trace export is optional. Redis is also the admission counter and broker. Losing Redis therefore impairs availability. Use private networking, authenticated connections across hosts, storage quotas, backups and an external resource monitor before a public rollout.
