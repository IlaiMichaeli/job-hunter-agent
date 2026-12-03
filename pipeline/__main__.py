"""Command line entry point: python -m pipeline run"""
import argparse
import json
import logging
import os
import sys
from pathlib import Path

from extract.http import FetchError
from load import db
from pipeline import report, runner
from transform import Filters

ROOT = Path(__file__).resolve().parent.parent
TRIAGE_CHECKS = ("05_failed_sources", "04_found_count_drop")


def write_report(conn, run_id):
    path = ROOT / "reports" / f"run-{run_id}.md"
    path.parent.mkdir(exist_ok=True)
    path.write_text(report.run_report(conn, run_id), encoding="utf-8")
    return path


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m pipeline")
    parser.add_argument("--db", default=os.environ.get("JOB_HUNTER_DB") or str(ROOT / "data" / "jobs.db"))
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("run", help="collect, load, check and report")
    commands.add_parser("analyze", help="print every query in sql/analysis")
    commands.add_parser("triage", help="print the latest run's failing sources as JSON")
    external = commands.add_parser("load-external", help="load Job Space results into the latest run")
    external.add_argument("file", nargs="?", help="JSON list of job records exactly as Job Space returns them")
    external.add_argument("--failed", metavar="REASON", help="record that Job Space could not be read")
    args = parser.parse_args(argv)
    if args.command == "load-external" and bool(args.file) == bool(args.failed):
        parser.error("load-external needs either a file or --failed REASON")

    sys.stdout.reconfigure(encoding="utf-8")
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    conn = db.connect(args.db)
    filters = Filters.from_file(ROOT / "config" / "filters.yaml")

    if args.command == "run":
        run_id = runner.run(conn, runner.load_sources(ROOT / "config" / "companies.yaml"), filters)
        path = write_report(conn, run_id)
        print(report.summary(conn, run_id))
        print(f"Report: {path}")
        return 0

    run_id = db.latest_run(conn)
    if run_id is None:
        print("No runs yet. Start with: python -m pipeline run")
        return 1

    if args.command == "analyze":
        print(report.section(conn, "analysis", run_id, limit=None))
    elif args.command == "triage":
        failing = []
        for name in TRIAGE_CHECKS:
            columns, rows = report.query(conn, report.SQL_DIR / "checks" / f"{name}.sql", run_id)
            failing += [dict(zip(columns, row), check=name[3:]) for row in rows]
        print(json.dumps({"run_id": run_id, "failing": failing}, indent=2, ensure_ascii=False))
    else:
        return load_external(conn, run_id, filters, args)
    return 0


def load_external(conn, run_id, filters, args):
    """Job Space goes through the same load step as the ATS extractors."""
    src_id = db.source_id(conn, "Job Space", "jobspace", "mcp")
    try:
        if args.failed:
            raise FetchError("mcp_error", args.failed)
        jobs = json.loads(Path(args.file).read_text(encoding="utf-8"))
        found, in_scope = runner.load_jobs(
            conn, run_id, src_id, "jobspace", "Job Space", jobs, filters)
        print(f"Job Space: {found} loaded into run {run_id}, {in_scope} in scope")
        code = 0
    except FetchError as exc:
        db.record_stats(conn, run_id, src_id, "failed",
                        error_type=exc.error_type, error_detail=exc.detail)
        print(f"Job Space recorded as failed: {exc}")
        code = 1
    print(f"Report: {write_report(conn, run_id)}")
    return code


if __name__ == "__main__":
    sys.exit(main())
