-- Postings seen in this run with no posting date, per source.
SELECT s.name AS source, s.ats, COUNT(*) AS missing_posted_date
FROM postings AS p
JOIN sources AS s USING (source_id)
WHERE p.last_seen_run = :run_id AND p.posted_date IS NULL
GROUP BY s.source_id
ORDER BY missing_posted_date DESC, source;
