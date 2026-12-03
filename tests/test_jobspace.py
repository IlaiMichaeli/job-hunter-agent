"""Job Space is optional. Mocked: no network and no real key."""
import json
import logging

import pytest

from extract import jobspace
from extract.http import FetchError
from load import db
from pipeline import report, runner
from transform import Filters

FILTERS = Filters({"accept_seniority": ["entry", "unspecified"], "roles": {"data": ["data"]},
                   "locations": ["tel aviv"], "exclude_years_from": 2})
CONFIG = {"url": "https://example.com/mcp", "searches": [{"query": "data"}]}
RECORD = {"id": 7, "title": "Data Analyst", "company": "Example Corp", "seniority": "junior",
          "location_raw": "Tel Aviv", "url": "https://example.com/7",
          "posted_at": "2026-01-02T00:00:00+00:00"}


class FakeClient:
    def __init__(self, description="", error=None):
        self.description, self.error = description, error

    def call(self, tool, **arguments):
        if self.error:
            raise self.error
        if tool == "get_job":
            return {"description_untrusted": self.description}
        return {"total": 1, "jobs": [dict(RECORD)]}


def start():
    conn = db.connect(":memory:")
    return conn, db.start_run(conn)


@pytest.mark.parametrize("key", [None, "", "   "])
def test_missing_key_skips_job_space_and_the_run_succeeds(key, caplog):
    conn = db.connect(":memory:")
    with caplog.at_level(logging.INFO):
        run_id = runner.run(conn, [], FILTERS, CONFIG, key, sleep=lambda seconds: None)
    assert "Job Space skipped" in caplog.text
    assert conn.execute("SELECT finished_at FROM runs").fetchone()[0]
    assert conn.execute("SELECT COUNT(*) FROM run_source_stats").fetchone()[0] == 0
    assert run_id == 1


def test_loads_through_the_same_step_and_reads_descriptions():
    conn, run_id = start()
    runner.run_jobspace(conn, run_id, CONFIG, "fake", FILTERS, FakeClient("3+ years"))
    row = conn.execute("SELECT company, years_required, in_scope FROM postings").fetchone()
    assert tuple(row) == ("Example Corp", 3, 0)
    assert "1 excluded only for years" in report.summary(conn, run_id)


@pytest.mark.parametrize("error", [FetchError("http_401", "https://example.com/mcp"),
                                   ValueError("Bearer not-a-real-key")])
def test_failure_is_recorded_without_leaking_the_key(error, caplog):
    conn, run_id = start()
    runner.run_jobspace(conn, run_id, CONFIG, "not-a-real-key", FILTERS, FakeClient(error=error))
    row = conn.execute("SELECT status, error_detail FROM run_source_stats").fetchone()
    assert row["status"] == "failed"
    assert "not-a-real-key" not in f"{row['error_detail']} {caplog.text}"


class Response:
    def __init__(self, body=None, headers=None, status=200):
        self.status_code, self.headers = status, headers or {}
        self.content = (body or "").encode("utf-8")

    def json(self):
        return json.loads(self.content)


def test_client_speaks_mcp_over_an_event_stream():
    result = {"content": [{"type": "text", "text": json.dumps({"total": 0, "jobs": []})}]}
    stream = "event: message\ndata: " + json.dumps({"jsonrpc": "2.0", "id": 2, "result": result})
    replies = [
        Response(json.dumps({"jsonrpc": "2.0", "id": 1, "result": {}}),
                 {"Mcp-Session-Id": "abc"}),
        Response(status=202),
        Response(stream, {"Content-Type": "text/event-stream"}),
    ]
    sent = []

    class Session:
        def post(self, url, json=None, headers=None, timeout=None):
            sent.append((json["method"], headers.get("Mcp-Session-Id"), timeout))
            return replies.pop(0)

    client = jobspace.Client("https://example.com/mcp", "fake", Session())
    assert jobspace.search(client, CONFIG["searches"]) == []
    assert [method for method, _, _ in sent] == [
        "initialize", "notifications/initialized", "tools/call"]
    assert sent[-1][1] == "abc" and all(timeout for _, _, timeout in sent)
