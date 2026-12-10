"""Fixtures for stitch-ogsi tests.

Each fixture constructs a realistic domain object, doubling as
documentation for how the models are intended to be used.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime

import pytest

from stitch.ogsi.model import (
    FacilitySource,
    GHGRPSource,
    LMOPSource,
    SourceRecord,
)


@pytest.fixture
def ghgrp_source() -> GHGRPSource:
    """A GHGRP source record for an active sanitary landfill."""
    return GHGRPSource(
        id=42,
        name="Port Kellyview Sanitary Landfill",
        country="USA",
        source_record=SourceRecord(
            observed_at=datetime(2026, 1, 1, tzinfo=UTC),
            producer="test",
            payload={"kind": "fixture"},
        ),
        latitude=31.95,
        longitude=-102.07,
        waste_depth="<=5m",
        facility_type="Sanitary Landfill",
        opening_year=1986,
        year=1990,
        facility_status="Active",
        owner="Port Kellyview County",
        operator="Acme Waste Services",
    )


@pytest.fixture
def lmop_source() -> LMOPSource:
    """An LMOP source record with minimal fields populated."""
    return LMOPSource(
        id=99,
        name="Lake Jessica Landfill",
        country="USA",
        source_record=SourceRecord(
            observed_at=datetime(2026, 1, 1, tzinfo=UTC),
            producer="test",
            payload={"kind": "fixture"},
        ),
        waste_depth=">5m",
        facility_status="Active",
    )


@pytest.fixture
def og_payload(
    ghgrp_source: GHGRPSource, lmop_source: LMOPSource
) -> Sequence[FacilitySource]:
    return [ghgrp_source, lmop_source]
