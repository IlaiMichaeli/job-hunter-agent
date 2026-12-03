-- Postings with a missing or malformed URL.
SELECT s.name AS source, p.external_id, p.title, p.url
FROM postings AS p
JOIN sources AS s USING (source_id)
WHERE p.last_seen_run = :run_id
  AND (p.url IS NULL
       OR (p.url NOT LIKE 'http://_%' AND p.url NOT LIKE 'https://_%')
       OR instr(p.url, ' ') > 0)
ORDER BY source, p.external_id;
