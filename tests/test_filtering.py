from pathlib import Path

import pytest

from transform import Filters, Posting
from transform.normalize import seniority

FILTERS = Filters.from_file(Path(__file__).resolve().parent.parent / "config" / "filters.yaml")


def posting(title, location):
    return Posting("Example Corp", title, location, seniority(title), "", None, "1", "x")


@pytest.mark.parametrize("title,location", [
    ("Junior Data Analyst", "Tel Aviv-Yafo, Israel"),
    ("Associate Product Manager", "Petah Tikva"),
    ("PMO Student", "Netanya, Israel"),
    ("Junior Business Analyst", "Bnei Brak, il"),
])
def test_in_scope(title, location):
    assert FILTERS.in_scope(posting(title, location))


@pytest.mark.parametrize("title,location", [
    ("Senior Data Analyst", "Tel Aviv"),
    ("Data Analyst II", "Tel Aviv"),
    ("Junior Backend Developer", "Tel Aviv"),
    ("Junior Data Analyst", "Haifa, Israel"),
    ("Junior Product Marketing Manager", "Tel Aviv"),
])
def test_out_of_scope(title, location):
    assert not FILTERS.in_scope(posting(title, location))


def test_title_beats_ats_level_field():
    assert seniority("Senior Analyst", "entry_level") == "senior"
    assert seniority("Analyst", "entry_level") == "entry"
    assert seniority("Analyst Intern", "mid_senior_level") == "student"
    assert seniority("Analyst", "Internal Contract") != "entry"
