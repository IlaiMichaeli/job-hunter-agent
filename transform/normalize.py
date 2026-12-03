"""Turn each ATS's raw job dict into one Posting schema."""
import re
from dataclasses import dataclass
from datetime import datetime, timezone

from .experience import years_required
from .urls import board_url, is_broken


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
    years_required: float = None  # None when the description states none
    source_url: str = None  # the broken URL, kept only when it was replaced


STUDENT = re.compile(r"\b(student|intern|internship)\b|סטודנט|מתמחה", re.I)
SENIOR = re.compile(
    r"\b(senior|sr|lead|principal|staff|head|director|experienced|vp|chief)\b|בכיר|מנוסה|"
    r"(?-i:\b(?:II|III|IV)\b)|\b(?:level|grade)\s*[2-9]\b|"
    r"\b(?:analyst|manager|engineer|specialist|coordinator|owner|consultant)\s+[2-9]\b", re.I)
ENTRY = re.compile(r"\b(junior|jr|entry[\s-]level|graduate|associate|trainee)\b|ג'וניור|זוטר|מתחיל", re.I)


def seniority(title, level_hint=""):
    """The title wins. The ATS level field is only used when the title says nothing."""
    if SENIOR.search(title):
        return "senior"
    if STUDENT.search(title):
        return "student"
    if ENTRY.search(title):
        return "entry"
    hint = (level_hint or "").lower().replace(" ", "_")
    if hint.startswith("intern"):
        return "student"
    if hint in ("entry_level", "junior"):
        return "entry"
    if hint in ("senior", "lead", "principal", "executive"):
        return "senior"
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
        level="", description=job.get("content"),
    )


def _lever(job):
    categories = job.get("categories") or {}
    parts = [job.get("descriptionPlain")]
    for block in job.get("lists") or []:  # requirement bullets live here
        parts += [block.get("text"), block.get("content")]
    parts.append(job.get("additionalPlain"))
    return dict(
        description="\n".join(part for part in parts if part),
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
        description=job.get("descriptionPlain") or job.get("descriptionHtml"),
    )


def _jobspace(job):
    """A record as returned by the Job Space MCP server's search tools."""
    return dict(
        external_id=job.get("id"), title=job.get("title"), url=job.get("url"),
        location=job.get("location_raw") or job.get("city"),
        posted_date=iso_date(job.get("posted_at")), level=job.get("seniority"),
        company=job.get("company"), description=job.get("description_untrusted"),
    )


MAPPERS = {
    "greenhouse": _greenhouse,
    "lever": _lever,
    "ashby": _ashby,
    "jobspace": _jobspace,
}


def normalize(ats, company, source, job, board_id=None, region=None):
    """Return a Posting, or None when there is no id or title to store it under."""
    fields = MAPPERS[ats](job)
    external_id = fields["external_id"]
    title = (fields["title"] or "").strip()
    if not external_id or not title:
        return None
    url, broken_url = (fields["url"] or "").strip(), None
    if is_broken(url):
        fallback = board_url(ats, board_id, external_id, region)
        if fallback:
            url, broken_url = fallback, url or "(missing)"
    return Posting(
        company=(fields.get("company") or company).strip(),
        title=title,
        location=(fields["location"] or "").strip(),
        seniority=seniority(title, fields["level"]),
        url=url,
        posted_date=fields["posted_date"],
        external_id=str(external_id),
        source=source,
        years_required=years_required(fields.get("description")),
        source_url=broken_url,
    )
