-- Sources that could not be read in this run.
SELECT s.name AS source, s.ats, s.board_id, r.error_type, r.error_detail
FROM run_source_stats AS r
JOIN sources AS s USING (source_id)
WHERE r.run_id = :run_id AND r.status = 'failed'
ORDER BY source;
