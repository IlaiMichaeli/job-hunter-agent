"""Spot broken posting URLs and rebuild them from the ATS's own job board."""
import re

PLACEHOLDER = re.compile(r"/:[A-Za-z_]+|\{|\}|%7[BbDd]")

BOARDS = {
    # The embed page stays on Greenhouse. /{board}/jobs/{job} can redirect to the company
    # site, which is where the broken link came from (seen with Wiz).
    "greenhouse": "https://job-boards.greenhouse.io/embed/job_app?for={board}&token={job}",
    "lever": "https://jobs.lever.co/{board}/{job}",
    "ashby": "https://jobs.ashbyhq.com/{board}/{job}",
}


def is_broken(url):
    return (not url or " " in url or not re.match(r"https?://.", url)
            or bool(PLACEHOLDER.search(url)))


def board_url(ats, board_id, job_id, region=None):
    """None when there is no board to build from (for example Job Space)."""
    if ats not in BOARDS or not board_id or not job_id:
        return None
    url = BOARDS[ats].format(board=board_id, job=job_id)
    return url.replace("jobs.lever.co", "jobs.eu.lever.co") if region == "eu" else url
