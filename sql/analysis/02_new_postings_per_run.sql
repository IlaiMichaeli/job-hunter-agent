SELECT r.run_id, r.started_at,
       COUNT(p.posting_id) AS new_postings,
       COALESCE(SUM(p.in_scope), 0) AS new_in_scope
FROM runs AS r
LEFT JOIN postings AS p ON p.first_seen_run = r.run_id
GROUP BY r.run_id
ORDER BY r.run_id;
