"""One extractor module per ATS. Each exposes fetch(board_id, region=None, get=get_json)."""
from . import ashby, greenhouse, lever, smartrecruiters

EXTRACTORS = {
    "greenhouse": greenhouse,
    "lever": lever,
    "ashby": ashby,
    "smartrecruiters": smartrecruiters,
}
