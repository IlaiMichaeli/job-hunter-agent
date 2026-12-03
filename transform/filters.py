"""Decide whether a posting matches the criteria in config/filters.yaml."""
import re

import yaml


def _any_of(patterns):
    return re.compile("|".join(f"(?:{p})" for p in patterns), re.I) if patterns else None


class Filters:
    def __init__(self, config):
        self.seniority = set(config["accept_seniority"])
        self.roles = {family: _any_of(p) for family, p in config["roles"].items()}
        self.exclude = _any_of(config.get("exclude_title"))
        self.locations = _any_of(config["locations"])
        self.years_limit = config.get("exclude_years_from")

    @classmethod
    def from_file(cls, path):
        with open(path, encoding="utf-8") as handle:
            return cls(yaml.safe_load(handle))

    def role_family(self, title):
        if self.exclude and self.exclude.search(title):
            return None
        return next((f for f, rx in self.roles.items() if rx.search(title)), None)

    def exclusion(self, posting):
        """Why a posting is out of scope, or None when it is in scope.

        Years are checked last, so "years" means everything else matched.
        """
        if not self.locations.search(posting.location):
            return "location"
        if not self.role_family(posting.title):
            return "role"
        if posting.seniority not in self.seniority:
            return "seniority"
        years = posting.years_required
        if self.years_limit is not None and years is not None and years >= self.years_limit:
            return "years"
        return None

    def in_scope(self, posting):
        return self.exclusion(posting) is None
