"""Run the SQL files and format their results as Markdown."""
from pathlib import Path

SQL_DIR = Path(__file__).resolve().parent.parent / "sql"
MAX_ROWS = 50


def query(conn, path, run_id):
    cursor = conn.execute(path.read_text(encoding="utf-8"), {"run_id": run_id})
    return [column[0] for column in cursor.description], [list(row) for row in cursor.fetchall()]


def table(columns, rows, limit=MAX_ROWS):
    if not rows:
        return "No rows.\n"

    def cell(value):
        return "" if value is None else str(value).replace("|", "/")

    lines = ["| " + " | ".join(columns) + " |", "|" + "---|" * len(columns)]
    lines += ["| " + " | ".join(cell(v) for v in row) + " |" for row in rows[:limit]]
    if limit and len(rows) > limit:
        lines.append(f"\n{len(rows) - limit} more rows not shown.")
    return "\n".join(lines) + "\n"


def section(conn, folder, run_id, limit=MAX_ROWS):
    parts = []
    for path in sorted((SQL_DIR / folder).glob("*.sql")):
        columns, rows = query(conn, path, run_id)
        parts.append(f"### {path.stem} ({len(rows)} rows)\n\n{table(columns, rows, limit)}")
    return "\n".join(parts)


def summary(conn, run_id):
    sources, ok, found, in_scope, years = conn.execute(
        """SELECT COUNT(*), SUM(status = 'ok'), SUM(found), SUM(in_scope_count),
                  SUM(years_excluded)
           FROM run_source_stats WHERE run_id = ?""", (run_id,)
    ).fetchone()
    jobspace = conn.execute(
        """SELECT 1 FROM run_source_stats JOIN sources USING (source_id)
           WHERE run_id = ? AND ats = 'jobspace'""", (run_id,)).fetchone()
    note = "" if jobspace else " Job Space was not included (no JOBSPACE_API_KEY)."
    return (
        f"# Run {run_id}\n\n"
        f"Sources: {sources} queried, {ok or 0} ok, {sources - (ok or 0)} failed. "
        f"Postings: {found or 0} collected, {in_scope or 0} in scope, "
        f"{years or 0} excluded only for years of experience.{note}"
    )


def run_report(conn, run_id):
    columns = ["company", "title", "location", "seniority", "years_required", "posted_date", "url"]
    new_rows = [list(row) for row in conn.execute(
        f"""SELECT {', '.join(columns)} FROM postings
            WHERE in_scope = 1 AND first_seen_run = ? ORDER BY company, title""", (run_id,))]
    return (
        f"{summary(conn, run_id)}\n\n"
        f"## New in-scope postings\n\n{table(columns, new_rows, limit=None)}\n"
        f"## Checks\n\n{section(conn, 'checks', run_id)}"
    )
