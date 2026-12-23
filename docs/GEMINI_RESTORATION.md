# Gemini restoration — pending live acceptance

Baseline: 2ee171f. Existing benchmark artifacts are unchanged and describe extractive answering, not Gemini quality. No hosted requests were made during this patch.

Gemini receives full retrieved chunks without an extractive gate. The default mode is Gemini; missing keys and provider errors are explicit. History is limited to six messages from the authenticated document owner. Follow-up retrieval uses a bounded prior question; summaries include up to twenty evenly spaced chunks plus top retrieval hits, not guaranteed full-document coverage. Citations are checked for valid supplied page numbers, not semantic entailment. Streamed text is provisional until final citation validation. Greeting responses are deterministic and cost-free. Offline extraction remains explicitly configurable.

## Local acceptance

1. Confirm a free generation quota in Google AI Studio. Run `python3 scripts/gemini-setup.py` and `scripts/demo` from the repository root. Do not send private PDFs to Google without permission.
2. Open localhost:3000/login, choose Open local study space, upload an authorized PDF. Verify greetings, dashboard port 8090 and shop URL on JUDGE-FLOW if authorized, a summary, a follow-up, and an unsupported question. Check every cited page manually. Confirm persistence after refresh.
3. Run the offline provider tests with `python -m pytest -q backend/tests/test_gemini.py`. Run existing full isolated stack tests in explicit extractive mode, preserving the original benchmark conditions. Run frontend lint/build and Ruff formatting/checks before committing.
4. Record actual live generation results separately. Do not claim completion or new metrics until verified.

Sandbox validation: 11 mocked provider tests passed; Python compilation passed. Docker unavailable, dependency installation blocked by DNS, so full-stack tests, frontend build, Ruff and live Gemini were not executed here. Model availability and billing tier are unverified. No repository push performed.
