"""Optional source: the Job Space MCP server, called over MCP's streamable HTTP transport."""
import json

import requests

from .http import FetchError, require_list, with_retry

PAGE_SIZE = 50
MAX_PAGES = 20


class Client:
    def __init__(self, url, api_key, session=None):
        self.url = url
        self.session = session or requests.Session()
        self.headers = {"Authorization": f"Bearer {api_key}",
                        "Accept": "application/json, text/event-stream"}
        self.next_id = 0
        self.ready = False

    def _post(self, method, params=None, expect_reply=True):
        message = {"jsonrpc": "2.0", "method": method, "params": params or {}}
        if expect_reply:
            self.next_id += 1
            message["id"] = self.next_id
        response = with_retry(
            lambda: self.session.post(self.url, json=message, headers=self.headers, timeout=30),
            self.url, ok=(200, 202))
        session_id = response.headers.get("Mcp-Session-Id")
        if session_id:
            self.headers["Mcp-Session-Id"] = session_id
        if not expect_reply:
            return None
        reply = _parse(response, message["id"])
        if "error" in reply:
            raise FetchError("mcp_error", str(reply["error"].get("message"))[:200])
        return reply["result"]

    def call(self, tool, **arguments):
        if not self.ready:
            self._post("initialize", {"protocolVersion": "2025-03-26", "capabilities": {},
                                      "clientInfo": {"name": "job-pipeline", "version": "1.0"}})
            self._post("notifications/initialized", expect_reply=False)
            self.ready = True
        result = self._post("tools/call", {"name": tool, "arguments": arguments})
        text = "".join(part.get("text", "") for part in result.get("content", []))
        if result.get("isError"):
            raise FetchError("mcp_tool_error", f"{tool}: {text[:200]}")
        try:
            return json.loads(text)
        except ValueError:
            raise FetchError("api_change", f"{tool} did not return JSON")


def _parse(response, message_id):
    """A reply is either plain JSON or a server-sent event stream."""
    try:
        if "text/event-stream" not in response.headers.get("Content-Type", ""):
            return response.json()
        for line in response.content.decode("utf-8").splitlines():
            if line.startswith("data:"):
                data = json.loads(line[5:])
                if data.get("id") == message_id:
                    return data
    except ValueError:
        pass
    raise FetchError("api_change", "unreadable MCP reply")


def search(client, searches):
    """Run every search to the last page. Returns records once each, keyed by id."""
    jobs = {}
    for arguments in searches:
        for page in range(MAX_PAGES):
            data = client.call("search_jobs", limit=PAGE_SIZE, offset=page * PAGE_SIZE, **arguments)
            batch = require_list(data.get("jobs") if isinstance(data, dict) else None, "jobs")
            jobs.update((job.get("id"), job) for job in batch)
            if not batch or (page + 1) * PAGE_SIZE >= data.get("total", 0):
                break
    return list(jobs.values())
