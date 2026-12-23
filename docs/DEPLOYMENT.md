# Deployment and reproduction

## Verified local path

Development is closed and public deployment is deferred indefinitely. The delivered single-command startup is `scripts/demo`, which builds if needed, creates `.local/stack.env` once and runs `scripts/stack up --build -d --wait`. Open [http://localhost:3000/login](http://localhost:3000/login) and choose **Open local study space**. Stop with `scripts/stack stop`; clear only shared demo data with `scripts/demo reset`.

Docker Desktop with Compose v2, Python 3, a free localhost port 3000 and several GiB of disk are required. The tested Mac had 8 GiB RAM. First builds need package registries and Hugging Face. Use the repository root on branch `contextq-2`.

```sh
scripts/demo
scripts/stack ps
curl -fsS http://localhost:3000/api/ready
scripts/stack exec -T postgres psql -v ON_ERROR_STOP=1 -U contextq -d contextq < scripts/usage-local.sql
scripts/stack exec -T postgres psql -v ON_ERROR_STOP=1 -U contextq -d contextq < scripts/usage.sql
```

The wrapper creates .local/stack.env once with unique random secrets and mode 0600. Keep this file across restarts. An existing database volume expects the same password. Never paste its contents into logs. The first run applies additive Prisma migrations in the migrate service. Redis and PostgreSQL have named volumes. Only the frontend binds the host, on 127.0.0.1. Stop with `scripts/stack stop`. The local demo identity is shared. Keep this setup off public networks.

Check individual containers with `scripts/stack logs --tail=50 api worker`. If model downloads fail, check the pinned URLs and hashes in backend/models.py. Fail closed on mismatches. If /ready is unavailable, check migrations, Redis, memory limits, model downloads and worker heartbeats. A web 200 on the login page alone is insufficient. The API health endpoint only indicates process liveness.

## Development and tests

Use Node 24 and Python 3.13. npm ci generates the Prisma client. The committed Python files were compiled with uv 0.14.0 using the commands in their headers. npm packages are locked by package-lock.json. Avoid unrestricted dependency updates during comparisons.

```sh
npm ci
npm run lint
npm run build
python3.13 -m venv .venv
.venv/bin/pip install -r backend/dev.txt
.venv/bin/ruff check backend evaluation
.venv/bin/python -m pytest -q backend/tests/test_core.py
.venv/bin/python -m backend.models --cross
```

For direct integration tests, use a dedicated development checkout without a running full Compose stack. The following is the host mode used in CI. It binds only development databases to 55432 and 56379. The host helper overrides DATABASE_URL, even if legacy Next.js settings exist. Do not source untrusted environment files. Use the default local credentials with Gemini disabled.

```sh
scripts/stack -f docker-compose.yml -f scripts/host.yml up -d --wait postgres redis
scripts/host prisma migrate deploy
scripts/host celery -A backend.jobs:queue worker --pool=solo --concurrency=1 --loglevel=WARNING --without-gossip --without-mingle &
scripts/host uvicorn backend.main:app --host 127.0.0.1 --port 58000 --no-access-log &
scripts/host npm start -- -H 127.0.0.1 &
curl --fail --retry 20 --retry-all-errors --retry-delay 3 http://localhost:3000/api/ready
STACK_TEST=1 scripts/host python -m pytest -q backend/tests
scripts/host python -m evaluation.web 1
```

The tests create disposable accounts and delete their own data. Stop the three host processes before returning to full Compose. The fixture benchmark signs in through the local server action. It never uses Google. The mocked provider unit test checks event parsing and filtering only.

## Repeat the benchmarks

Use a fresh run directory and retain git rev-parse HEAD, platform, CPU and available memory. The following commands do not overwrite the committed measurements. The campus scorer was originally run with the JSON files under results. The sentence scorer reads those rankings by default. To pair it with a new run, pass the output directory as its second argument.

```sh
run=".local/run-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$run"
.venv/bin/python -m evaluation.experiment dev > "$run/dev.json"
.venv/bin/python -m evaluation.sentences dev "$run" > "$run/sentences-dev.json"
# Run only after freezing the configuration for this dataset.
.venv/bin/python -m evaluation.experiment test > "$run/test.json"
.venv/bin/python -m evaluation.sentences test "$run" > "$run/sentences-test.json"
# Full local Docker stack only, with the default demo and no Gemini.
.venv/bin/python -m evaluation.web 10 > "$run/web.json"
scripts/host python -m evaluation.load "$run/k6"
# Disruptive to the local worker and API. Use only a disposable demo instance.
.venv/bin/python -m evaluation.recovery > "$run/recovery.json"
```

The historical runs require the six original local files at repository root. Verify the [hash manifest](../results/history.json) first. They are intentionally excluded from public Git. The scorer parses literal annotations with ast and never runs the legacy scripts.

```sh
.venv/bin/python -m evaluation.history > "$run/history.json"
.venv/bin/python -m evaluation.baseline > "$run/dense.json"
.venv/bin/python -m evaluation.manual > "$run/manual.json"
```

## Public deployment decision (deferred)

Public deployment is deferred indefinitely; no cloud account, paid resource, new OAuth callback or Gemini call was created for it. The notes below preserve the earlier assessment for reference only.

The existing Vercel frontend reported Ready. The original Render health check took about 34 s. No production exception was established from the available Vercel error log query. [Render free web services](https://render.com/docs/free) can spin down after 15 idle minutes. Their ephemeral files cannot carry this index. [Vercel Functions](https://vercel.com/docs/functions/limitations) default to 4.5 MB request bodies, so the gateway limits files to 4 MiB. A worker, Redis and persistent database need separate planning.

| Option | Decision |
|---|---|
| Local Docker | Verified, no hosted inference or infrastructure purchase. Suitable for recorded demos. |
| Existing Vercel and Render | Preserve until a coordinated migration. Check [current instance pricing](https://render.com/pricing) for a continuously running worker, web service, PostgreSQL and Redis before approval. |
| Existing always-on Linux machine | Preferred pilot if available. Run all services together behind a TLS proxy, private network and encrypted backups. Local hardware availability, ingress and administration are prerequisites. |

### Cutover checklist

1. Confirm budget and access to a staging host. Back up the database and test restoration. Audit previous Supabase bucket permissions and old container layers. Rotate any credentials that may have been exposed. Do not copy local demo secrets or enable local demo login.
2. Set a random AUTH_SECRET and separate 32+ character SERVICE_TOKEN, AUTH_URL to the HTTPS origin, Google OAuth client ID/secret and callback at /api/auth/callback/google. Use a restricted PostgreSQL account for normal operation and a migration role for schema changes. Require encrypted connections across hosts. Set the same PostgreSQL URL in Next and Python. Use a private Redis URL and a server-only FASTAPI_URL. Keep the bearer token private. The Compose file targets a single private host. If splitting services, configure these settings separately in the hosting secret stores.
3. Run Prisma migrate deploy against staging, launch the worker, then API and frontend. Do not forward ports for the database, Redis or metrics. Configure an HTTPS reverse proxy to validate Host, cap request bodies, rate-limit by source and stream without buffering. Limit public sign-in to the pilot cohort through OAuth configuration. Exclude the shared credentials provider. Reject launch if required settings are missing.
4. Verify health, two real Google accounts, duplicate uploads, isolation including cached queries, persistence through restart, deletion, feedback and quota behavior. Old documents without vectors require source re-upload. Existing history remains attached to the old row. Do not migrate private files without permission.
5. Keep GEMINI_MODEL and GEMINI_API_KEY blank unless explicitly approved. For hosted generation, review data terms and provider pricing, choose an available model, set spending limits, and validate streaming, billing and source accuracy separately. Provider token usage can be incomplete after failures. Use provider invoices for actual cost.
6. After staging passes, switch traffic together. Preserve the previous revision and database backup. On failure, isolate writes, roll back the service images together and restore the backup only if necessary and approved. Never send the client to the old unauthenticated API as a fallback.

[Actions](../.github/workflows/verify.yml) verifies the repo on branch updates and PRs. A v-prefixed release tag after successful tests builds and pushes Linux images to GHCR under the commit SHA. Registry publication is separate from production deployment. No release tag or automatic production change was made.

## Operations

Scrape internal /metrics with bearer authentication. Watch contextq_requests_total by route and code, contextq_duration_seconds by stage, cache hits, completed model calls and tokens. Indexing and answer counts come from [operator SQL](../scripts/usage.sql). Set OTEL_EXPORTER_OTLP_TRACES_ENDPOINT to a trusted OTLP HTTP traces endpoint to enable export. HTTP spans cover header preparation. Answer spans separately cover stream work. No collector was required for local operation.

## Measuring an optional local pilot

Genuine student adoption has **not** been measured. Any pilot is optional, local and consent-based; the host operator keeps physical control of the laptop and runs `scripts/demo` on `127.0.0.1` only.

**Student instructions:** choose **Open local study space** at [localhost:3000/login](http://localhost:3000/login), upload a non-sensitive text PDF you are allowed to share (4 MiB, 120 pages max), ask a factual question, expand the cited page to check the evidence and rate **Helpful? Yes/No**. Sign out from the profile menu when done. Between participants the operator runs `scripts/demo reset`, which deletes only the shared `local-demo` documents and cascades their chat history. Stop the stack with `scripts/stack stop`.

**Counting genuine participation:**

- **Distinct students (recommended for counts):** add `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` from a *separate* Google OAuth test client (authorized redirect `http://localhost:3000/api/auth/callback/google`) to `.local/stack.env`, then restart with `scripts/demo`. Participants use **Continue with Google** and each gets a private workspace. No new code or hosted infrastructure is needed; `AUTH_URL` stays `http://localhost:3000`, so the shared local demo remains available for quick trials.
- **Shared study space:** if you do not configure Google OAuth, every participant uses the single `local-demo` identity. You cannot count distinct students from the database in that mode — record consented session counts in an operator log and report document, answer and feedback totals only as *study-space activity*.

Run the local-pilot SQL to separate student activity from demo activity:

```sh
scripts/stack exec -T postgres psql -v ON_ERROR_STOP=1 -U contextq -d contextq < scripts/usage-local.sql
```

The first result excludes `local-demo` and any non-Google account and reports **distinct_active_students** (distinct Google-linked accounts that indexed a document or received a reply), **active_7d**, **returning_students** (active on ≥2 UTC dates), **indexed_documents** (`state='ready'`), **answered_questions**, **abstentions**, **feedback_votes**, **positive_votes** and **provider_calls** (0 locally). The second result reports shared demo documents, answers and votes separately so they are never counted as adoption. [scripts/usage.sql](../scripts/usage.sql) gives the same Google-linked aggregate for any future hosted deployment.

Accounts are a proxy for people; deletions lower retained totals; staff, developer, synthetic, automated, sample-guide and demo activity must be excluded from reported student outcomes. Record aggregate results over a stated time window, suppress small cohorts, and never publish document contents or participant identities. Time saved requires a paired manual lookup study with consent and comparable tasks; no such evidence exists.
