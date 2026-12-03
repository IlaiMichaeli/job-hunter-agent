"""A bad source is recorded, not fatal, and the checks see it."""
from load import db
from pipeline import report, runner
from transform import Filters

FILTERS = Filters({"accept_seniority": ["entry"], "roles": {"data": ["data"]},
                   "locations": ["tel aviv"]})


class Fake:
    def __init__(self, result):
        self.result = result

    def fetch(self, board_id, region=None):
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


def job(number):
    return {"id": number, "title": f"Junior Data Analyst {number}",
            "absolute_url": f"https://example.com/{number}", "location": {"name": "Tel Aviv"}}


def test_failure_is_recorded_and_drop_is_flagged():
    conn = db.connect(":memory:")
    good = {"name": "Good", "ats": "greenhouse", "board_id": "good"}
    bad = {"name": "Bad", "ats": "lever", "board_id": "bad"}
    for count in (10, 3):
        run_id = db.start_run(conn)
        extractors = {"greenhouse": Fake([job(n) for n in range(count)]),
                      "lever": Fake(RuntimeError("boom"))}
        for source in (bad, good):
            runner.run_source(conn, run_id, source, FILTERS, extractors)

    text = report.run_report(conn, run_id)
    assert "04_found_count_drop (1 rows)" in text
    assert "05_failed_sources (1 rows)" in text
    assert "06_change_vs_previous_run" in report.section(conn, "analysis", run_id)


def test_job_space_records_use_the_same_load_step():
    conn = db.connect(":memory:")
    run_id = db.start_run(conn)
    source = db.source_id(conn, "Job Space", "jobspace", "mcp")
    record = {"id": 7, "title": "Data Analyst", "company": "Example Corp", "seniority": "junior",
              "location_raw": "Tel Aviv", "url": "https://example.com/7",
              "posted_at": "2026-01-02T00:00:00+00:00"}
    for _ in range(2):
        assert runner.load_jobs(conn, run_id, source, "jobspace", "Job Space",
                                [record], FILTERS) == (1, 1)
    row = conn.execute("SELECT company, seniority, posted_date FROM postings").fetchall()
    assert [tuple(r) for r in row] == [("Example Corp", "entry", "2026-01-02")]
