# ContextQ

Ask a question about a PDF, read a matching passage and check its page. ContextQ runs on a laptop with a local search model and a second model that selects evidence. The default setup needs no inference API key.

**Verified locally** on an 8 GB Apple M1 with a production Next.js build, PostgreSQL, Redis and a Celery worker. Public backend cutover and student adoption remain open. [Verification workflow](https://github.com/Pr3v3r/contextq/actions/workflows/verify.yml) · [Engineering progress](docs/CONTEXTQ_2_PROGRESS.md)

## Try it

With Docker Compose v2 and Python 3 available, run from the repository root on branch `contextq-2`.

```sh
scripts/stack build web api
scripts/stack up -d --no-build --wait
```

Open [localhost:3000/login](http://localhost:3000/login), choose **Open local study space**, then **Try the sample campus guide**. Ask “How many books may I borrow from the library?” Expand the page reference and mark whether the result helped. Sign out from the profile menu. Stop with `scripts/stack stop`.

The first build downloads dependencies and two checksum-verified models. The local demo is a shared account on loopback. Use sample material only. Hosted deployments require separate Google OAuth configuration. Text PDFs up to 4 MiB and 120 pages are supported, subject to extraction limits. Scanned images require OCR elsewhere.

## Results

| Question | Measured result |
|---|---|
| Can it find the evidence? | On 18 private manual questions, page-based dense retrieval found all evidence in the top five for 12/18 and hybrid for 16/18. The joined dense reference scored 13/18 and corrected archived results scored 17/18. |
| Does the selected quote answer the question? | On 48 held-out synthetic answerable questions, 45 local extracts matched the annotated phrase and page. Counting 6/12 correct refusals gives 51/60 overall. No LLM generation was tested. |
| How long does it take? | Median 10 ms to acknowledge and 948 ms to finish indexing 10 small sample PDFs. Median 200 ms per completed answer across 30 local extractive streams. |
| Does the worker recover? | After a worker was killed mid-job, a replacement finished on attempt two in 182.17 s, including the lease wait. Page 110 remained searchable after restart. |

Read the [benchmark report](docs/BENCHMARK_REPORT.md) and [raw observations](results/) before quoting these numbers. The app can return an irrelevant quote. Always check the page. No paid provider, production load or real-user adoption is represented here.

## Architecture

```mermaid
flowchart LR
    Browser -->|session cookie| Web[Next.js and Auth.js]
    Web -->|identity and history| DB[(PostgreSQL)]
    Web -->|service token and verified owner| API[FastAPI]
    API -->|document status and vectors| DB
    API -->|work IDs and ranking cache| R[(Redis)]
    R --> Worker[Celery worker]
    Worker -->|chunks and embeddings| DB
    API --> Search[Local MiniLM and BM25]
    Search --> Select[Sentence reranker]
    Select -. explicit opt-in .-> G[Gemini]
    API -->|SSE| Web
```

## Engineering notes

- [Audit](docs/CONTEXTQ_2_AUDIT.md) and [decisions](docs/ARCHITECTURE_DECISIONS.md) cover failure modes, trade-offs and request flows.
- [Deployment and reproduction](docs/DEPLOYMENT.md) covers local tests, operator checks, release gates and the student pilot.
- [API contract](docs/API.md) covers access boundaries, jobs, streaming and errors.
- [Study guide](docs/STUDY_GUIDE.md) maps the code and includes debugging exercises and interview questions.
- [Portfolio case study and demo](docs/PORTFOLIO.md) and [resume evidence](docs/RESUME_EVIDENCE.md) distinguish measured results from open work.
- [Original learning log](docs/SESSION_LOG.md) describes earlier implementation decisions. The original implementation remains at commit 30fcf2f.
