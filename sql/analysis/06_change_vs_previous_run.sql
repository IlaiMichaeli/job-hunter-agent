-- Window function: LAG looks one row back inside each source's own history.
WITH history AS (
    SELECT run_id, source_id, status, found,
           LAG(found) OVER (PARTITION BY source_id ORDER BY run_id) AS previous_found
    FROM run_source_stats
)
SELECT h.run_id, s.name AS source, h.status, h.previous_found, h.found,
       h.found - h.previous_found AS change
FROM history AS h
JOIN sources AS s USING (source_id)
ORDER BY h.run_id, source;
