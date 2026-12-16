from __future__ import annotations

import json
from typing import get_args

import pytest

from stitch.llm.errors import ModelOutputError
from stitch.llm.suggestions import (
    build_field_suggestion_input,
    parse_field_suggestion_response,
    sanitize_and_validate_suggested_value,
)
from stitch.ogsi.model import OSMSource, FacilityDetailView, SourceRecord
from stitch.ogsi.model.og_field import WasteFacilityBase
from stitch.ogsi.model.types import FacilityType
from datetime import UTC, datetime


def make_detail_view(**data) -> FacilityDetailView:
    return FacilityDetailView(
        id=42,
        data=WasteFacilityBase(name="Alpha", country="USA", **data),
        provenance={},
        source_data=[
            OSMSource(
                source="osm",
                name="Alpha",
                country="USA",
                source_record=SourceRecord(
                    observed_at=datetime(2026, 1, 1, tzinfo=UTC),
                    producer="test",
                    payload={"kind": "fixture"},
                ),
                **data,
            ),
        ],
    )


def test_parse_field_suggestion_response_parses_value_and_rationale() -> None:
    parsed = parse_field_suggestion_response(
        "VALUE: Acme Waste Services\nRATIONALE: Public sources identify the operator."
    )

    assert parsed.value == "Acme Waste Services"
    assert parsed.rationale == "Public sources identify the operator."


def test_parse_field_suggestion_response_requires_value_and_rationale_lines() -> None:
    with pytest.raises(ModelOutputError):
        parse_field_suggestion_response("VALUE: Acme Waste Services")


def test_parse_field_suggestion_response_rejects_extra_non_empty_lines() -> None:
    with pytest.raises(ModelOutputError):
        parse_field_suggestion_response(
            "VALUE: Acme Waste Services\nRATIONALE: Supported by sources.\nEXTRA: nope"
        )


def test_build_field_suggestion_input_excludes_source_record_from_prompt() -> None:
    detail_view = make_detail_view(operator=None)

    input_messages = build_field_suggestion_input(
        resource_id=42,
        field="operator",
        detail_view=detail_view,
    )

    payload = json.loads(input_messages[1]["content"])
    assert "source_record" not in payload["source_records"][0]


@pytest.mark.parametrize(
    ("field", "expected"),
    [
        ("facility_status", 'Exactly one of: "Active", "Inactive".'),
        ("has_cover", "true or false."),
        ("opening_year", "A four-digit year, e.g. 1987."),
        ("operator", "Plain text."),
    ],
)
def test_build_field_suggestion_input_states_the_value_format(
    field: str, expected: str
) -> None:
    input_messages = build_field_suggestion_input(
        resource_id=42, field=field, detail_view=make_detail_view()
    )

    payload = json.loads(input_messages[1]["content"])
    assert payload["value_format"] == expected


def test_build_field_suggestion_input_lists_every_facility_type() -> None:
    input_messages = build_field_suggestion_input(
        resource_id=42, field="facility_type", detail_view=make_detail_view()
    )

    payload = json.loads(input_messages[1]["content"])
    for facility_type in get_args(FacilityType):
        assert f'"{facility_type}"' in payload["value_format"]


def test_sanitize_and_validate_suggested_value_trims_strings() -> None:
    value = sanitize_and_validate_suggested_value(
        detail_data=WasteFacilityBase(name="Alpha", country="USA", operator=None),
        field="operator",
        value="  Acme Waste Services  ",
    )

    assert value == "Acme Waste Services"


def test_sanitize_and_validate_suggested_value_normalizes_enum_case() -> None:
    value = sanitize_and_validate_suggested_value(
        detail_data=WasteFacilityBase(name="Alpha", country="USA"),
        field="facility_type",
        value=" sanitary landfill ",
    )

    assert value == "Sanitary Landfill"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [(True, True), (False, False), (" Yes ", True), ("no", False), ("TRUE", True)],
)
def test_sanitize_and_validate_suggested_value_reads_booleans(
    raw: object, expected: bool
) -> None:
    value = sanitize_and_validate_suggested_value(
        detail_data=WasteFacilityBase(name="Alpha", country="USA"),
        field="has_cover",
        value=raw,
    )

    assert value is expected


def test_sanitize_and_validate_suggested_value_rejects_non_boolean() -> None:
    with pytest.raises(ModelOutputError):
        sanitize_and_validate_suggested_value(
            detail_data=WasteFacilityBase(name="Alpha", country="USA"),
            field="has_landfill_gas_collection",
            value="partially",
        )


def test_sanitize_and_validate_suggested_value_rejects_invalid_year() -> None:
    with pytest.raises(ModelOutputError):
        sanitize_and_validate_suggested_value(
            detail_data=WasteFacilityBase(name="Alpha", country="USA"),
            field="opening_year",
            value="unknown",
        )
