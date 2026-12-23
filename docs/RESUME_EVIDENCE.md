# Resume evidence

Use the relevant three bullets for each resume. Keep the corpus, denominator and local qualifiers. All outcomes below come from controlled tests. There are no production or adoption claims.

## AI and machine learning

- Raised complete top-five evidence retrieval from 13/18 to 16/18 technical-manual questions by combining page-aware PDF indexing, semantic search and BM25 on an 8 GB Mac.
- Improved correct, page-supported answers from 32/48 to 45/48 on held-out synthetic questions by reranking candidate sentences with a local cross-encoder.
- Built a 120-question evaluation set and improved abstention F1 from 0.32 to 0.60 on its 60-question held-out split, including 12 unsupported prompts.

## Software engineering

- Built asynchronous PDF ingestion with PostgreSQL, Celery and Redis. Across 10 local 24-page uploads, median acknowledgement was 10 ms and median time to searchable content was 948 ms.
- Implemented duplicate prevention and durable job recovery. During a local worker outage, two identical uploads produced one job that became searchable 4.87 seconds after worker startup began and survived API restart.
- Load-tested the retrieval API with k6 across 10–100 virtual clients, recording zero failed response checks in 17,215 local requests and 155 requests/s for unique queries at 100 clients.

## Trace each statement

| Claim | Implementation | Raw evidence and calculation |
|---|---|---|
| ML 1 | [Dense reference](../evaluation/baseline.py), [page experiment](../evaluation/manual.py) | [Reference](../results/dense.json) vs [hybrid](../results/manual.json). Compare complete Hit@5 on the same PDF hash. 72.2% → 88.9%. The older Gemini run was stronger. |
| ML 2 | [passages and extract](../backend/retrieval.py) | [Hybrid overlap at .40](../results/test.json) vs [sentence logit ≥ −2](../results/sentences-test.json). Correct means annotated substring plus matching page. 66.7% → 93.75%. |
| ML 3 | [Labels](../evaluation/campus.txt), [scorer](../evaluation/experiment.py) | Same two files. TP/FP/FN changed from 4/9/8 to 6/2/6. F1 = 2TP/(2TP+FP+FN). Six unsupported prompts still got answers. |
| SDE 1 | [Gateway](../src/lib/gateway.ts), [worker](../backend/jobs.py) | [Ten runs](../results/docker-web-final.json). Use ack_ms and completion_ms separately. No processing speedup claim. |
| SDE 2 | [Outage drill](../evaluation/recovery.py) | [One recovery](../results/recovery.json). Timer starts before Compose starts the worker. It includes process and model startup. |
| SDE 3 | [Load generator](../evaluation/load.js) | [Eight summaries and compressed point files](../results/k6/). Sum http_reqs counts. Check unique-100 for rate and 807 ms p95. One document, closed loop, no answer generation. |

[Evidence regression tests](../backend/tests/test_evidence.py) recompute ranking, answer and load facts from published inputs. [Revision map](../results/revisions.json) ties local hashes to public source trees. See [methods and limitations](BENCHMARK_REPORT.md) before discussing the results. Do not advertise the invalid historical 100% score, an LLM accuracy score, money saved or student usage.
