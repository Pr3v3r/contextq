-- Optional local pilot: operator aggregate query. Run from a restricted operator session.
-- The shared 'local-demo' identity is EXCLUDED from all student totals below.
-- Counts retained 2.0 records only; deletions lower totals, and accounts are a proxy for people.
WITH students AS (
  SELECT DISTINCT "userId" AS uid
  FROM "Account"
  WHERE provider = 'google' AND "userId" <> 'local-demo'
), docs AS (
  SELECT d.* FROM "Document" d JOIN students s ON d."userId" = s.uid
), answers AS (
  SELECT m.* FROM "Message" m JOIN docs d ON m."documentId" = d.id
  WHERE m.role = 'assistant' AND m.answered IS NOT NULL
), active AS (
  SELECT "userId", "finishedAt" AT TIME ZONE 'UTC' AS ts FROM docs WHERE state = 'ready'
  UNION ALL SELECT "userId", "createdAt" FROM answers
), people AS (
  SELECT "userId", count(DISTINCT ts::date) AS days, max(ts) AS last_seen
  FROM active GROUP BY "userId"
)
SELECT count(*) AS distinct_active_students,
  count(*) FILTER (WHERE last_seen >= (now() AT TIME ZONE 'UTC') - interval '7 days') AS active_7d,
  count(*) FILTER (WHERE days >= 2) AS returning_students,
  (SELECT count(*) FROM docs WHERE state = 'ready') AS indexed_documents,
  (SELECT count(*) FROM answers WHERE answered) AS answered_questions,
  (SELECT count(*) FROM answers WHERE NOT answered) AS abstentions,
  (SELECT count("helpful") FROM answers) AS feedback_votes,
  (SELECT count(*) FROM answers WHERE helpful) AS positive_votes,
  (SELECT sum((usage->>'calls')::bigint) FROM answers) AS provider_calls
FROM people;

-- Shared local demo activity is reported separately and never counted as student adoption.
SELECT (SELECT count(*) FROM "Document" WHERE "userId" = 'local-demo' AND state = 'ready') AS demo_documents,
  (SELECT count(*) FROM "Message" WHERE "userId" = 'local-demo' AND role = 'assistant' AND answered IS NOT NULL) AS demo_answers,
  (SELECT count("helpful") FROM "Message" WHERE "userId" = 'local-demo' AND role = 'assistant') AS demo_votes;
