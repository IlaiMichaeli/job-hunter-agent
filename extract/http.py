"""HTTP GET with a timeout and retry with exponential backoff on 429 and 5xx."""
import logging
import time

import requests

log = logging.getLogger(__name__)

TIMEOUT_SECONDS = 20
MAX_ATTEMPTS = 4
MAX_WAIT_SECONDS = 60


class FetchError(Exception):
    """A source could not be read. error_type is stored in run_source_stats."""

    def __init__(self, error_type, detail):
        super().__init__(f"{error_type}: {detail}")
        self.error_type = error_type
        self.detail = detail


def _wait_seconds(attempt, response):
    retry_after = response.headers.get("Retry-After", "") if response is not None else ""
    if retry_after.isdigit():
        return min(int(retry_after), MAX_WAIT_SECONDS)
    return min(2 ** (attempt - 1), MAX_WAIT_SECONDS)  # 1, 2, 4 seconds


def with_retry(send, url, ok=(200,), sleep=time.sleep):
    """Call send() until it gives an accepted status, retrying 429, 5xx and network errors."""
    for attempt in range(1, MAX_ATTEMPTS + 1):
        response = None
        try:
            response = send()
        except (requests.Timeout, requests.ConnectionError) as exc:
            error = FetchError(type(exc).__name__, url)
        else:
            code = response.status_code
            if code in ok:
                return response
            error = FetchError(f"http_{code}", url)
            if code != 429 and code < 500:
                raise error  # other 4xx will not fix themselves
        if attempt == MAX_ATTEMPTS:
            raise error
        wait = _wait_seconds(attempt, response)
        log.warning("%s (attempt %d of %d), retrying in %ss", error, attempt, MAX_ATTEMPTS, wait)
        sleep(wait)


def get_json(url, params=None, session=requests, sleep=time.sleep):
    response = with_retry(
        lambda: session.get(url, params=params, timeout=TIMEOUT_SECONDS), url, sleep=sleep)
    try:
        return response.json()
    except ValueError:
        raise FetchError("bad_json", url)


def require_list(value, what):
    """Fail loudly when the response shape changes instead of reporting zero jobs."""
    if not isinstance(value, list):
        raise FetchError("api_change", f"expected a list at {what}")
    return value
