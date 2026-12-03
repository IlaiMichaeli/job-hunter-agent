"""Extract, transform and load every configured source."""
import logging
import time

import yaml

from extract import EXTRACTORS
from extract.http import FetchError
from load import db
from transform import normalize

log = logging.getLogger(__name__)

PAUSE_SECONDS = 1  # between boards; api.lever.co asks for this in robots.txt


def load_sources(path):
    with open(path, encoding="utf-8") as handle:
        config = yaml.safe_load(handle)
    return [dict(ats=ats, **company) for ats, companies in config.items() for company in companies]


def load_jobs(conn, run_id, src_id, ats, name, jobs, filters):
    """The one load step, shared by the ATS extractors and the Job Space import."""
    rows, skipped = {}, 0
    for job in jobs:
        posting = normalize(ats, name, name, job)
        if posting is None:
            skipped += 1
            continue
        rows[posting.external_id] = (posting, filters.in_scope(posting))
    if skipped:
        log.warning("%s: skipped %d records with no id or title", name, skipped)
    if jobs and not rows:
        raise FetchError("api_change", "records returned but none had an id and a title")
    db.upsert_postings(conn, run_id, src_id, list(rows.values()))
    in_scope = sum(scope for _, scope in rows.values())
    db.record_stats(conn, run_id, src_id, "ok", len(rows), in_scope)
    return len(rows), in_scope


def run_source(conn, run_id, source, filters, extractors=EXTRACTORS):
    """Never raises for a bad source: the failure is logged and stored."""
    name, ats, board = source["name"], source["ats"], source["board_id"]
    src_id = db.source_id(conn, name, ats, board)
    try:
        jobs = extractors[ats].fetch(board, region=source.get("region"))
        found, in_scope = load_jobs(conn, run_id, src_id, ats, name, jobs, filters)
        log.info("%s: %d found, %d in scope", name, found, in_scope)
    except FetchError as exc:
        log.error("%s failed: %s", name, exc)
        db.record_stats(conn, run_id, src_id, "failed",
                        error_type=exc.error_type, error_detail=exc.detail)
    except Exception as exc:  # one broken source must not stop the run
        log.exception("%s failed unexpectedly", name)
        db.record_stats(conn, run_id, src_id, "failed",
                        error_type=type(exc).__name__, error_detail=str(exc)[:300])


def run(conn, sources, filters, sleep=time.sleep):
    run_id = db.start_run(conn)
    for source in sources:
        run_source(conn, run_id, source, filters)
        sleep(PAUSE_SECONDS)
    db.finish_run(conn, run_id)
    return run_id
