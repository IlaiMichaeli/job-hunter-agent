SELECT st.run_id, s.name AS source, s.ats, st.status, st.found, st.in_scope_count
FROM run_source_stats AS st
JOIN sources AS s USING (source_id)
ORDER BY st.run_id, st.found DESC, source;
