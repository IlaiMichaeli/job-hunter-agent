from load import db
from transform import Posting


def posting(title="Junior Data Analyst"):
    return Posting("Example Corp", title, "Tel Aviv", "entry",
                   "https://example.com/1", "2026-01-01", "1", "Example Corp")


def test_repeat_posting_updates_last_seen_run_only():
    conn = db.connect(":memory:")
    source = db.source_id(conn, "Example Corp", "greenhouse", "example")

    first = db.start_run(conn)
    db.upsert_postings(conn, first, source, [(posting(), True)])
    second = db.start_run(conn)
    db.upsert_postings(conn, second, source, [(posting("Junior BI Analyst"), True)])

    rows = conn.execute("SELECT * FROM postings").fetchall()
    assert len(rows) == 1
    assert (rows[0]["first_seen_run"], rows[0]["last_seen_run"]) == (first, second)
    assert rows[0]["title"] == "Junior BI Analyst"


def test_same_external_id_in_two_sources_is_two_postings():
    conn = db.connect(":memory:")
    run = db.start_run(conn)
    for board in ("one", "two"):
        source = db.source_id(conn, board, "greenhouse", board)
        db.upsert_postings(conn, run, source, [(posting(), True)])
    assert conn.execute("SELECT COUNT(*) FROM postings").fetchone()[0] == 2
