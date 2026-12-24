"""Tests for the oil and gas sector configuration."""

from typing import get_args

from stitch.ogsi.config import OGSI_SECTOR
from stitch.ogsi.model import OGSISrcKey, SOURCE_PRIORITY


def test_every_source_is_defined_in_priority_order():
    """Fails if a source key is added without a ``SourceDefinition``."""
    assert OGSI_SECTOR.default_priority == SOURCE_PRIORITY
    assert set(OGSI_SECTOR.default_priority) == set(get_args(OGSISrcKey))


def test_only_woodmac_and_ccr_are_licensed():
    """A licensed source must never be marked public by mistake."""
    restricted = {
        source.key: source.visibility
        for source in OGSI_SECTOR.sources
        if source.visibility != "public"
    }
    assert restricted == {"wm": "licensed:wm", "ccr": "licensed:ccr"}
