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

    @classmethod
    def from_file(cls, path):
        with open(path, encoding="utf-8") as handle:
            return cls(yaml.safe_load(handle))

    def role_family(self, title):
        if self.exclude and self.exclude.search(title):
            return None
        return next((f for f, rx in self.roles.items() if rx.search(title)), None)

    def in_scope(self, posting):
        return bool(
            posting.seniority in self.seniority
            and self.role_family(posting.title)
            and self.locations.search(posting.location)
        )
