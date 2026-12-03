"""Lever Postings API. Some companies live on the EU host."""
from .http import get_json, require_list

HOSTS = {None: "api.lever.co", "eu": "api.eu.lever.co"}


def fetch(board_id, region=None, get=get_json):
    url = f"https://{HOSTS[region]}/v0/postings/{board_id}"
    return require_list(get(url, params={"mode": "json"}), "root")
