# ContextQ 2.0 progress

**2026-12-23 · Development closed · Local handover verified · Public deployment deferred indefinitely**

The active branch is [contextq-2](https://github.com/Pr3v3r/contextq/tree/contextq-2). The original public main at 30fcf2f was left unchanged to avoid cutting over one tier alone. Six private inputs are preserved at the root and under .local/history with hashes in [history.json](../results/history.json). Do not stage those files. GitHub blocked the original private author email. The local contextq-2-local checkpoints were retained. [revisions.json](../results/revisions.json) maps their hashes to equivalent published trees using no-reply metadata.

## Completed and verified

| Published checkpoint | Outcome |
|---|---|
| 099c847, 17249be | [Audit](CONTEXTQ_2_AUDIT.md), original-code checkpoint, dependency locks, rescored each of three archives to identical Hit@1/3/5 of 12/18, 16/18, 17/18 and MRR .764. Fixed tokenizer incompatibility and PDF font support. |
| 54b82df | Fresh local reference using original chunk settings found 13/18 complete hits at five. Froze original 120-question synthetic corpus and dev grid. |
| 400dff5 | Selected hybrid 700/100 retrieval and a sentence logit gate of −2 on dev. Held-out result 45/48 correct, 45/52 citations correct, 6/12 correct refusals. Selection is unchanged. The split was visible to the author. |
| 1fc9c2b | Authenticated gateway, durable jobs, worker retries, private PostgreSQL vectors, Redis caching, history, feedback, SSE, telemetry and Compose. Fixed cross-context tracing at stream boundaries. |
| 6aa88f0, 91e3a76, db189f1 | [Raw observations](../results/), restart verification, operator SQL, k6 harness, test and release workflow. Selected local manual Hit@5 was 16/18. All 17,215 short retrieval requests passed response checks. |
| 2802261 | Public revision map. [First hosted verification](https://github.com/Pr3v3r/contextq/actions/runs/51260758334) passed. |
| f5f9924 | Guided demo, request budgets, readiness, pinned base images and evidence regression tests. [Hosted verification](https://github.com/Pr3v3r/contextq/actions/runs/51261924633) passed all 18 tests, including real service tests. Docker and browser verified the sample library answer on page 2. The final 10-upload run measured median 10.4 ms acceptance, 948 ms completion and 200 ms completed local answers over 30 streams. |

The [report](BENCHMARK_REPORT.md), [architecture](ARCHITECTURE_DECISIONS.md), [API](API.md), [study guide](STUDY_GUIDE.md), [portfolio and demo](PORTFOLIO.md) and [six supported bullets](RESUME_EVIDENCE.md) are ready. All benchmark evidence and historical artifacts are preserved unchanged.

## Final handover · 23 December 2026

Development is closed and no cloud infrastructure, paid plan or Gemini generation call was created. The local stack is the delivered artifact:

- **Startup:** `scripts/demo` (single command; builds if needed, generates isolated `.local/stack.env` once, starts and waits).
- **URL:** [http://localhost:3000](http://localhost:3000) / [http://localhost:3000/login](http://localhost:3000/login) → **Open local study space**.
- **Inference:** local MiniLM + sentence reranker, deterministic extractive answers. `GEMINI_MODEL` and `GEMINI_API_KEY` are unset in the local stack by default.
- **Local checks:** browser verified sample upload, cited answer on page 2, unsupported-question abstention, helpfulness vote, document and chat persistence across `api`/`worker`/`web` restarts, and document/history deletion. `/api/ready` returned `{"status":"ready"}`.
- **Pilot workflow:** `scripts/demo reset` clears only the shared `local-demo` workspace between consented sessions; see [local pilot measurement](DEPLOYMENT.md#measuring-an-optional-local-pilot) and [scripts/usage-local.sql](../scripts/usage-local.sql). The shared demo is excluded from student totals.
- **Evidence integrity:** six private inputs remain ignored with hashes in [history.json](../results/history.json); official Docker base images remain digest-pinned; the six [resume bullets](RESUME_EVIDENCE.md) are unchanged.

## Final evidence audit · 23 December 2026

Application revision 05a911b remained unchanged. [c92af71](https://github.com/Pr3v3r/contextq/commit/c92af71) preserves the new harnesses, tests and [raw validation evidence](../results/validation/). Run metadata identifies the checked-out application revision before committing the harness. Earlier observations and private inputs were retained.

| Validation | Result |
|---|---|
| Manual and parser controls | Identical archived outputs. Corrected historical Hit@5 17/18. Both parsers and both exact and Chroma search gave 13/18 with local dense retrieval and joined chunks. Joined hybrid scored 17/18. Page dense and hybrid scored 12/18 and 16/18. |
| Local inference and split | Real MiniLM encoder and cross-encoder, deterministic extraction. The saved preselection development run agrees with the published rerun. Internal topic split, no independent blinding. |
| Ablation and answers | With fixed ten-sentence candidate lists, reranking raised correct first choices from 35 to 47, then 45/48 after refusals. Six correct refusals of 12 unsupported prompts. Overall 51/60. All 60 final outputs are preserved. |
| Paired ingestion | Twelve measured pairs, inline versus queued medians in ms. HTTP 104.91 vs 5.50, claim gap 1.88 vs 794.04, processing 95.46 vs 124.42, observed completion 104.92 vs 917.68. No original Gemini timing. |
| Load | Eight original k6 runs checked against compressed records. 4,036 unique and 13,179 repeated requests. See [per-run timings and resources](BENCHMARK_REPORT.md#controlled-k6-search-load). |
| Integration | [21/21 local tests](../results/validation/pytest-final.txt), including four live service tests. Extra Auth.js session exercise passed. Five concurrent duplicates collapsed to one ID. Two disposable tenants remained isolated. A killed worker recovered on attempt two after 182.17 s. A new page query passed after API and worker restart. The temporary stack was stopped and the local demo returned ready. |
| Claims | Reviewed all six [resume bullets](RESUME_EVIDENCE.md) and removed causal overclaims. No application code or selected thresholds changed. |

## Deferred milestones (no further work)

1. **Production** is deferred indefinitely and remains unverified. [Authorized Vercel metadata and public probes](../results/validation/access.json) confirm the frontend still serves main at 30fcf2f. Render health returned 200 but readiness returned 404 and its schema lacks jobs. No dashboard or host authorization was obtained, no pricing was approved and no infrastructure was provisioned. The [cutover checklist](DEPLOYMENT.md#cutover-checklist) is retained only as a reference for any future decision.
2. **Gemini** remains disabled. Free-tier project status and quota were unconfirmed ([AI Studio limits](https://aistudio.google.com/rate-limit) required sign-in), and no generation call was sent. Local inference is fully functional without a provider key.
3. **Student adoption** has not been measured. No real users, testimonials, time saved or cost savings are claimed. Any future evidence must come from an optional consented local pilot on non-sensitive materials, counted with demo, developer and automated activity excluded; see [measuring an optional local pilot](DEPLOYMENT.md#measuring-an-optional-local-pilot). A future quality study needs fresh unseen documents and harder unsupported questions.
