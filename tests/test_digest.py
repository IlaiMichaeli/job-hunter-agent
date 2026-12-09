"""digest prints only the postings that are new and in scope in the latest run."""
import json

from load import db
from pipeline import runner
from pipeline.__main__ import main
from transform import Filters

FILTERS = Filters({"accept_seniority": ["entry"], "roles": {"data": ["data"]},
                   "locations": ["london"]})


class Fake:
    def __init__(self, jobs):
        self.jobs = jobs

    def fetch(self, board_id, region=None):
        return self.jobs


def job(number, team, city="London"):
    return {"id": number, "title": f"Junior Data Analyst, {team}",
            "absolute_url": f"https://example.com/{number}", "location": {"name": city}}


def test_digest_prints_new_in_scope_postings(tmp_path, capsys):
    path = tmp_path / "jobs.db"
    conn = db.connect(path)
    source = {"name": "Acme", "ats": "greenhouse", "board_id": "acme"}
    for jobs in ([job(1, "Sales")],
                 [job(1, "Sales"), job(2, "Marketing"), job(3, "Finance", city="Paris")]):
        run_id = db.start_run(conn)
        runner.run_source(conn, run_id, source, FILTERS, {"greenhouse": Fake(jobs)})
    conn.commit()
    conn.close()

    assert main(["--db", str(path), "digest"]) == 0
    postings = json.loads(capsys.readouterr().out)
    assert [p["title"] for p in postings] == ["Junior Data Analyst, Marketing"]