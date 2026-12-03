-- Sources that returned less than half of what their previous successful run returned.
-- Boards that had fewer than 5 postings are ignored: small numbers swing too much.
WITH history AS (
    SELECT run_id, source_id, found,
           LAG(found) OVER (PARTITION BY source_id ORDER BY run_id) AS previous_found
    FROM run_source_stats
    WHERE status = 'ok'
)
SELECT s.name AS source, s.ats, s.board_id, h.previous_found, h.found
FROM history AS h
JOIN sources AS s USING (source_id)
WHERE h.run_id = :run_id AND h.previous_found >= 5 AND h.found < h.previous_found * 0.5
ORDER BY source;
