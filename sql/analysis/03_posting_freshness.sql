-- Age of the postings seen in the latest run, measured at the date of that run.
WITH latest AS (
    SELECT run_id, date(started_at) AS run_date FROM runs ORDER BY run_id DESC LIMIT 1
),
aged AS (
    SELECT p.in_scope, julianday(l.run_date) - julianday(p.posted_date) AS age_days
    FROM postings AS p
    JOIN latest AS l ON p.last_seen_run = l.run_id
)
SELECT CASE
           WHEN age_days IS NULL THEN '5: no date'
           WHEN age_days <= 7 THEN '1: 0-7 days'
           WHEN age_days <= 30 THEN '2: 8-30 days'
           WHEN age_days <= 90 THEN '3: 31-90 days'
           ELSE '4: over 90 days'
       END AS age_bucket,
       COUNT(*) AS postings,
       SUM(in_scope) AS in_scope
FROM aged
GROUP BY age_bucket
ORDER BY age_bucket;
