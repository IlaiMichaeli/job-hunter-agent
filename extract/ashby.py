"""Ashby public job posting API."""
from .http import get_json, require_list

URL = "https://api.ashbyhq.com/posting-api/job-board/{board}"


def fetch(board_id, region=None, get=get_json):
    data = get(URL.format(board=board_id))
    jobs = require_list(data.get("jobs") if isinstance(data, dict) else None, "jobs")
    return [job for job in jobs if job.get("isListed", True)]
