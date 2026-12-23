# ContextQ

Ask a question about a PDF, read a matching passage and check its page. ContextQ runs on a laptop with a local search model and a second model that selects evidence. The default setup needs no inference API key.

**Gemini restoration implemented; live validation pending. Public deployment deferred.** The project is handed over as a locally runnable 2.0 stack, verified on an 8 GB Apple M1 with a production Next.js build, PostgreSQL, Redis and a Celery worker. Gemini generation is the default; configure a key before asking document questions. Explicit extractive mode remains available. Genuine student participation will only be measured through an optional local pilot — no hosted deployment or adoption has been claimed. [Verification workflow](https://github.com/Pr3v3r/contextq/actions/workflows/verify.yml) · [Engineering progress](docs/CONTEXTQ_2_PROGRESS.md)

## Start locally (one command)

With Docker Compose v2 and Python 3 available, run from the repository root on branch `contextq-2`:

```sh
scripts/demo
```

Open [http://localhost:3000/login](http://localhost:3000/login) and choose **Open local study space**. The application URL is **http://localhost:3000**.

For a quick first run: choose **Try the sample campus guide**, ask “How many books may I borrow from the library?”, expand the page reference and mark whether the result helped. Ask an unrelated question to see an abstention. Stop with `scripts/stack stop`.

Configure Gemini once with `python3 scripts/gemini-setup.py` (confirmed free-tier key, never paste it into chat). Then run `scripts/demo`. Relevant document passages and recent chat context are sent to Google in Gemini mode. To use offline extraction explicitly, set `ANSWER_MODE=extractive` in `.local/stack.env` and restart.

The first build downloads dependencies and two checksum-verified models. `scripts/demo` creates `.local/stack.env` once with unique random secrets (mode 0600) and starts the whole stack with `--wait`; it never reads the legacy `.env` files. The local demo is one shared account bound to `127.0.0.1` only. Use non-sensitive text PDFs only; scanned images require OCR elsewhere. Text PDFs up to 4 MiB and 120 pages are supported, subject to extraction limits.

## Optional local student pilot

`LOCAL_DEMO_SECRET` enables the **shared local study space** at `http://localhost:3000` only. To let friends try ContextQ with their own study materials:

1. Run `scripts/demo` on your own laptop; only you operate the host.
2. Tell participants to use non-sensitive course handouts they are allowed to share, check the cited page before relying on an answer, and rate **Helpful? Yes/No**.
3. Between participants, run `scripts/demo reset` to delete **only** the shared `local-demo` documents and chat history (cascade-deletes their messages), then restart the browser session via the profile menu.
4. When finished, run `scripts/stack stop`. Keep the stack off public networks and never expose port 3000 or `.local/stack.env`.

**Measuring genuine participation:** the shared demo is excluded from all student totals. For distinct student accounts on localhost, add a separate Google OAuth test client's `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` (with `http://localhost:3000/api/auth/callback/google` as an authorized redirect) to `.local/stack.env` and restart with `scripts/demo`. Each participant then signs in with **Continue with Google**, getting a private workspace and a real `provider='google'` account. See [measurement instructions](docs/DEPLOYMENT.md#measuring-an-optional-local-pilot) and [operator SQL](scripts/usage-local.sql):

```sh
scripts/stack exec -T postgres psql -v ON_ERROR_STOP=1 -U contextq -d contextq < scripts/usage-local.sql
scripts/stack exec -T postgres psql -v ON_ERROR_STOP=1 -U contextq -d contextq < scripts/usage.sql
```

If you keep the shared demo instead, count consented sessions in an operator log and report DB document/answer/feedback totals as **study-space activity, not distinct students**. Do not count developer, synthetic, automated, sample-guide or demo activity as adoption.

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
