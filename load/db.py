"""All SQLite writes."""
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = Path(__file__).with_name("schema.sql")

# Columns added after the first version. Existing databases get them on connect.
ADDED_COLUMNS = {
    "postings": {"years_required": "REAL", "source_url": "TEXT"},
    "run_source_stats": {"years_excluded": "INTEGER NOT NULL DEFAULT 0"},
}


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect(path):
    if str(path) != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA.read_text(encoding="utf-8"))
    migrate(conn)
    return conn


def migrate(conn):
    for table, columns in ADDED_COLUMNS.items():
        existing = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}
        for name, kind in columns.items():
            if name not in existing:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {kind}")


def start_run(conn):
    with conn:
        return conn.execute("INSERT INTO runs (started_at) VALUES (?)", (now(),)).lastrowid


def finish_run(conn, run_id):
    with conn:
        conn.execute("UPDATE runs SET finished_at = ? WHERE run_id = ?", (now(), run_id))


def latest_run(conn):
    return conn.execute("SELECT MAX(run_id) FROM runs").fetchone()[0]


def source_id(conn, name, ats, board_id):
    with conn:
        conn.execute(
            """INSERT INTO sources (name, ats, board_id) VALUES (?, ?, ?)
               ON CONFLICT (ats, board_id) DO UPDATE SET name = excluded.name""",
            (name, ats, board_id),
        )
    return conn.execute(
        "SELECT source_id FROM sources WHERE ats = ? AND board_id = ?", (ats, board_id)
    ).fetchone()[0]


def upsert_postings(conn, run_id, src_id, rows):
    """rows is a list of (Posting, in_scope). first_seen_run is never overwritten."""
    with conn:
        conn.executemany(
            """INSERT INTO postings (source_id, external_id, company, title, location, seniority,
                                     url, posted_date, years_required, source_url,
                                     first_seen_run, last_seen_run, in_scope)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT (source_id, external_id) DO UPDATE SET
                   company = excluded.company, title = excluded.title,
                   location = excluded.location, seniority = excluded.seniority,
                   url = excluded.url, posted_date = excluded.posted_date,
                   years_required = excluded.years_required, source_url = excluded.source_url,
                   last_seen_run = excluded.last_seen_run, in_scope = excluded.in_scope""",
            [
                (src_id, p.external_id, p.company, p.title, p.location, p.seniority,
                 p.url, p.posted_date, p.years_required, p.source_url,
                 run_id, run_id, int(scope))
                for p, scope in rows
            ],
        )


def record_stats(conn, run_id, src_id, status, found=0, in_scope_count=0,
                 error_type=None, error_detail=None, years_excluded=0):
    with conn:
        conn.execute(
            """INSERT OR REPLACE INTO run_source_stats
               (run_id, source_id, status, found, in_scope_count, years_excluded,
                error_type, error_detail)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (run_id, src_id, status, found, in_scope_count, years_excluded,
             error_type, error_detail),
        )
