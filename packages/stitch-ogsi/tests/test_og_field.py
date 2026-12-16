"""Smoke tests for stitch-ogsi compositional patterns.

These tests verify that the domain-specific models compose correctly
on top of the `stitch.core.models` generics.  They also serve as usage examples.
"""

from __future__ import annotations
from collections.abc import Sequence
from datetime import UTC, datetime

import pytest
from pydantic import TypeAdapter, ValidationError

from stitch.ogsi.model import (
    FacilityDetailView,
    FacilityResource,
    FacilitySource,
    GHGRPSource,
    LLMSource,
    LMOPSource,
    OSMSource,
    SourceRecord,
    WasteAtlasSource,
)
from stitch.ogsi.model.og_field import WasteFacilityBase


# ---------------------------------------------------------------------------
# Discriminated union
# ---------------------------------------------------------------------------

_source_adapter = TypeAdapter(FacilitySource)


class TestFacilitySourceDiscriminator:
    """FacilitySource routes JSON to the correct Source subclass."""

    @pytest.mark.parametrize(
        ("key", "cls"),
        [
            ("osm", OSMSource),
            ("lmop", LMOPSource),
            ("waste_atlas", WasteAtlasSource),
            ("ghgrp", GHGRPSource),
            ("llm", LLMSource),
        ],
    )
    def test_source_from_json(self, key, cls):
        obj = _source_adapter.validate_json(
            '{"source": "%s", "name": "Test Facility", "country": "USA", '
            '"source_record": {"observed_at": "2026-01-01T00:00:00Z", '
            '"producer": "test", "payload": {"kind": "fixture"}}}' % key
        )
        assert isinstance(obj, cls)
        assert obj.source == key
        assert obj.name == "Test Facility"

    def test_invalid_source_key_rejected(self):
        with pytest.raises(ValidationError):
            _source_adapter.validate_json(
                '{"source": "unknown", "name": "X", "country": "USA"}'
            )

    def test_source_record_round_trips_on_source_variants(self):
        obj = _source_adapter.validate_python(
            {
                "source": "osm",
                "name": "Test Facility",
                "country": "USA",
                "source_record": {
                    "observed_at": "2026-01-01T00:00:00Z",
                    "producer": "stitch-seed/0.1.0",
                    "payload": {
                        "kind": "seed_faker",
                        "source": {"name": "Test Facility"},
                    },
                },
            }
        )
        assert isinstance(obj, OSMSource)
        assert obj.source_record == SourceRecord(
            observed_at=datetime(2026, 1, 1, tzinfo=UTC),
            producer="stitch-seed/0.1.0",
            payload={"kind": "seed_faker", "source": {"name": "Test Facility"}},
        )


# ---------------------------------------------------------------------------
# Resource (multiple-inheritance mixin)
# ---------------------------------------------------------------------------


class TestFacilityResource:
    """FacilityResource combines WasteFacilityBase + Resource fields."""

    def test_has_both_base_class_fields(self, og_payload: Sequence[FacilitySource]):
        resource = FacilityResource(
            id=1,
            source_data=og_payload,
        )
        # Resource fields
        assert resource.id == 1
        assert resource.source_data == og_payload
        assert resource.repointed_to is None
        assert resource.constituents == frozenset()

    def test_self_reference_rejected(self, og_payload: Sequence[FacilitySource]):
        with pytest.raises(ValidationError, match="constituent of itself"):
            FacilityResource(
                id=1,
                source_data=og_payload,
                constituents=[1],
            )


class TestFacilityDetailView:
    def test_source_view_validation_accepts_omitted_source_record(self):
        detail = FacilityDetailView.model_validate(
            {
                "id": 1,
                "data": WasteFacilityBase(name="Alpha", country="USA").model_dump(),
                "provenance": {},
                "source_data": [{"source": "osm", "name": "Alpha", "country": "USA"}],
            }
        )

        assert len(detail.source_data) == 1
        assert detail.source_data[0].source == "osm"
        assert detail.source_data[0].source_record is None


# ---------------------------------------------------------------------------
# Measurement fields
# ---------------------------------------------------------------------------

_MEASUREMENT_FIELDS = (
    "area_square_meters",
    "annual_incoming_waste_metric_tonnes",
    "waste_in_place_metric_tonnes",
    "ch4_emissions_metric_tonnes",
)


class TestMeasurementFields:
    """Areas, tonnages and emissions accept zero and up, never negatives."""

    @pytest.mark.parametrize("field", _MEASUREMENT_FIELDS)
    def test_accepts_zero(self, field: str) -> None:
        facility = WasteFacilityBase(name="Demo", country="USA", **{field: 0})
        assert getattr(facility, field) == 0

    @pytest.mark.parametrize("field", _MEASUREMENT_FIELDS)
    def test_rejects_negative(self, field: str) -> None:
        with pytest.raises(ValidationError, match="greater than or equal to 0"):
            WasteFacilityBase(name="Demo", country="USA", **{field: -1.5})


class TestGasCollectionEfficiency:
    """Collection efficiency is a 0-1 ratio, not a 0-100 percentage."""

    @pytest.mark.parametrize("value", [0, 0.75, 1])
    def test_accepts_ratio(self, value: float) -> None:
        facility = WasteFacilityBase(
            name="Demo", country="USA", gccs_collection_efficiency=value
        )
        assert facility.gccs_collection_efficiency == value

    @pytest.mark.parametrize("value", [-0.1, 1.1, 75])
    def test_rejects_out_of_range(self, value: float) -> None:
        with pytest.raises(ValidationError):
            WasteFacilityBase(
                name="Demo", country="USA", gccs_collection_efficiency=value
            )
