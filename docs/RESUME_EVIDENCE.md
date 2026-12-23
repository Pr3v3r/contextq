# Six resume bullets checked against the evidence

These describe local experiments. Keep the dataset and workload qualifiers when shortening them.

## Machine learning

- Combined semantic and keyword search to find all required evidence in the top five passages for 16 of 18 technical-manual questions, compared with 12 using semantic search on the same page chunks.
- Applied a local cross-encoder to the same ten candidate sentences per question, raising correct first choices from 35 to 47 on 48 answerable synthetic questions.
- Created a 120-question benchmark and tested when the system should decline to answer. On 60 test prompts, it returned 45 correct quotes and correctly declined 6 of 12 unsupported questions.

## Software engineering

- Built a PDF indexing queue with Celery, Redis and PostgreSQL. In 12 paired local trials with 24-page PDFs, median upload acknowledgement fell from 105 ms to 5.5 ms, while queued documents became searchable in 918 ms at the median.
- Deduplicated five concurrent uploads into one job and verified that a separate 110-page indexing job recovered after a worker crash and remained searchable after restart.
- Tested a local retrieval API with k6 across 10–100 virtual clients. All 17,215 responses passed status and result-count checks, with 155 unique requests per second at 100 clients.

## What changed in each claim

| Original claim | Audit decision | Implementation and independent check |
|---|---|---|
| ML 1 · 13 to 16 | Replaced the comparison that changed chunking and ranking together. On an already-seen manual, page-based BM25 alone also scored 16, joined hybrid scored 17 and the archive scored 17. No claim of beating the archive. | [Search](../backend/retrieval.py) and [factor results](../results/validation/parser.json). Count complete ranks across 18 positives for page_dense and page_hybrid. |
| ML 2 · 32 to 45 attributed to the cross-encoder | Isolated ranking with both refusal thresholds off. There were 13 gains and one loss. Applying the final threshold reduces 47 correct first choices to 45 returned quotes. Neither run generated prose. | [Sentence selection](../backend/retrieval.py) and [all 60 outputs](../results/validation/campus.json). Compare first_candidate with cross_no_gate, then deployed. |
| ML 3 · refusal F1 of .32 to .60 | Correct for the two complete selectors. Replaced jargon with counts and disclosed missed refusals. Scores describe an internal topic split. The test author had access to all questions. | [Dataset](../evaluation/campus.txt), [grader](../evaluation/experiment.py), [baseline](../results/test.json), [selected](../results/sentences-test.json). Refusal true positives, false positives and misses changed from 4/9/8 to 6/2/6. |
| Software 1 · 10 ms and 948 ms | Valid for the [original ten web uploads](../results/docker-web-final.json). Used a paired API control for the new bullet. Median observed completion increased from 105 to 918 ms, including 794 ms median queue wait. No processing speedup claim. | [Inline control](../evaluation/audit_ingestion.py) and [timing pairs](../results/validation/ingestion.json). Same current indexing code, different scheduling. Exclude pair zero. |
| Software 2 · 4.87 seconds | That [drill](../results/recovery.json) measured from starting an idle worker. Replaced it with distinct duplicate and mid-job interruption tests. The latter took 182.17 s after exit, including a 180 s lease. | [Concurrent uploads](../backend/tests/test_stack.py), [test log](../results/validation/pytest-final.txt), [crash harness](../evaluation/audit_stack.py) and [result](../results/validation/crash.json). One successful drill establishes no uptime guarantee. |
| Software 3 · 17,215 and 155/s | Retained with scope. Eight six-second runs used one account and document. At 100 clients the unique run had 990 requests, 155.08/s and 807.29 ms p95. No chat or sustained capacity claim. | [k6 script](../evaluation/load.js), [raw points](../results/k6/) and [recomputed metrics](../results/validation/k6.json). Sum unique and repeated counts. The check requires HTTP 200 and five passages. |

[Automated checks](../backend/tests/test_evidence.py) and the [full report](BENCHMARK_REPORT.md) document the denominators, limitations and raw evidence. No external generation, production deployment, cost savings or student usage claim is supported.
