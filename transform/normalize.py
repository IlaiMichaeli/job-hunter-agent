"""Turn each ATS's raw job dict into one Posting schema."""
import re
from dataclasses import dataclass
from datetime import datetime, timezone


@dataclass
class Posting:
    company: str
    title: str
    location: str
    seniority: str
    url: str
    posted_date: str  # YYYY-MM-DD, or None when the source gives no date
    external_id: str
    source: str


STUDENT = re.compile(r"\b(student|intern|internship)\b|סטודנט|מתמחה", re.I)
SENIOR = re.compile(r"\b(senior|sr|lead|principal|staff|head|director|vp|chief)\b|בכיר", re.I)
ENTRY = re.compile(r"\b(junior|jr|entry[\s-]level|graduate|associate|trainee)\b|ג'וניור|זוטר|מתחיל", re.I)


def seniority(title, level_hint=""):
    """The title wins. The ATS level field is only used when the title says nothing."""
    if STUDENT.search(title):
        return "student"
    if SENIOR.search(title):
        return "senior"
    if ENTRY.search(title):
        return "entry"
    hint = (level_hint or "").lower().replace(" ", "_")
    if hint.startswith("intern"):
        return "student"
    if hint in ("entry_level", "junior"):
        return "entry"
    return "unspecified"


def iso_date(value):
    """Accept an ISO string or epoch milliseconds."""
    if not value:
        return None
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value / 1000, timezone.utc).date().isoformat()
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).date().isoformat()
    except ValueError:
        return None


def _join(*parts):
    seen = []
    for part in parts:
        if part and part not in seen:
            seen.append(part)
    return "; ".join(seen)


def _greenhouse(job):
    return dict(
        external_id=job.get("id"), title=job.get("title"), url=job.get("absolute_url"),
        location=(job.get("location") or {}).get("name"),
        posted_date=iso_date(job.get("first_published")),  # updated_at is not a posting date
        level="",
    )


def _lever(job):
    categories = job.get("categories") or {}
    return dict(
        external_id=job.get("id"), title=job.get("text"), url=job.get("hostedUrl"),
        location=_join(categories.get("location"), *(categories.get("allLocations") or [])),
        posted_date=iso_date(job.get("createdAt")),
        level=categories.get("commitment"),
    )


def _ashby(job):
    extra = [item.get("location") for item in job.get("secondaryLocations") or []]
    return dict(
        external_id=job.get("id"), title=job.get("title"), url=job.get("jobUrl"),
        location=_join(job.get("location"), *extra),
        posted_date=iso_date(job.get("publishedAt")),
        level=job.get("employmentType"),
    )


def _smartrecruiters(job):
    place = job.get("location") or {}
    board = (job.get("company") or {}).get("identifier")
    job_id = job.get("id")
    return dict(
        external_id=job_id, title=job.get("name"),
        url=f"https://jobs.smartrecruiters.com/{board}/{job_id}" if board and job_id else None,
        location=_join(place.get("city"), place.get("country")),
        posted_date=iso_date(job.get("releasedDate")),
        level=(job.get("experienceLevel") or {}).get("id"),
    )


def _jobspace(job):
    """A record as returned by the Job Space MCP server's search tools."""
    return dict(
        external_id=job.get("id"), title=job.get("title"), url=job.get("url"),
        location=job.get("location_raw") or job.get("city"),
        posted_date=iso_date(job.get("posted_at")), level=job.get("seniority"),
        company=job.get("company"),
    )


MAPPERS = {
    "greenhouse": _greenhouse,
    "lever": _lever,
    "ashby": _ashby,
    "smartrecruiters": _smartrecruiters,
    "jobspace": _jobspace,
}


def normalize(ats, company, source, job):
    """Return a Posting, or None when there is no id or title to store it under."""
    fields = MAPPERS[ats](job)
    external_id = fields["external_id"]
    title = (fields["title"] or "").strip()
    if not external_id or not title:
        return None
    return Posting(
        company=(fields.get("company") or company).strip(),
        title=title,
        location=(fields["location"] or "").strip(),
        seniority=seniority(title, fields["level"]),
        url=(fields["url"] or "").strip(),
        posted_date=fields["posted_date"],
        external_id=str(external_id),
        source=source,
    )
