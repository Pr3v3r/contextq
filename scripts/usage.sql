-- Run from a restricted operator session. All metrics refer to retained 2.0 records.
WITH users AS (
  SELECT DISTINCT "userId" AS uid FROM "Account" WHERE provider='google'
), docs AS (
  SELECT d.* FROM "Document" d JOIN users u ON d."userId"=u.uid WHERE state='ready'
), answers AS (
  SELECT m.* FROM "Message" m JOIN docs d ON m."documentId"=d.id
  WHERE m.role='assistant' AND m.answered IS NOT NULL
), active AS (
  SELECT "userId", "finishedAt" AT TIME ZONE 'UTC' AS ts FROM docs
  UNION ALL SELECT "userId","createdAt" FROM answers
), people AS (
  SELECT "userId", count(DISTINCT ts::date) AS days, max(ts) AS last_seen
  FROM active GROUP BY "userId"
)
SELECT count(*) AS distinct_active_accounts,
  count(*) FILTER(WHERE last_seen >= (now() AT TIME ZONE 'UTC')-interval '7 days') AS active_7d,
  count(*) FILTER(WHERE days>=2) AS returning_accounts,
  (SELECT count(*) FROM docs) AS indexed_documents,
  (SELECT count(*) FROM answers WHERE answered) AS answered_questions,
  (SELECT count(*) FROM answers WHERE NOT answered) AS abstentions,
  (SELECT count(helpful) FROM answers) AS votes,
  (SELECT count(*) FROM answers WHERE helpful) AS positive_votes,
  (SELECT sum((usage->>'calls')::bigint) FROM answers) AS provider_calls,
  (SELECT sum((usage->>'totalTokenCount')::bigint) FROM answers) AS provider_tokens
FROM people;

-- Optional forecast using explicitly supplied per-million USD rates for one model.
-- Example session settings: SET contextq.input_usd = '...'; SET contextq.output_usd = '...';
-- Leave unset for unknown. Excludes failed calls, cached pricing and deleted history.
SELECT sum(
    (usage->>'promptTokenCount')::numeric * current_setting('contextq.input_usd',true)::numeric
    + ((usage->>'totalTokenCount')::numeric - (usage->>'promptTokenCount')::numeric)
       * current_setting('contextq.output_usd',true)::numeric
  ) / 1000000 AS estimated_usd
FROM "Message" m
WHERE role='assistant' AND usage->>'calls'='1'
  AND EXISTS(SELECT 1 FROM "Account" a WHERE a."userId"=m."userId" AND a.provider='google');
