# ContextQ 2.0 progress

**2026-12-23 · Local deployment verified · Public launch pending**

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

The [report](BENCHMARK_REPORT.md), [architecture](ARCHITECTURE_DECISIONS.md), [API](API.md), [study guide](STUDY_GUIDE.md), [portfolio and demo](PORTFOLIO.md) and [six supported bullets](RESUME_EVIDENCE.md) are ready. The local stack is available at [localhost](http://localhost:3000/login) while Docker is running. The test demo account is excluded from usage aggregates.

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

## Open milestones

1. **Production** remains unverified. [Authorized Vercel metadata and public probes](../results/validation/access.json) confirm the frontend still serves main at 30fcf2f. Render health returned 200 but readiness returned 404 and its schema lacks jobs. Access to the existing Render service dashboard or an approved existing host is needed. Check the build, revision, logs, worker, database, Redis and networking, then configure server-only FASTAPI_URL and matching SERVICE_TOKEN on Vercel and set the HTTPS AUTH_URL. Do not switch one tier independently.
2. **Before cutover** follow [staging checks](DEPLOYMENT.md) including backups, credential and bucket review, two independent Google accounts, migration and rollback. Tag delivery and collector export are unverified. No paid resource was created.
3. **Gemini** requires confirmation that the existing key's project is free tier and has remaining quota for a named generation model. [AI Studio limits](https://aistudio.google.com/rate-limit) required sign-in. No inference call was sent. Use one synthetic prompt only under confirmed free quota. Private manual replay is separate and requires permission.
4. **Student adoption** requires a consented pilot on a verified deployment. Report only observed activity excluding demo accounts. No real users, testimonials, time saved or cost savings have been established. A future quality study needs fresh unseen documents and harder unsupported questions.
