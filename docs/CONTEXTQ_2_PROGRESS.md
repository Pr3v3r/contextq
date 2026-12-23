# ContextQ 2.0 progress

**2026-12-23 · Local deployment verified · Public launch pending**

The active branch is [contextq-2](https://github.com/Pr3v3r/contextq/tree/contextq-2). The original public main at 30fcf2f was left unchanged to avoid cutting over one tier alone. Six private inputs are preserved at the root and under .local/history with hashes in [history.json](../results/history.json). Do not stage those files. GitHub blocked the original private author email. The local contextq-2-local checkpoints were retained. [revisions.json](../results/revisions.json) maps their hashes to equivalent published trees using no-reply metadata.

## Completed and verified

| Published checkpoint | Outcome |
|---|---|
| 099c847, 17249be | [Audit](CONTEXTQ_2_AUDIT.md), original-code checkpoint, dependency locks, corrected three historical archives to 12/18, 16/18, 17/18 and MRR .764. Fixed tokenizer incompatibility and PDF font support. |
| 54b82df | Fresh local reference using original chunk settings found 13/18 complete hits at five. Froze original 120-question synthetic corpus and dev grid. |
| 400dff5 | Selected hybrid 700/100 retrieval and a sentence logit gate of −2 on dev. Held-out result 45/48 correct, 45/52 citations correct, 6/12 correct refusals. No post-test tuning. |
| 1fc9c2b | Authenticated gateway, durable jobs, worker retries, private PostgreSQL vectors, Redis caching, history, feedback, SSE, telemetry and Compose. Fixed cross-context tracing at stream boundaries. |
| 6aa88f0, 91e3a76, db189f1 | [Raw observations](../results/), restart verification, operator SQL, k6 harness, test and release workflow. Selected local manual Hit@5 was 16/18. All 17,215 short retrieval requests passed response checks. |
| 2802261 | Public revision map. [First hosted verification](https://github.com/Pr3v3r/contextq/actions/runs/51260758334) passed. |
| f5f9924 | Guided demo, request budgets, readiness, pinned base images and evidence regression tests. [Hosted verification](https://github.com/Pr3v3r/contextq/actions/runs/51261924633) passed all 18 tests, including real service tests. Docker and browser verified the sample library answer on page 2. The final 10-upload run measured median 10.4 ms acceptance, 948 ms completion and 200 ms completed local answers over 30 streams. |

The [report](BENCHMARK_REPORT.md), [architecture](ARCHITECTURE_DECISIONS.md), [API](API.md), [study guide](STUDY_GUIDE.md), [portfolio and demo](PORTFOLIO.md) and [six supported bullets](RESUME_EVIDENCE.md) are ready. The local stack is available at [localhost](http://localhost:3000/login) while Docker is running. The test demo account is excluded from usage aggregates.

## Current work and next actions

1. Public hosting is blocked on access to the backend environment or an approved alternative. Vercel is linked. Render health woke after about 34 seconds but does not prove end-to-end operation. The Render plugin is unavailable under current admin settings, with no configured Render CLI or token. No production data or resources changed.
2. Before launch, follow the [staging checklist](DEPLOYMENT.md), including legacy credential and bucket review, encrypted backups, two-account Google sign-in and private service networking. The tag delivery job and collector export are implemented but not live-tested. No cloud service was purchased.
3. Hosted generation remains opt-in. Gemini transport has a mock test only. Exact old Gemini embedding replay requires private-document authorization, provider access and a cost decision. The default uses local models. No real LLM TTFT, invoice or production quality claim is available.
4. Seek a new consented corpus for harder negatives, multi-fact answers and scanned PDFs. The current gate answered six unsupported test prompts. Preserve this held-out result. Do not optimize on it.
5. After the secure cutover, recruit consenting students and run the aggregate query by reporting period. No genuine usage, testimonials or measured time savings have been established.
