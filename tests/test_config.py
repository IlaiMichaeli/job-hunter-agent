"""The personal config wins when present, otherwise the committed example is used."""
import logging
from pathlib import Path

from pipeline.config import config_path
from transform import Filters

CONFIG = Path(__file__).resolve().parent.parent / "config"


def test_falls_back_to_the_example_and_prefers_the_local_file(tmp_path, caplog):
    (tmp_path / "filters.example.yaml").write_text("a: 1")
    with caplog.at_level(logging.INFO):
        assert config_path(tmp_path, "filters").name == "filters.example.yaml"
        (tmp_path / "filters.yaml").write_text("a: 2")
        assert config_path(tmp_path, "filters").name == "filters.yaml"
    assert "Using config file filters.example.yaml" in caplog.text
    assert "Using config file filters.yaml" in caplog.text


def test_committed_example_loads():
    assert Filters.from_file(CONFIG / "filters.example.yaml").years_limit == 2
