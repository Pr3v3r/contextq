# What changed and how it was measured

The new local pipeline found all required evidence within five passages for **16 of 18** manual questions. A fresh local MiniLM reference found **13 of 18**. The archived Gemini run still scores higher at 17 of 18 after correction. A different, original campus dataset tests answers and abstention. Neither dataset measures student outcomes.

All measurements here were made on an 8 GiB Apple M1. The offline experiments ran natively on macOS arm64 with Python 3.13.1, ONNX Runtime CPU, two intra-op threads, batches of eight and no paid provider. The service experiments ran under Docker Desktop (Linux arm64, about 5.79 GiB visible). Jobs, web requests and k6 have different clocks and workloads. Use [the revision map](../results/revisions.json) to resolve original local hashes to identical published Git trees. The original hashes remain in raw files to preserve provenance.

## The original claim

[Regrade](../results/history.json) · [scorer](../evaluation/history.py) · [source audit](CONTEXTQ_2_AUDIT.md)

The three archived results originally reported 72.2%, 83.3% and 100% Hit@5. Applying one rubric to their stored passages gives identical ranks. Q5 matched a year beginning with 20 immediately after a protection-code label. The old substring match accepted that as the actual rating. The corrected code uses word boundaries, normalizes typography and PDF line breaks, separates joined identical dimensions and disallows matching one phrase across chunk boundaries. Q16 retains its legitimate repeated clearance measurement. A rank is the first prefix covering **every** required fact group, allowing alternatives within each group. A miss gets reciprocal rank zero. Only 18 answerable cases count. Two unsupported probes have no relevance judgment.

This is phrase coverage, which can miss paraphrases and credit unrelated occurrences. It does not verify that a generated response is factually correct. The private manual, question files and complete archived responses are preserved locally. Their hashes and ranks are public. No external model was sent this manual during the upgrade.

## Technical manual comparison

[Dense reference](../results/dense.json) · [page-aware experiment](../results/manual.json)

| Retrieval | Hit@1 | Hit@3 | Hit@5 | MRR@5 | p50 / p95 ms |
|---|---:|---:|---:|---:|---:|
| Archived Gemini/Chroma, rescored | 66.7% | 88.9% | 94.4% | .764 | unavailable |
| Local dense, original 1000/200 | 38.9% | 66.7% | 72.2% | .532 | 3.36 / 4.29 |
| Local dense, page 700/100 | 44.4% | 61.1% | 66.7% | .542 | 4.05 / 6.42 |
| BM25, page | 50.0% | 72.2% | 88.9% | .629 | 3.39 / 4.37 |
| Reciprocal rank fusion, page | 50.0% | 77.8% | 88.9% | .643 | 8.84 / 29.15 |
| **Weighted hybrid, page** | **50.0%** | **72.2%** | **88.9%** | **.638** | **6.82 / 7.52** |
| RRF + top-ten chunk rerank | 55.6% | 72.2% | 83.3% | .655 | 595 / 937 |

The local reference replicated the page markers, splitter and top-five depth, using local MiniLM with normalized dot product in place of hosted embeddings and Chroma. It is a substitute baseline. No old vectors or pinned model revision existed for an exact replay. The same local encoder and PDF were used for both fresh runs. The combined change adds three successes, or 16.7 percentage points. At fixed page chunking, hybrid added four versus dense. The manual was already seen during the audit. Treat this as a secondary domain check, never a blind test.

The 91-chunk reference took 5.10 s through embedding versus 5.53 s for 134 page chunks, including model initialization and excluding storage. Native process peak RSS was 369 MiB for the reference and 491 MiB for the entire five-variant run. The latter overlapped a separate Docker restart drill. These single-run timings are descriptive. They do not demonstrate faster indexing. Query timings include both probes. Cold chunk reranker loading affects the first cross-encoder query.

## Public benchmark v1

[Handbook and annotations](../evaluation/campus.txt) · [development runs](../results/dev.json) · [sentence grid](../results/sentences-dev.json) · [held-out ranks](../results/test.json) · [held-out predictions](../results/sentences-test.json)

Two fictional 24-page handbooks each contain six topics, with two facts per page. The 120 authored questions comprise 96 answerable and 24 unsupported cases. Each split has 48 positives and 12 negatives. Topics, facts and questions are disjoint. The dataset and grid were committed at 54b82df, then the selection at 400dff5 before scoring test. Future tuning requires a fresh holdout. This is a small, mostly single-fact synthetic benchmark with many shared lexical cues. It is easier than an arbitrary textbook.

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

**The answer selector drove the gain.** Hybrid lost two first hits to dense on test. Both retrieved all relevant evidence by rank three. Dense and hybrid p50/p95 were 2.45/3.07 and 2.48/3.04 ms. Sentence selection separately took 30.69/37.69 ms. Do not add independent percentiles.

Correctness requires both the reference substring in the answer and the right source page. Citation precision counts correct supporting quotes among all non-abstentions, including erroneous answers to negative probes. The selected system returned 52 quotes, all verbatim from the cited chunk by construction. This is a support check, not independent semantic faithfulness grading. It chose one wrong passage, declined two answerable prompts and answered six unsupported prompts. Abstention treats refusal as positive. The raw predictions include the best candidate even below threshold, so apply the frozen threshold when reviewing them. No LLM grader or live Gemini output was used.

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

## Controlled k6 search load

[Raw CSV and summaries](../results/k6/) · [script](../evaluation/load.js)

Each run used a closed loop of 10, 25, 50 or 100 virtual clients for six seconds plus drain. One synthetic 24-page document and one internal service identity. The unique workload varies a suffix to avoid hits. The repeated workload reuses a single query with a five-minute cache. Extra tokens also affect compute, so this is a workload comparison. No Next.js, generation, mock provider or external traffic. Actual ONNX query embedding on cache misses. k6 2.3.0 ignored the redundant top-level gracefulStop setting in this run. It was removed afterward.

| Clients | Unique req/s | p50 / p95 ms | Repeated req/s | p50 / p95 ms |
|---:|---:|---:|---:|---:|
| 10 | 164 | 59 / 82 | 536 | 16 / 29 |
| 25 | 166 | 145 / 236 | 557 | 43 / 61 |
| 50 | 164 | 288 / 412 | 549 | 87 / 108 |
| 100 | 155 | 627 / 807 | 536 | 178 / 240 |

All 17,215 responses passed HTTP and five-result checks. One mid-run Docker snapshot per level recorded API memory between 345 and 384 MiB and CPU about 574–669% on unique requests, 150–158% on repeated ones. CPU is summed across cores. This is short-run saturation evidence. It cannot predict sustained capacity, many-document behavior or concurrent LLM chat.

See [reproduction instructions](DEPLOYMENT.md). Synthetic accounts are excluded from the adoption query. No time saved, real users, provider savings or production reliability are claimed.
