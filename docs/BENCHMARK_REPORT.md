# ContextQ 2.0 engineering validation · 23 December 2026

The new local pipeline found all required evidence within five passages for **16 of 18** manual questions. A fresh local MiniLM reference found **13 of 18**. The archived passages score 17 of 18 after correction. The earlier code used Gemini embeddings, but the archive cannot establish the exact model run. A different, original campus dataset tests answers and abstention. Neither dataset measures student outcomes.

All measurements here were made on an 8 GiB Apple M1. The offline experiments ran natively on macOS arm64 with Python 3.13.1, ONNX Runtime CPU, two intra-op threads, batches of eight and no paid provider. The original web and load experiments ran under Docker Desktop (Linux arm64, about 5.79 GiB visible). Jobs, web requests and k6 have different clocks and workloads. Use [the revision map](../results/revisions.json) to resolve original local hashes to identical published Git trees. The original hashes remain in raw files to preserve provenance.

## The original claim

[Regrade](../results/history.json) · [scorer](../evaluation/history.py) · [source audit](CONTEXTQ_2_AUDIT.md)

The three archived results originally reported 72.2%, 83.3% and 100% Hit@5. Applying one rubric to their stored passages gives identical ranks. Q5 matched a year beginning with 20 immediately after a protection-code label. The old substring match accepted that as the actual rating. The corrected code uses word boundaries, normalizes typography and PDF line breaks, separates joined identical dimensions and disallows matching one phrase across chunk boundaries. Q16 retains its legitimate repeated clearance measurement. A rank is the first prefix covering **every** required fact group, allowing alternatives within each group. A miss gets reciprocal rank zero. Only 18 answerable cases count. Two unsupported probes have no relevance judgment.

This is phrase coverage, which can miss paraphrases and credit unrelated occurrences. It does not verify that a generated response is factually correct. The private manual, question files and complete archived responses are preserved locally. Their hashes and ranks are public. No external model was sent this manual during the upgrade.

## Technical manual comparison

[Dense reference](../results/dense.json) · [page-aware experiment](../results/manual.json)

| Retrieval | Hit@1 | Hit@3 | Hit@5 | MRR@5 | p50 / p95 ms |
|---|---:|---:|---:|---:|---:|
| Archived passages, rescored | 66.7% | 88.9% | 94.4% | .764 | unavailable |
| Local dense, original 1000/200 | 38.9% | 66.7% | 72.2% | .532 | 3.36 / 4.29 |
| Local dense, page 700/100 | 44.4% | 61.1% | 66.7% | .542 | 4.05 / 6.42 |
| BM25, page | 50.0% | 72.2% | 88.9% | .629 | 3.39 / 4.37 |
| Reciprocal rank fusion, page | 50.0% | 77.8% | 88.9% | .643 | 8.84 / 29.15 |
| **Weighted hybrid, page** | **50.0%** | **72.2%** | **88.9%** | **.638** | **6.82 / 7.52** |
| RRF + top-ten chunk rerank | 55.6% | 72.2% | 83.3% | .655 | 595 / 937 |

### Explaining the three percentages

The [factor comparison](../results/validation/parser.json) checks all six private file hashes and aligns the same 20 ordered questions with the same corrected rubric. All three archives have identical retrieval records, including order, text, metadata and distances. The earlier **reported** 72.2% is coincidentally the same as the **fresh** 13/18. Only the latter is a new local retrieval experiment.

The [original code](https://github.com/Pr3v3r/contextq/blob/30fcf2f/backend/main.py) joined text with page markers, used a recursive 1,000-character splitter with 200 characters of overlap, called `models/gemini-embedding-001` separately for each chunk and question, then asked an in-memory Chroma collection for five results filtered by document. The archive contains no original vectors or immutable provider revision. The local reference substitutes normalized MiniLM embeddings. The selected pipeline splits each page independently at 700/100 and blends cosine with lexical search. Its sentence model acts **after** Hit@5 is measured.

| Fixed manual and grader | Chunks | Complete hits at 5 | MRR@5 | Missed question IDs |
|---|---:|---:|---:|---|
| Archived top five | Unknown total | 17/18 (94.4%) | .764 | 5 |
| Joined, MiniLM cosine, squared L2 or Chroma | 91 | 13/18 (72.2%) | .532 | 1, 2, 5, 6, 7 |
| Joined, hybrid | 91 | 17/18 (94.4%) | .770 | 5 |
| Joined, BM25 | 91 | 18/18 | .759 | None |
| Page, MiniLM cosine | 134 | 12/18 (66.7%) | .542 | 1, 5, 6, 7, 15, 18 |
| Page, hybrid | 134 | 16/18 (88.9%) | .638 | 6, 7 |
| Page, BM25 | 134 | 16/18 (88.9%) | .629 | 6, 15 |

Two parser runs used the joined settings. The cached legacy pypdf 6.19.0 and langchain-text-splitters 1.1.3 reproduced 50/50 distinct archived chunk texts at their recorded indices. Versions 7.4.2 and 1.2.0 reproduced 42/50. Both versions produced the same aggregate scores and misses for each joined method. Exact cosine, exact squared L2 and real Chroma 1.5.9 with identical local vectors agreed on the 13 hits. Unit normalization makes exact cosine and squared L2 equivalent for ranking. The observed archive gap is consistent with different embedding rankings. Neither parser drift nor the vector store reproduced that gap under these controls. A causal attribution to Gemini would require the missing vectors or a controlled provider replay.

At fixed page boundaries, hybrid recovered four dense misses. Changing from joined to page boundaries cost one net hit under hybrid, losing Q6 and Q7 while gaining Q5. Thus 13 → 16 changes two factors. The page variant provides page attribution but did not win this comparison. The new 18/18 BM25 observation is a post hoc result on a familiar manual, distinct from the faulty historical perfect score. It was excluded from resume claims and configuration selection. One question moves this score by 5.56 points. [First replay](../results/validation/manual.json) and [parser controls](../evaluation/audit_quality.py) are preserved.

The 91-chunk reference took 5.10 s through embedding versus 5.53 s for 134 page chunks, including model initialization and excluding storage. Native process peak RSS was 369 MiB for the reference and 491 MiB for the entire five-variant run. The latter overlapped a separate Docker restart drill. These single-run timings are descriptive. They do not demonstrate faster indexing. Query timings include both probes. Cold chunk reranker loading affects the first cross-encoder query.

## Public benchmark v1

[Handbook and annotations](../evaluation/campus.txt) · [development runs](../results/dev.json) · [sentence grid](../results/sentences-dev.json) · [held-out ranks](../results/test.json) · [held-out predictions](../results/sentences-test.json)

Two fictional 24-page handbooks each contain six topics with two facts per page. The author assigned whole topics to splits, without random sampling. Each topic has eight answerable questions and two unsupported prompts. The 120 questions comprise 96 answerable and 24 unsupported cases.

| Split | Topics | Answerable | Unsupported |
|---|---|---:|---:|
| Development | Library, Robotics, Shuttle, Garden, Theatre, Clinic | 48 | 12 |
| Test | Observatory, Bakery, Climbing, Print shop, Orchestra, Residences | 48 | 12 |

### Was test data used for selection?

The record supports development-only selection. It cannot prove the author never viewed test questions or ran an unrecorded trial. Both splits were visible in the same source file. [Split tests](../backend/tests/test_core.py) check disjoint questions and pages. Shared writing style, short single-fact answers and lexical cues limit generalization. Treat the results as internal validation. Future tuning needs fresh unseen data.

| UTC on 2026-12-23 | Evidence |
|---|---|
| 05:42:50 | [54b82df](https://github.com/Pr3v3r/contextq/commit/54b82df) contains both handbooks and the retrieval grid. Development retrieval metadata follows at 05:42:56. |
| 05:43:25 | [Recovered development run](../results/validation/preselection-dev.json) compares seven sentence thresholds. It records the prior HEAD, before the sentence script itself was committed. Its grid and predictions exactly equal the published development rerun at 05:43:42. Local timestamps are supporting evidence only. |
| 05:43:40 | [400dff5](https://github.com/Pr3v3r/contextq/commit/400dff5) commits hybrid 700/100 and −2 with the development rationale. The [sentence evaluator](../evaluation/sentences.py) uses the grid only on dev and imports a single threshold on test. |
| 05:43:43 and 05:43:46 | The test retrieval and sentence artifacts identify the frozen revision through [the revision map](../results/revisions.json). Their first published files are in 1fc9c2b. |

[Source comparison](../results/validation/freeze.json) from freeze through 05a911b confirms identical dataset bytes and Python syntax trees for retrieval, selection and grading. Model imports were reformatted and the sentence runner gained an input directory and split check. The audit reproduced all 60 hybrid top-five index lists and pre-threshold best sentences, with score differences below 0.0001. No threshold or model was refit.

Each answerable item has one relevant page and one required answer string. Hit@k and Recall@k coincide. The scorer credits the first returned passage from that page containing the annotated string. MRR@5 averages reciprocal first ranks. nDCG@5 uses one binary gain discounted by 1/log2(rank+1). Retrieval latency excludes PDF processing and answer selection. Dev runs use a warmup query. Each timing is one observation per question.

| Dev configuration | Hit@1 / 3 / 5 (%) | MRR | nDCG@5 | p50 / p95 ms |
|---|---:|---:|---:|---:|
| Dense 700/100 | 95.8 / 100 / 100 | .979 | .985 | 2.38 / 2.90 |
| BM25 | 60.4 / 93.8 / 95.8 | .752 | .804 | .12 / .13 |
| Hybrid | 97.9 / 100 / 100 | .990 | .992 | 2.51 / 3.34 |
| RRF | 85.4 / 100 / 100 | .924 | .943 | 2.50 / 2.99 |
| RRF + chunk rerank | 100 / 100 / 100 | 1 | 1 | 51.37 / 61.00 |
| Dense 90/15 | 89.6 / 100 / 100 | .948 | .962 | 2.62 / 3.48 |
| Hybrid 90/15 | 89.6 / 97.9 / 100 | .939 | .955 | 2.63 / 3.35 |

The hybrid formula combines 65% cosine similarity and 35% normalized BM25. Chunk reranking bought one additional dev first hit at about 20 times the median retrieval time. Instead we tested a cross-encoder on up to ten candidate sentences after hybrid retrieval. The selected logit threshold of −2 maximized development abstention F1 (.917), with 46/48 supported answers. The overlap baseline uses .40. Its cosine-dependent gate should not be used to interpret the BM25-only answer numbers.

### Held-out outcomes

| Method | Hit@1 / 3 / 5 | MRR / nDCG | Correct / 48 | Correct citations | Abstention P / R / F1 |
|---|---:|---:|---:|---:|---:|
| Dense + overlap | 95.8 / 100 / 100% | .976 / .982 | 32 | 32/47 | .308 / .333 / .320 |
| Hybrid + overlap | 91.7 / 100 / 100% | .958 / .969 | 32 | 32/47 | .308 / .333 / .320 |
| Hybrid + sentence rerank | 91.7 / 100 / 100% | .958 / .969 | 45 | 45/52 | .750 / .500 / .600 |

Hybrid lost two first hits to dense on test. Both retrieved all relevant evidence by rank three. Dense and hybrid p50/p95 were 2.45/3.07 and 2.48/3.04 ms. Sentence selection separately took 30.69/37.69 ms. Do not add independent percentiles.

### What local inference actually does

1. [ONNX Runtime on CPU](../backend/models.py) runs pinned `sentence-transformers/all-MiniLM-L6-v2` with a 256-token limit, masked mean pooling and 384-dimensional unit vectors. [Search](../backend/retrieval.py) ranks chunks by `0.65 × cosine + 0.35 × BM25 / max(1, maximum BM25)` and returns five.
2. `passages` filters short and instruction-like text. It orders sentences by question-term coverage minus 0.05 times the zero-based chunk rank and keeps up to ten. The real `cross-encoder/ms-marco-MiniLM-L6-v2` scores each question and sentence jointly, truncated at 512 tokens. The audit recorded CPUExecutionProvider, input IDs, attention masks, token type IDs with segments 0 and 1, and one logit per pair. A recording wrapper called the actual encoder for 600 pairs. The separate experimental `search(mode="cross")` reranks ten chunks after rank fusion and is absent from the selected path.
3. With `GEMINI_MODEL` unset, [generate](../backend/answers.py) emits the winning sentence and source if its logit is at least −2, otherwise a fixed refusal. This is deterministic extraction using two learned models. There is no generative decoding or mock provider in these measurements. The provider unit test simulates HTTP streaming. No real Gemini response has been verified.

### Recomputed correctness and ablation

[Raw final outputs](../results/validation/campus.json) include the question, gold phrase, full target sentence, page, ten logits, alternatives, scores and actual local answer events for every test item under `results.rows`. The older `predictions` list stores winners before thresholding. The [independent replay](../evaluation/audit_quality.py) also compared the complete target sentence and page. Both checks scored **45/48 = 93.75%**, rounded to 93.8% on answerable items. The original rule requires a case-sensitive reference substring in a non-refusal and the first cited page to match. Copying evidence is guaranteed by construction. These checks do not grade semantic faithfulness or free-form generation.

| Same five hybrid chunks | Answerable correct / 48 | Correct refusals / 12 | False refusals | Correct outcomes / 60 | Refusal F1 |
|---|---:|---:|---:|---:|---:|
| Overlap heuristic at 0.40 | 32 | 4 | 9 | 36 | .320 |
| Overlap without threshold, still requires overlap | 34 | 1 | 1 | 35 | .143 |
| First of same ten candidates, no gate | 35 | 0 | 0 | 35 | 0 |
| Highest cross-encoder score, no gate | 47 | 0 | 0 | 47 | 0 |
| Selected score with −2 gate | 45 | 6 | 2 | 51 | .600 |

The controlled ranking comparison is **35 → 47**. Thirteen answers improved and one regressed (ID 31), a net 12/48 or 25 points. Both ungated methods answered all 12 unsupported cases. Adding the gate rejected two correct sentences (IDs 6 and 17) and six unsupported prompts. The broader 32 → 45 comparison also changes candidate handling and rejection rules.

The final system returned 52 quotes. ID 31 quoted rush-order duration instead of opening time on the correct page. Unsupported IDs 10, 29, 30, 39, 40 and 49 received answers. Citation precision was 45/52 (86.54%). Counting correct refusals gives **51/60 (85%)**. Refusal precision was 6/8, recall 6/12 and F1 was 12/(12+2+6) = 0.60.

## End-to-end and recovery

[Web observations](../results/docker-web-final.json) · [restart drill](../results/recovery.json)

The final run used the warmed demo stack at f5f9924. The [initial run](../results/docker-web.json) before request budgets measured median 9.2 ms acknowledgement and 995 ms completion. Keep the two runs separate.

Local production Next build → session gateway → FastAPI → Redis/Celery → PostgreSQL. Ten distinct synthetic PDFs (24 text pages, about 13.5 kB, different metadata) were uploaded serially. All ten reached ready on the first attempt. Polling every 100 ms adds observation delay. A single user then asked 30 dev questions on the last document. All streams completed. The harness checked history, feedback and deletion. No authentication time is included in these request timings.

| Measurement | p50 | p95 |
|---|---:|---:|
| Upload through queued acknowledgement | 10.4 ms | 14.8 ms |
| Upload through searchable state | 948 ms | 1,061 ms |
| Question through first SSE text | 199 ms | 286 ms |
| Question through stream completion | 200 ms | 288 ms |

Serial throughput was 1.01 documents/s using summed completion times. Polling and dispatch dominate small uploads. Zero hosted inference calls or billable tokens were used. No provider invoice or total operating cost was observed. Extraction sends the whole quote in the first text event. Real model time to first token remains unmeasured.

In a separate single drill the worker was stopped, the same PDF was submitted twice, and the API returned one queued job. It reached ready 4.87 s after starting the worker, 6.97 s after initial submission. A question succeeded after restarting the API. The integration suite separately injects a transient embedding exception and requires success on attempt two.

### Paired synchronous control and queued ingestion

[All pairs and timestamps](../results/validation/ingestion.json) · [isolated harness](../evaluation/audit_ingestion.py)

The original hosted implementation has no comparable ingestion clock. Replaying its per-chunk Gemini calls would require quota approval. To measure the scheduling change, a test-only FastAPI route called the same current ingestion task inline and held that row out of the dispatcher. The other arm used the normal 202 endpoint, dispatcher, Redis and solo Celery worker. This compares two execution paths in the same implementation. It cannot establish a speedup over the old application.

Native API and worker processes used an isolated Docker PostgreSQL and Redis on the same Mac. One warmup pair was excluded. Twelve pairs used distinct 24-page synthetic PDFs, identical bytes within each pair, separate owners, six runs of each order and serial requests. Each of 24 measured jobs finished on attempt one with 24 chunks and matching within-pair vector hashes. These timings exclude Next.js.

| Interval in ms, p50 / p95 | Inline control | Queued |
|---|---:|---:|
| POST to acknowledgement (200 ready or 202 queued) | 104.91 / 157.46 | 5.50 / 10.23 |
| DB queued to claim | 1.88 / 6.68 | 794.04 / 1,309.16 |
| DB claim to ready | 95.46 / 139.86 | 124.42 / 133.36 |
| DB queued to ready | 97.18 / 146.73 | 902.67 / 1,442.52 |
| POST to observed ready | 104.92 / 157.47 | 917.68 / 1,462.94 |

A test trigger records PostgreSQL `clock_timestamp()` just before each state write. The inline claim gap is setup overhead. The asynchronous gap includes dispatch cadence, broker and worker pickup. Processing includes parsing, embedding, serialization and database work up to the ready write, excluding final commit. Client elapsed time uses a separate monotonic clock and checks queued status with a 10 ms sleep between requests. Intervals overlap and percentiles cannot be summed. **Acknowledgement was earlier and searchable completion was later.** The small sample and periodic dispatcher make generalization to larger queues unsafe.

### Integration checks and interruption during processing

The [local test record](../results/validation/pytest-final.txt) has 21 passes, including four [stack tests](../backend/tests/test_stack.py). The [gateway exercise](../evaluation/web.py) separately checked [a live local session](../results/validation/gateway.json) with an upload, four streams, saved history, feedback and deletion.

| Boundary | Verified behavior |
|---|---|
| Authentication | Anonymous documents and jobs requests returned 401 even with a forged owner on jobs. A valid local Auth.js session succeeded. An unrelated Origin returned 403. A forged browser owner could not override the session. Missing or wrong service credentials and a blank owner failed. |
| Isolation and duplicates | Five simultaneous uploads from one disposable account returned one ID. Identical bytes under a second database user produced a distinct index. Each owner had one indexed row and one attempt. Cross-owner status, query and both answer routes returned 404 after warming the cache. An owner field in the JSON body returned 422. Deleting the first document blocked cached retrieval and preserved access to the second. |
| Retry and persistence | Malformed PDF failed. Injected embedding failure recovered on attempt two. A separate [hard-kill drill](../evaluation/audit_stack.py) killed a worker after it claimed a 110-page PDF. Resubmission returned the same ID. A replacement recovered it after the real 180 s lease, **182.17 s** from confirmed worker exit to observed ready. The [record](../results/validation/crash.json) shows two attempts, 110 chunks, one durable indexed row and cleared payload. Restarting the API and worker preserved a fresh page-110 query with a different cache key. |

The gateway authenticates the session. FastAPI trusts the owner header from the authenticated gateway, so the shared token must remain server-only. The tests do not cover a compromised service token, live Google sign-in, database disaster recovery or multi-host failover.

## Controlled k6 search load

[Raw CSV and summaries](../results/k6/) · [script](../evaluation/load.js)

Each run used a closed loop of 10, 25, 50 or 100 virtual clients for six seconds plus drain. One synthetic 24-page document and one internal service identity. The unique workload varies a suffix to avoid hits. The repeated workload reuses a single query with a five-minute cache. Extra tokens also affect compute, so this is a workload comparison. No Next.js, generation, mock provider or external traffic. Actual ONNX query embedding on cache misses. k6 2.3.0 ignored the redundant top-level gracefulStop setting in this run. It was removed afterward.

[Recomputed results](../results/validation/k6.json) use one duration, HTTP failure flag, request record and combined status-and-count check per request. Throughput is count divided by measured duration including drain. Percentiles recomputed from compressed CSV agree with the summaries. Every HTTP status was 200.

| Workload | Clients | Requests | Req/s | p50 ms | p95 ms | HTTP error | Failed checks |
|---|---:|---:|---:|---:|---:|---:|---:|
| unique | 10 | 993 | 164.36 | 58.51 | 81.93 | 0% | 0 |
| unique | 25 | 1,011 | 166.38 | 144.68 | 236.27 | 0% | 0 |
| unique | 50 | 1,042 | 164.43 | 288.49 | 412.32 | 0% | 0 |
| unique | 100 | 990 | 155.08 | 627.16 | 807.29 | 0% | 0 |
| repeated | 10 | 3,224 | 536.35 | 16.43 | 28.74 | 0% | 0 |
| repeated | 25 | 3,357 | 557.22 | 43.14 | 61.25 | 0% | 0 |
| repeated | 50 | 3,323 | 549.02 | 87.43 | 107.57 | 0% | 0 |
| repeated | 100 | 3,275 | 536.43 | 178.24 | 239.67 | 0% | 0 |

One mid-run Docker snapshot per run gives **CPU % / memory MiB** per container. CPU sums across cores. These observations give neither peaks nor means. No host, worker or load-generator resource series was recorded.

| Workload | Clients | API | Redis | PostgreSQL |
|---|---:|---:|---:|---:|
| unique | 10 | 590.90% / 344.6 | 5.01% / 10.55 | 17.84% / 42.55 |
| unique | 25 | 574.36% / 354.1 | 3.46% / 10.93 | 14.26% / 41.37 |
| unique | 50 | 668.85% / 368.4 | 3.49% / 11.37 | 12.55% / 42.28 |
| unique | 100 | 609.72% / 383.7 | 3.59% / 11.89 | 27.72% / 42.24 |
| repeated | 10 | 156.62% / 370.7 | 2.34% / 12.15 | 13.97% / 42.14 |
| repeated | 25 | 158.28% / 370.1 | 2.23% / 12.15 | 12.85% / 41.88 |
| repeated | 50 | 149.92% / 370.5 | 3.08% / 12.14 | 14.30% / 41.9 |
| repeated | 100 | 154.39% / 371.2 | 2.21% / 12.15 | 17.37% / 42.2 |

All 17,215 checks passed across 4,036 unique and 13,179 repeated requests. A passing check verifies response shape and HTTP status only. Short closed-loop trials on one document cannot establish sustained capacity, multi-tenant throughput or concurrent generative chat performance.

## Deployment and hosted inference

[Read-only observations](../results/validation/access.json) · [Staging checklist](DEPLOYMENT.md)

On 23 December 2026 the authorized Vercel project reported READY on `main` at `30fcf2f`. Its legacy `NEXT_PUBLIC_FASTAPI_URL` does not configure the new gateway. Production lacks the required server-side `FASTAPI_URL` and `SERVICE_TOKEN`. Set an explicit HTTPS `AUTH_URL` for cutover and verify OAuth callback, credentials and schema against staging. Presence of an environment variable does not establish that the value works.

[Render health](https://contextq.onrender.com/health) returned 200 in 31.05 s, while readiness returned 404 in 0.58 s. The [public schema](https://contextq.onrender.com/openapi.json) lists only health, upload, retrieval and two answer routes. It lacks readiness and job status, consistent with the earlier API. Public observations cannot establish the exact revision, cause of the delay or state of private dependencies. Render dashboard sign-in is required. No authorized CLI or API session was available. Verify the service branch, build and start commands, logs, worker, Redis, shared migrated PostgreSQL, server token and reachability from Vercel before switching either tier. No production changes or paid provisioning took place.

The [project billing tier](https://ai.google.dev/gemini-api/docs/billing) and [model-specific quota](https://ai.google.dev/gemini-api/docs/rate-limits) could not be confirmed. The available [AI Studio view](https://aistudio.google.com/rate-limit) requires sign-in. A key alone is insufficient. Only after confirming a free-tier project for that key and available quota for a named generation model should one synthetic, answerable request be sent through `streamGenerateContent`. Verify streamed text, final STOP, source and provider usage before claiming success. No billable fallback is authorized. This audit made zero Gemini calls.

## Reproduction

Use the [development prerequisites](DEPLOYMENT.md). Keep outputs separate from recorded files. The public quality audit reads the fixed test inputs. The private `manual --chroma` variant also needs the six original local inputs and previously cached `contextq-fastapi:latest` image. It runs that legacy parser and Chroma without networking. Do not publish the image or the private inputs.

```sh
.venv/bin/python -m evaluation.audit_quality campus > .local/replay-campus.json
.venv/bin/python -m evaluation.audit_quality k6 > .local/replay-k6.json
.venv/bin/python -m pytest -q backend/tests/test_evidence.py
```

The controlled timing and crash experiments require a dedicated empty Compose project, the local models and free loopback ports 55432, 56379 and 58000. Both start their own API and worker. Use the repository root and run them serially. Do not run the trigger or process-interruption experiments against shared services.

```sh
scripts/stack -p cq-final-audit -f docker-compose.yml -f scripts/host.yml up -d --no-build --wait postgres redis
scripts/host prisma migrate deploy
scripts/host python -m evaluation.audit_ingestion > .local/replay-ingestion.json
scripts/host python -m evaluation.audit_stack > .local/replay-crash.json
scripts/stack -p cq-final-audit -f docker-compose.yml -f scripts/host.yml stop postgres redis
```

Use the [CI steps](../.github/workflows/verify.yml) for the full local service suite. No production deployment, student adoption, time saved or operating-cost reduction is inferred from these results.
