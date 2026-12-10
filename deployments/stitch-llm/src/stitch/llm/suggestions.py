from __future__ import annotations

from typing import Any, Literal, get_args

from pydantic import ValidationError

from stitch.llm.errors import ModelOutputError
from stitch.ogsi.model import FacilityDetailView, FACILITY_SOURCE_VIEW_ADAPTER
from stitch.ogsi.model.og_field import WasteFacilityBase
from stitch.ogsi.model.types import FacilityStatus, FacilityType

# The fields an LLM may fill in (SFW-22): ones public sources (news, permits,
# company and municipal pages) tend to state outright. Identity, location and
# measured values are left to the data sources.
AllowedSuggestionField = Literal[
    "operator",
    "owner",
    "facility_type",
    "facility_status",
    "opening_year",
    "closing_year",
    "has_landfill_gas_collection",
    "has_cover",
]

STRING_FIELDS = frozenset({"operator", "owner"})
YEAR_FIELDS = frozenset({"opening_year", "closing_year"})
BOOL_FIELDS = frozenset({"has_landfill_gas_collection", "has_cover"})
ENUM_VALUES_BY_FIELD: dict[str, tuple[str, ...]] = {
    "facility_type": get_args(FacilityType),
    "facility_status": get_args(FacilityStatus),
}
_BOOL_WORDS = {"true": True, "yes": True, "false": False, "no": False}


class ParsedFieldSuggestion:
    def __init__(self, *, value: Any, rationale: str) -> None:
        self.value = value
        self.rationale = rationale


def is_string_suggestion_field(field: AllowedSuggestionField) -> bool:
    return field in STRING_FIELDS


def build_field_suggestion_input(
    *,
    resource_id: int,
    field: AllowedSuggestionField,
    detail_view: FacilityDetailView,
) -> list[dict[str, str]]:
    field_info = WasteFacilityBase.model_fields[field]
    field_description = field_info.description or field.replace("_", " ")

    payload = {
        "task": "Infer one waste facility value from the provided Stitch record context.",
        "resource_id": resource_id,
        "field": field,
        "field_description": field_description,
        "value_format": _value_format(field),
        "instructions": [
            "Use only the provided coalesced_resource and source_records.",
            "Use web search to find publicly available evidence for the requested value.",
            "If you cannot support the value with one or more public citations, return VALUE: null.",
            "Return VALUE: null when the value cannot be inferred from the provided data.",
            "Do not rely on memory: every value must come from the provided data or a cited public source.",
            "Do not return a value for any field except the requested field.",
            "VALUE must follow value_format exactly.",
        ],
        "coalesced_resource": detail_view.data.model_dump(mode="json"),
        "source_records": _build_prompt_source_records(detail_view),
    }

    return [
        {
            "role": "system",
            "content": (
                "You infer one waste facility value from Stitch data. "
                "Use public web search evidence when needed. "
                "Respond using exactly two lines in this format:\n"
                "VALUE: <value or null>\n"
                "RATIONALE: <one short sentence>\n"
                "Do not output JSON. Do not add any extra lines."
            ),
        },
        {
            "role": "user",
            "content": _serialize_prompt_payload(payload),
        },
    ]


def _value_format(field: AllowedSuggestionField) -> str:
    """How VALUE must be written, so it passes validation as returned."""
    enum_values = ENUM_VALUES_BY_FIELD.get(field)
    if enum_values is not None:
        allowed = ", ".join(f'"{value}"' for value in enum_values)
        return f"Exactly one of: {allowed}."
    if field in BOOL_FIELDS:
        return "true or false."
    if field in YEAR_FIELDS:
        return "A four-digit year, e.g. 1987."
    return "Plain text."


def _build_prompt_source_records(
    detail_view: FacilityDetailView,
) -> list[dict[str, Any]]:
    return [
        FACILITY_SOURCE_VIEW_ADAPTER.validate_python(source).model_dump(mode="json")
        for source in detail_view.source_data
    ]


def _serialize_prompt_payload(payload: dict[str, Any]) -> str:
    import json

    return json.dumps(payload, ensure_ascii=False, indent=2)


def parse_field_suggestion_response(
    raw_output_text: str,
) -> ParsedFieldSuggestion:
    non_empty_lines = [
        line.strip() for line in raw_output_text.splitlines() if line.strip()
    ]
    if len(non_empty_lines) != 2:
        raise ModelOutputError(
            "Model did not return the expected two-line VALUE/RATIONALE format."
        )

    value_prefix = "VALUE:"
    rationale_prefix = "RATIONALE:"
    value_raw, rationale_raw = non_empty_lines

    if not value_raw.startswith(value_prefix) or not rationale_raw.startswith(
        rationale_prefix
    ):
        raise ModelOutputError(
            "Model did not return the expected VALUE/RATIONALE format."
        )

    value_line = value_raw.partition(":")[2].strip()
    rationale_line = rationale_raw.partition(":")[2].strip()

    value: Any
    if value_line.lower() == "null":
        value = None
    else:
        value = value_line

    if not rationale_line:
        raise ModelOutputError("Model did not return a rationale.")

    return ParsedFieldSuggestion(value=value, rationale=rationale_line)


def sanitize_and_validate_suggested_value(
    *,
    detail_data: WasteFacilityBase,
    field: AllowedSuggestionField,
    value: Any,
) -> Any:
    sanitized = _sanitize_value(field=field, value=value)
    candidate = detail_data.model_copy(update={field: sanitized})

    try:
        validated = WasteFacilityBase.model_validate(
            candidate.model_dump(mode="python")
        )
    except ValidationError as exc:
        raise ModelOutputError(
            "Suggested value failed waste facility model validation."
        ) from exc

    return getattr(validated, field)


def _sanitize_value(*, field: AllowedSuggestionField, value: Any) -> Any:
    if value is None:
        return None

    if field in STRING_FIELDS:
        if not isinstance(value, str):
            raise ModelOutputError(f"Suggested value for `{field}` must be a string.")
        cleaned = value.strip()
        return cleaned or None

    if field in YEAR_FIELDS:
        if isinstance(value, int) and not isinstance(value, bool):
            return value
        if isinstance(value, str):
            cleaned = value.strip()
            if cleaned.isdigit():
                return int(cleaned)
        raise ModelOutputError(f"Suggested value for `{field}` must be an integer.")

    if field in BOOL_FIELDS:
        if isinstance(value, bool):
            return value
        if isinstance(value, str) and value.strip().casefold() in _BOOL_WORDS:
            return _BOOL_WORDS[value.strip().casefold()]
        raise ModelOutputError(f"Suggested value for `{field}` must be true or false.")

    enum_values = ENUM_VALUES_BY_FIELD.get(field)
    if enum_values is not None:
        if not isinstance(value, str):
            raise ModelOutputError(f"Suggested value for `{field}` must be a string.")
        cleaned = value.strip()
        if not cleaned:
            return None
        by_casefold = {enum_value.casefold(): enum_value for enum_value in enum_values}
        try:
            return by_casefold[cleaned.casefold()]
        except KeyError as exc:
            raise ModelOutputError(
                f"Suggested value for `{field}` is not an allowed value: {cleaned!r}."
            ) from exc

    raise AssertionError(f"Unsupported suggestion field: {field}")
