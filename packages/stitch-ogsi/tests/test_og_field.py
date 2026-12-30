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
    ALBSource,
    BCSource,
    BOEMSource,
    BRASource,
    OHSource,
    OKSource,
    PASource,
    CCRSource,
    AKSource,
    CASource,
    COSource,
    EIASource,
    FLSource,
    GemSource,
    IRQSource,
    KAZSource,
    KSSource,
    LASource,
    MBSource,
    MEXSource,
    MISource,
    MTSource,
    NATCSource,
    NDSource,
    NGASource,
    NMSource,
    NORSource,
    NYSource,
    OGFieldDetailView,
    OGFieldResource,
    OGFieldSource,
    ONTSource,
    COLSource,
    GBRSource,
    AUSSource,
    ITASource,
    ARGSource,
    EITISource,
    RUSSource,
    AAPGSource,
    CIASource,
    SKSource,
    SourceRecord,
    TXSource,
    USGSSource,
    UTSource,
    WoodMacSource,
    WVSource,
    WYSource,
)
from stitch.ogsi.model import OilGasOperator, OilGasOwner
from stitch.ogsi.model.og_field import OilGasFieldBase


# ---------------------------------------------------------------------------
# Discriminated union
# ---------------------------------------------------------------------------

_source_adapter = TypeAdapter(OGFieldSource)


class TestOGFieldSourceDiscriminator:
    """OGFieldSource routes JSON to the correct Source subclass."""

    def test_gem_source_from_json(self):
        obj = _source_adapter.validate_json(
            '{"source": "gem", "name": "Test Field", "country": "USA", "source_record": {"observed_at": "2026-01-01T00:00:00Z", "producer": "test", "payload": {"kind": "fixture"}}}'
        )
        assert isinstance(obj, GemSource)
        assert obj.source == "gem"
        assert obj.name == "Test Field"

    def test_wm_source_from_json(self):
        obj = _source_adapter.validate_json(
            '{"source": "wm", "name": "Test Field", "country": "NOR", "source_record": {"observed_at": "2026-01-01T00:00:00Z", "producer": "test", "payload": {"kind": "fixture"}}}'
        )
        assert isinstance(obj, WoodMacSource)
        assert obj.source == "wm"

    def test_ccr_source_from_json(self):
        obj = _source_adapter.validate_json(
            '{"source": "ccr", "name": "Test Field", "country": "USA", "source_record": {"observed_at": "2026-01-01T00:00:00Z", "producer": "test", "payload": {"kind": "fixture"}}}'
        )
        assert isinstance(obj, CCRSource)
        assert obj.source == "ccr"
        assert obj.name == "Test Field"

    def test_bc_source_from_json(self):
        obj = _source_adapter.validate_json(
            '{"source": "bc", "name": "Test Field", "country": "CAN", "source_record": {"observed_at": "2026-01-01T00:00:00Z", "producer": "test", "payload": {"kind": "fixture"}}}'
        )
        assert isinstance(obj, BCSource)
        assert obj.source == "bc"
        assert obj.name == "Test Field"

    def test_alb_source_from_json(self):
        obj = _source_adapter.validate_json(
            '{"source": "alb", "name": "Test Field", "country": "CAN", "source_record": {"observed_at": "2026-01-01T00:00:00Z", "producer": "test", "payload": {"kind": "fixture"}}}'
        )
        assert isinstance(obj, ALBSource)
        assert obj.source == "alb"
        assert obj.name == "Test Field"

    def test_nor_source_from_json(self):
        obj = _source_adapter.validate_json(
            '{"source": "nor", "name": "Test Field", "country": "NOR", "source_record": {"observed_at": "2026-01-01T00:00:00Z", "producer": "test", "payload": {"kind": "fixture"}}}'
        )
        assert isinstance(obj, NORSource)
        assert obj.source == "nor"
        assert obj.name == "Test Field"

    @pytest.mark.parametrize(
        ("source", "model"),
        [
            ("tx", TXSource),
            ("la", LASource),
            ("wy", WYSource),
            ("co", COSource),
            ("nd", NDSource),
            ("nm", NMSource),
            ("ca", CASource),
            ("ak", AKSource),
            ("pa", PASource),
            ("oh", OHSource),
            ("ut", UTSource),
            ("ok", OKSource),
            ("wv", WVSource),
            ("mt", MTSource),
            ("natc", NATCSource),
            ("eia", EIASource),
            ("mi", MISource),
            ("ks", KSSource),
            ("ny", NYSource),
            ("fl", FLSource),
        ],
    )
    def test_us_source_from_json(self, source, model):
        obj = _source_adapter.validate_json(
            f'{{"source": "{source}", "name": "Test Field", "country": "USA", "source_record": {{"observed_at": "2026-01-01T00:00:00Z", "producer": "test", "payload": {{"kind": "fixture"}}}}}}'
        )
        assert isinstance(obj, model)
        assert obj.source == source
        assert obj.name == "Test Field"

    def test_bra_source_from_json(self):
        obj = _source_adapter.validate_json(
            '{"source": "bra", "name": "Test Field", "country": "BRA", "source_record": {"observed_at": "2026-01-01T00:00:00Z", "producer": "test", "payload": {"kind": "fixture"}}}'
        )
        assert isinstance(obj, BRASource)
        assert obj.source == "bra"
        assert obj.name == "Test Field"

    @pytest.mark.parametrize(
        ("source", "country", "model"),
        [
            ("irq", "IRQ", IRQSource),
            ("nga", "NGA", NGASource),
            ("col", "COL", COLSource),
            ("gbr", "GBR", GBRSource),
            ("aus", "AUS", AUSSource),
            ("ita", "ITA", ITASource),
            ("arg", "ARG", ARGSource),
            ("eiti", "GAB", EITISource),
            ("rus", "RUS", RUSSource),
            ("aapg", "SAU", AAPGSource),
            ("cia", "ARE", CIASource),
            ("mex", "MEX", MEXSource),
            ("sk", "CAN", SKSource),
            ("kaz", "KAZ", KAZSource),
            ("mb", "CAN", MBSource),
            ("ont", "CAN", ONTSource),
            ("usgs", "IRN", USGSSource),
        ],
    )
    def test_non_us_source_from_json(self, source, country, model):
        obj = _source_adapter.validate_json(
            f'{{"source": "{source}", "name": "Test Field", "country": "{country}", "source_record": {{"observed_at": "2026-01-01T00:00:00Z", "producer": "test", "payload": {{"kind": "fixture"}}}}}}'
        )
        assert isinstance(obj, model)
        assert obj.source == source
        assert obj.name == "Test Field"

    def test_boem_source_from_json(self):
        obj = _source_adapter.validate_json(
            '{"source": "boem", "name": "Test Field", "country": "USA", "source_record": {"observed_at": "2026-01-01T00:00:00Z", "producer": "test", "payload": {"kind": "fixture"}}}'
        )
        assert isinstance(obj, BOEMSource)
        assert obj.source == "boem"
        assert obj.name == "Test Field"

    def test_invalid_source_key_rejected(self):
        with pytest.raises(ValidationError):
            _source_adapter.validate_json(
                '{"source": "unknown", "name": "X", "country": "USA"}'
            )

    def test_source_record_round_trips_on_source_variants(self):
        obj = _source_adapter.validate_python(
            {
                "source": "gem",
                "name": "Test Field",
                "country": "USA",
                "source_record": {
                    "observed_at": "2026-01-01T00:00:00Z",
                    "producer": "stitch-seed/0.1.0",
                    "payload": {"kind": "seed_faker", "source": {"name": "Test Field"}},
                },
            }
        )
        assert isinstance(obj, GemSource)
        assert obj.source_record == SourceRecord(
            observed_at=datetime(2026, 1, 1, tzinfo=UTC),
            producer="stitch-seed/0.1.0",
            payload={"kind": "seed_faker", "source": {"name": "Test Field"}},
        )


# ---------------------------------------------------------------------------
# Ownership
# ---------------------------------------------------------------------------


class TestOwnershipStake:
    """`stake` is optional: providers often name a party without a percentage."""

    @pytest.mark.parametrize("model", [OilGasOwner, OilGasOperator])
    def test_stake_defaults_to_none_when_omitted(self, model):
        party = model(name="Acme Energy")
        assert party.stake is None

    @pytest.mark.parametrize("model", [OilGasOwner, OilGasOperator])
    def test_explicit_null_stake_accepted(self, model):
        party = model.model_validate({"name": "Acme Energy", "stake": None})
        assert party.stake is None

    @pytest.mark.parametrize("model", [OilGasOwner, OilGasOperator])
    def test_stated_stake_is_parsed(self, model):
        party = model(name="Acme Energy", stake=53.14)
        assert party.stake == 53.14

    @pytest.mark.parametrize("model", [OilGasOwner, OilGasOperator])
    def test_out_of_range_stake_still_rejected(self, model):
        with pytest.raises(ValidationError):
            model(name="Acme Energy", stake=150)

    def test_field_round_trips_mixed_stated_and_null_stakes(self):
        field = OilGasFieldBase(
            name="Alpha",
            country="USA",
            owners=[
                OilGasOwner(name="Sval Energi AS", stake=20.0),
                OilGasOwner(name="Petoro AS"),
            ],
            operators=[OilGasOperator(name="Equinor Energy AS")],
        )

        dumped = field.model_dump()
        assert dumped["owners"] == [
            {"name": "Sval Energi AS", "stake": 20.0},
            {"name": "Petoro AS", "stake": None},
        ]
        assert dumped["operators"] == [{"name": "Equinor Energy AS", "stake": None}]
        assert OilGasFieldBase.model_validate(dumped) == field


# ---------------------------------------------------------------------------
# Resource (multiple-inheritance mixin)
# ---------------------------------------------------------------------------


class TestOGFieldResource:
    """OGFieldResource combines OilAndGasFieldBase + Resource fields."""

    def test_has_both_base_class_fields(self, og_payload: Sequence[OGFieldSource]):
        resource = OGFieldResource(
            id=1,
            source_data=og_payload,
        )
        # Resource fields
        assert resource.id == 1
        assert resource.source_data == og_payload
        assert resource.repointed_to is None
        assert resource.constituents == frozenset()

    def test_self_reference_rejected(self, og_payload: Sequence[OGFieldSource]):
        with pytest.raises(ValidationError, match="constituent of itself"):
            OGFieldResource(
                id=1,
                source_data=og_payload,
                constituents=[1],
            )


class TestOGFieldDetailView:
    def test_source_view_validation_accepts_omitted_source_record(self):
        detail = OGFieldDetailView.model_validate(
            {
                "id": 1,
                "data": OilGasFieldBase(name="Alpha", country="USA").model_dump(),
                "provenance": {},
                "source_data": [{"source": "gem", "name": "Alpha", "country": "USA"}],
            }
        )

        assert len(detail.source_data) == 1
        assert detail.source_data[0].source == "gem"
        assert detail.source_data[0].source_record is None
