# ContextQ 2.0 progress

Starting point 30fcf2f. Audit complete. All three private rescoring runs agree at 12/18, 16/18, 17/18, MRR 0.76389. Next run a fresh local reference, evaluate on separated corpora, then connect durable ingestion, authenticated chat, load tests and delivery. Exact Gemini replay needs permission to send private material and incur possible costs. Production and adoption unverified.

629c292 local reference, 91 chunks in 5.102 s, 13/18 Hit@5. 93f5b12 froze the corpus and grid. Development hybrid at 700/100 found 47/48 first pages. Reranking ten candidate sentences beat the overlap selector (46 vs 31 of 48 correct at chosen thresholds). Lock hybrid and logit >= -2 for best dev abstention F1 before reading held-out scores. Keep failed variants in results/dev.json. npm audit after updates returned zero reported vulnerabilities.
