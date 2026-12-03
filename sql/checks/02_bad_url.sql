-- Broken URLs: missing, malformed or with an unresolved placeholder such as ":title" or "{id}".
-- "replaced" rows had a broken URL from the source and now use the job board URL instead.
SELECT s.name AS source, p.external_id, p.title,
       CASE WHEN p.source_url IS NULL THEN 'broken' ELSE 'replaced' END AS status,
       COALESCE(p.source_url, p.url) AS broken_url, p.url AS url_in_use
FROM postings AS p
JOIN sources AS s USING (source_id)
WHERE p.last_seen_run = :run_id
  AND (p.source_url IS NOT NULL
       OR p.url IS NULL
       OR (p.url NOT LIKE 'http://_%' AND p.url NOT LIKE 'https://_%')
       OR instr(p.url, ' ') > 0
       OR p.url GLOB '*/:[A-Za-z_]*'
       OR instr(p.url, '{') > 0
       OR instr(p.url, '}') > 0
       OR lower(p.url) GLOB '*%7[bd]*')
ORDER BY status, source, p.external_id;
