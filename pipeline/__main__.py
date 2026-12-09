"""Command line entry point: python -m pipeline run"""
import argparse
import json
import logging
import os
import sys
from pathlib import Path

import yaml

from load import db
from pipeline import report, runner
from pipeline.config import config_path
from transform import Filters

ROOT = Path(__file__).resolve().parent.parent
TRIAGE_CHECKS = ("05_failed_sources", "04_found_count_drop")


def write_report(conn, run_id):
    path = ROOT / "reports" / f"run-{run_id}.md"
    path.parent.mkdir(exist_ok=True)
    path.write_text(report.run_report(conn, run_id), encoding="utf-8")
    return path


def load_env(path):
    """Read KEY=value lines from .env. Variables already set take priority."""
    if path.exists():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            name, found, value = line.strip().partition("=")
            value = value.strip().strip("\"'")
            if found and value and not name.startswith("#"):
                os.environ.setdefault(name.strip(), value)


def main(argv=None):
    load_env(ROOT / ".env")
    parser = argparse.ArgumentParser(prog="python -m pipeline")
    parser.add_argument("--db", default=os.environ.get("JOB_HUNTER_DB") or str(ROOT / "data" / "jobs.db"))
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("run", help="collect, load, check and report")
    commands.add_parser("analyze", help="print every query in sql/analysis")
    commands.add_parser("triage", help="print the latest run's failing sources as JSON")
    commands.add_parser("digest", help="print the latest run's new in-scope postings as JSON")
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    conn = db.connect(args.db)
    filters = Filters.from_file(config_path(ROOT / "config", "filters"))

    if args.command == "run":
        jobspace_config = yaml.safe_load(
            config_path(ROOT / "config", "jobspace").read_text("utf-8"))
        run_id = runner.run(conn, runner.load_sources(ROOT / "config" / "companies.yaml"), filters,
                            jobspace_config, os.environ.get("JOBSPACE_API_KEY"))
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
    elif args.command == "digest":
        rows = conn.execute(
            "SELECT posting_id, company, title, location, url FROM postings "
            "WHERE in_scope = 1 AND first_seen_run = ?", (run_id,)).fetchall()
        print(json.dumps([dict(row) for row in rows], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
