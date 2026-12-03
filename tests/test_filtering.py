from pathlib import Path

import pytest

from transform import Filters, Posting
from transform.normalize import seniority

FILTERS = Filters.from_file(
    Path(__file__).resolve().parent.parent / "config" / "filters.example.yaml")


def posting(title, location):
    return Posting("Example Corp", title, location, seniority(title), "", None, "1", "x")


@pytest.mark.parametrize("title,location", [
    ("Junior Data Analyst", "London, UK"),
    ("Associate Designer", "Berlin"),
    ("Support Engineer Student", "Amsterdam, Netherlands"),
])
def test_in_scope(title, location):
    assert FILTERS.in_scope(posting(title, location))


@pytest.mark.parametrize("title,location", [
    ("Senior Data Analyst", "London"),
    ("Data Analyst II", "London"),
    ("Junior Backend Developer", "London"),
    ("Junior Data Analyst", "Madrid, Spain"),
    ("Junior Sales Analyst", "London"),
])
def test_out_of_scope(title, location):
    assert not FILTERS.in_scope(posting(title, location))


def test_title_beats_ats_level_field():
    assert seniority("Senior Analyst", "entry_level") == "senior"
    assert seniority("Analyst", "entry_level") == "entry"
    assert seniority("Analyst Intern", "mid_senior_level") == "student"
    assert seniority("Analyst", "Internal Contract") != "entry"
