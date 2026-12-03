"""One test group per filtering rule, plus broken URL handling."""
from pathlib import Path

import pytest

from load import db
from pipeline import report
from transform import Filters, Posting, normalize
from transform.experience import years_required
from transform.urls import board_url, is_broken
from transform.normalize import seniority

FILTERS = Filters.from_file(Path(__file__).resolve().parent.parent / "config" / "filters.yaml")


def posting(title, years=None):
    return Posting("Example Corp", title, "Tel Aviv", seniority(title), "", None, "1", "x", years)


def test_title_without_a_level_is_accepted():
    assert FILTERS.exclusion(posting("Data Analyst")) is None


@pytest.mark.parametrize("title", [
    "Senior Data Analyst", "Sr. Product Manager", "Lead Business Analyst",
    "Principal Product Manager", "Staff Data Analyst", "Head of Product Operations",
    "Director, Project Management", "Experienced Technical Project Manager",
    "Data Analyst II", "Product Analyst III", "Business Analyst 2", "Senior PMO Student",
])
def test_senior_titles_are_excluded(title):
    assert FILTERS.exclusion(posting(title)) == "seniority"


@pytest.mark.parametrize("title", [
    "Hardware Project Manager", "Board Design Project Manager",
    "Mechanical Program Manager", "Manufacturing Operations Analyst",
])
def test_hardware_and_manufacturing_roles_are_excluded(title):
    assert FILTERS.exclusion(posting(title)) == "role"


@pytest.mark.parametrize("text,years", [
    ("3+ years in product management", 3),
    ("At least 2 years as a data analyst", 2),
    ("Minimum of 4 years of experience", 4),
    ("2-4 years of experience with SQL", 2),
    ("0-1 years of experience", 0),
    ("1+ year of SQL. 3+ years of project management", 3),
    ("Two years of experience required", 2),
    ("&lt;ul&gt;&lt;li&gt;5+ years in BI&lt;/li&gt;&lt;/ul&gt;", 5),
    ("לפחות 3 שנות ניסיון בתפקיד", 3),
    ("שנתיים ניסיון כאנליסט", 2),
    ("No experience needed", None),
    ("We have 20 years of experience in the market", None),
    ("For the past 10 years we built tools", None),
    ("Student with at least 2 years left in your degree", None),
    ("3+ years of Python - an advantage", None),
    ("Requirements:\nSQL\nNice to have:\n5 years of experience in finance", None),
])
def test_years_required(text, years):
    assert years_required(text) == years


def test_two_or_more_years_excludes_and_one_year_does_not():
    assert FILTERS.exclusion(posting("Data Analyst", 1)) is None
    assert FILTERS.exclusion(posting("Data Analyst", 2)) == "years"


@pytest.mark.parametrize("ats,job", [
    ("greenhouse", {"id": 1, "title": "Analyst", "content": "&lt;p&gt;3+ years&lt;/p&gt;"}),
    ("lever", {"id": 1, "text": "Analyst",
               "lists": [{"text": "Requirements", "content": "<li>3+ years</li>"}]}),
    ("ashby", {"id": 1, "title": "Analyst", "descriptionPlain": "3+ years"}),
])
def test_descriptions_are_read_from_each_ats(ats, job):
    assert normalize(ats, "Example Corp", "x", job).years_required == 3


@pytest.mark.parametrize("url", [
    "", "https://example.com/careers/job/1/:title?gh_jid=1",
    "https://example.com/jobs/{id}", "https://example.com/jobs/%7Bid%7D", "example.com/1",
])
def test_broken_urls_are_detected(url):
    assert is_broken(url)


def test_good_url_with_port_is_not_broken():
    assert not is_broken("https://example.com:443/jobs/1?x=a:b")


def test_placeholder_url_falls_back_to_the_job_board():
    broken = "https://example.com/careers/job/42/:title?gh_jid=42"
    result = normalize("greenhouse", "Example Corp", "x",
                       {"id": 42, "title": "Analyst", "absolute_url": broken}, board_id="example")
    assert result.url == "https://job-boards.greenhouse.io/embed/job_app?for=example&token=42"
    assert result.source_url == broken
    assert board_url("lever", "example", "9", "eu") == "https://jobs.eu.lever.co/example/9"


def test_bad_url_check_flags_placeholders():
    conn = db.connect(":memory:")
    run = db.start_run(conn)
    source = db.source_id(conn, "Example Corp", "greenhouse", "example")
    urls = ["https://example.com/ok", "https://example.com/:title", "https://example.com/{id}"]
    db.upsert_postings(conn, run, source, [
        (Posting("Example Corp", "Analyst", "Tel Aviv", "entry", url, None, str(n), "x"), False)
        for n, url in enumerate(urls)])
    _, rows = report.query(conn, report.SQL_DIR / "checks" / "02_bad_url.sql", run)
    assert [row[1] for row in rows] == ["1", "2"]
