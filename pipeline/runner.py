"""Extract, transform and load every configured source."""
import logging
import time

import yaml

from extract import EXTRACTORS, jobspace
from extract.http import FetchError
from load import db
from transform import normalize

log = logging.getLogger(__name__)

PAUSE_SECONDS = 1  # between boards; api.lever.co asks for this in robots.txt


def load_sources(path):
    with open(path, encoding="utf-8") as handle:
        config = yaml.safe_load(handle)
    return [dict(ats=ats, **company) for ats, companies in config.items() for company in companies]


def load_jobs(conn, run_id, src_id, ats, name, jobs, filters, board_id=None, region=None):
    """The one load step, shared by the ATS extractors and the Job Space import."""
    rows, skipped, years_excluded = {}, 0, set()
    for job in jobs:
        posting = normalize(ats, name, name, job, board_id, region)
        if posting is None:
            skipped += 1
            continue
        reason = filters.exclusion(posting)
        if reason == "years":
            years_excluded.add(posting.external_id)
        rows[posting.external_id] = (posting, reason is None)
    if skipped:
        log.warning("%s: skipped %d records with no id or title", name, skipped)
    if jobs and not rows:
        raise FetchError("api_change", "records returned but none had an id and a title")
    db.upsert_postings(conn, run_id, src_id, list(rows.values()))
    in_scope = sum(scope for _, scope in rows.values())
    replaced = sum(bool(posting.source_url) for posting, _ in rows.values())
    if replaced:
        log.warning("%s: replaced %d broken URLs with job board URLs", name, replaced)
    db.record_stats(conn, run_id, src_id, "ok", len(rows), in_scope,
                    years_excluded=len(years_excluded))
    return len(rows), in_scope


def run_source(conn, run_id, source, filters, extractors=EXTRACTORS):
    """Never raises for a bad source: the failure is logged and stored."""
    name, ats, board = source["name"], source["ats"], source["board_id"]
    src_id = db.source_id(conn, name, ats, board)
    try:
        jobs = extractors[ats].fetch(board, region=source.get("region"))
        found, in_scope = load_jobs(conn, run_id, src_id, ats, name, jobs, filters,
                                    board, source.get("region"))
        log.info("%s: %d found, %d in scope", name, found, in_scope)
    except FetchError as exc:
        log.error("%s failed: %s", name, exc)
        db.record_stats(conn, run_id, src_id, "failed",
                        error_type=exc.error_type, error_detail=exc.detail)
    except Exception as exc:  # one broken source must not stop the run
        log.exception("%s failed unexpectedly", name)
        db.record_stats(conn, run_id, src_id, "failed",
                        error_type=type(exc).__name__, error_detail=str(exc)[:300])


def run_jobspace(conn, run_id, config, api_key, filters, client=None):
    """Optional source: skipped without a key. Never raises."""
    api_key = (api_key or "").strip()
    if not api_key:
        log.info("Job Space skipped: JOBSPACE_API_KEY is not set")
        return
    src_id = db.source_id(conn, "Job Space", "jobspace", "mcp")
    try:
        client = client or jobspace.Client(config["url"], api_key)
        jobs = jobspace.search(client, config["searches"])
        for job in jobs:  # descriptions, only for jobs that could still be in scope
            posting = normalize("jobspace", "Job Space", "Job Space", job)
            if posting and filters.in_scope(posting):
                job["description_untrusted"] = client.call(
                    "get_job", job_id=job["id"]).get("description_untrusted")
        found, in_scope = load_jobs(conn, run_id, src_id, "jobspace", "Job Space", jobs, filters)
        log.info("Job Space: %d found, %d in scope", found, in_scope)
    except FetchError as exc:
        log.error("Job Space failed: %s", exc)
        db.record_stats(conn, run_id, src_id, "failed",
                        error_type=exc.error_type, error_detail=exc.detail)
    except Exception as exc:  # type only: a message could quote the request headers
        log.error("Job Space failed: %s", type(exc).__name__)
        db.record_stats(conn, run_id, src_id, "failed", error_type=type(exc).__name__)


def run(conn, sources, filters, jobspace_config=None, api_key=None, sleep=time.sleep):
    run_id = db.start_run(conn)
    for source in sources:
        run_source(conn, run_id, source, filters)
        sleep(PAUSE_SECONDS)
    if jobspace_config:
        run_jobspace(conn, run_id, jobspace_config, api_key, filters)
    db.finish_run(conn, run_id)
    return run_id
