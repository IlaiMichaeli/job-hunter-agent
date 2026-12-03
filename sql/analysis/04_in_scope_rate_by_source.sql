SELECT s.name AS source, s.ats,
       SUM(st.found) AS found,
       SUM(st.in_scope_count) AS in_scope,
       ROUND(100.0 * SUM(st.in_scope_count) / NULLIF(SUM(st.found), 0), 1) AS in_scope_pct
FROM run_source_stats AS st
JOIN sources AS s USING (source_id)
GROUP BY s.source_id
ORDER BY in_scope_pct DESC, found DESC;
