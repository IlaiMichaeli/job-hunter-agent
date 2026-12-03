"""Greenhouse Job Board API."""
from .http import get_json, require_list

URL = "https://boards-api.greenhouse.io/v1/boards/{board}/jobs"


def fetch(board_id, region=None, get=get_json):
    data = get(URL.format(board=board_id), params={"content": "true"})  # with descriptions
    return require_list(data.get("jobs") if isinstance(data, dict) else None, "jobs")
