-- Failure rate per source per day, so a source that starts breaking shows up over time.
SELECT s.name AS source, s.ats, date(r.started_at) AS run_date,
       COUNT(*) AS runs,
       SUM(st.status = 'failed') AS failures,
       ROUND(100.0 * SUM(st.status = 'failed') / COUNT(*), 1) AS failure_pct
FROM run_source_stats AS st
JOIN runs AS r USING (run_id)
JOIN sources AS s USING (source_id)
GROUP BY s.source_id, run_date
ORDER BY failure_pct DESC, source, run_date;
