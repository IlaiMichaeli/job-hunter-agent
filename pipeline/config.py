"""Personal config files stay local. Each one has a committed .example fallback."""
import logging
from pathlib import Path

log = logging.getLogger(__name__)


def config_path(folder, name):
    """folder/name.yaml if it exists, otherwise folder/name.example.yaml."""
    local = Path(folder) / f"{name}.yaml"
    path = local if local.exists() else Path(folder) / f"{name}.example.yaml"
    log.info("Using config file %s", path.name)
    return path
