-- Same company + title + location reported by more than one source.
SELECT p.company, p.title, p.location,
       COUNT(DISTINCT p.source_id) AS source_count,
       GROUP_CONCAT(DISTINCT s.ats) AS ats_list
FROM postings AS p
JOIN sources AS s USING (source_id)
WHERE p.last_seen_run = :run_id
GROUP BY lower(trim(p.company)), lower(trim(p.title)), lower(trim(p.location))
HAVING COUNT(DISTINCT p.source_id) > 1
ORDER BY source_count DESC, p.company, p.title;
