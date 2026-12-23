# ContextQ · Can a PDF answer show its work?

**Role** Full-stack engineering and retrieval evaluation<br>
**Constraint** An 8 GB Apple Silicon laptop and no paid model calls during development

A student looking for a borrowing limit needs the rule and the page it came from. An early version of ContextQ kept its index in memory and its scoring script overstated retrieval quality. I rebuilt the path from upload to evidence and measured each stage.

## The first bug was in the benchmark

One test asked about a technical protection rating. The scorer accepted a nearby year as part of the rating and awarded a hit. Regrading three saved runs with one rubric reduced the best historical top-five score to 17 of 18. I kept the originals private, published the evidence ranks and created a separate local baseline.

## The improvement came after retrieval

I compared keyword search, dense vectors, two fusion methods and reranking. With the same page chunks, hybrid search found the required evidence for 16 of 18 manual questions, compared with 12 using only dense vectors. On a new fictional student handbook, dense search actually found more first-ranked pages on held-out topics. Both methods found all target pages by rank three.

The bigger gain came from choosing a sentence within those pages. On 48 answerable synthetic questions, scoring the same ten sentences alongside each question raised correct first choices from 35 to 47. The refusal rule then filtered out two correct quotes, leaving 45. The system still answered half of the unsupported prompts. That failure is visible in the report and explains why the interface keeps evidence close to the answer.

## A restart should not erase an upload

The API saves the upload and job state together. A worker embeds the text, commits its page index and discards the temporary file. When I stopped the worker and submitted the same sample twice, one job survived. It finished 4.87 seconds after worker startup began. Restarting the API left the index usable.

In ten small local uploads the median acknowledgement was 10 ms. Searchability took 948 ms. Showing both numbers makes the waiting time visible. Public deployment is deferred; the optional next validation step is a consented local pilot on real study materials, with account-level activity and optional helpfulness votes.

[Source](https://github.com/Pr3v3r/contextq/tree/contextq-2) · [Experiments](BENCHMARK_REPORT.md) · [Architecture](ARCHITECTURE_DECISIONS.md)

---

## Demo script · about 90 seconds

| Time | Screen | Narration |
|---|---|---|
| 0–12 s | Open the local study space. Choose **Try the sample campus guide**. | “ContextQ finds a passage inside a PDF and shows where it came from. This example uses a fictional campus guide and runs locally.” |
| 12–25 s | Show the processing indicator, then the document title. | “The API accepts a job. The background worker extracts text by page, builds a private index and marks the document ready.” |
| 25–40 s | Select **How many books may I borrow from the library?** and send it. Expand Page 2. | “The guide says twelve books. I can check the source and rate the answer.” |
| 40–52 s | Ask an unrelated question, such as “What is the orbital period of Mars?” Show the actual outcome. | “Weak evidence should trigger a refusal. On my held-out set that happened for six of twelve unsupported questions. Wrong matches still happen.” |
| 52–65 s | Reopen the document from the sidebar. Show history and the recovery JSON. | “Repeated uploads reuse the same job. I also stopped the worker, submitted the document twice and verified that the index survived an API restart.” |
| 65–81 s | Show the report’s held-out table and time-to-ready row. | “The system returned the right quote and page for 45 of 48 answerable synthetic questions. Median time until a small PDF was searchable was about a second.” |
| 81–90 s | End on the public branch and the evidence links. | “The raw results include failures, and the automated tests check the scoring. These are local experiments. Real student impact is the next question.” |

Record only sample data. Hide credentials, terminals containing environment variables, user profiles and unrelated tabs. If a suggested question no longer appears because the sample already has history, type it manually. Never stage a refusal or present synthetic accounts as students.
