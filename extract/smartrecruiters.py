"""SmartRecruiters Posting API, paginated with limit and offset."""
from .http import get_json, require_list

URL = "https://api.smartrecruiters.com/v1/companies/{board}/postings"
PAGE_SIZE = 100


def fetch(board_id, region=None, get=get_json):
    postings, offset = [], 0
    while True:
        data = get(URL.format(board=board_id), params={"limit": PAGE_SIZE, "offset": offset})
        page = require_list(data.get("content") if isinstance(data, dict) else None, "content")
        postings.extend(page)
        offset += PAGE_SIZE
        if not page or offset >= data.get("totalFound", 0):
            return postings
