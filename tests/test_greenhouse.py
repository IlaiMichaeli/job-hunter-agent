"""The Greenhouse extractor against a mocked HTTP session. No network."""
from functools import partial

import pytest

from extract import greenhouse
from extract.http import FetchError, get_json
from transform import normalize

JOB = {"id": 42, "title": "Junior Data Analyst", "absolute_url": "https://example.com/42",
       "location": {"name": "Tel Aviv"}, "first_published": "2026-01-05T10:00:00-05:00"}


class Response:
    def __init__(self, status, payload=None, headers=None):
        self.status_code, self._payload, self.headers = status, payload, headers or {}

    def json(self):
        return self._payload


class Session:
    def __init__(self, *responses):
        self.responses, self.timeouts = list(responses), []

    def get(self, url, params=None, timeout=None):
        self.timeouts.append(timeout)
        return self.responses.pop(0)


def fetch(session, waits):
    return greenhouse.fetch("example", get=partial(get_json, session=session, sleep=waits.append))


def test_retries_429_and_500_then_returns_jobs():
    session = Session(Response(429, headers={"Retry-After": "7"}), Response(500),
                      Response(200, {"jobs": [JOB]}))
    waits = []
    jobs = fetch(session, waits)
    assert waits == [7, 2]
    assert all(session.timeouts)
    result = normalize("greenhouse", "Example Corp", "Example Corp", jobs[0])
    assert (result.external_id, result.posted_date, result.seniority) == ("42", "2026-01-05", "entry")


def test_404_is_not_retried():
    session = Session(Response(404))
    with pytest.raises(FetchError) as error:
        fetch(session, [])
    assert error.value.error_type == "http_404"
    assert len(session.timeouts) == 1


def test_gives_up_after_four_attempts():
    waits = []
    with pytest.raises(FetchError):
        fetch(Session(*[Response(503) for _ in range(4)]), waits)
    assert waits == [1, 2, 4]


def test_changed_response_shape_is_reported():
    with pytest.raises(FetchError) as error:
        fetch(Session(Response(200, {"openings": []})), [])
    assert error.value.error_type == "api_change"
