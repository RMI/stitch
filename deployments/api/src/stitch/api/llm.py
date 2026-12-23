from __future__ import annotations

from typing import Literal, get_args

from pydantic import BaseModel, Field

from stitch.ogsi.model import OGFieldDetailView

AllowedSuggestionField = Literal[
    "name",
    "name_local",
    "country",
    "basin",
    "region",
    "state_province",
    "reservoir_formation",
    "discovery_year",
    "fid_year",
    "production_start_year",
    "location_type",
    "field_status",
    "primary_hydrocarbon_group",
    "production_conventionality",
]


ALL_SUGGESTION_FIELDS: tuple[AllowedSuggestionField, ...] = get_args(
    AllowedSuggestionField
)


class FieldSuggestionRequest(BaseModel):
    fields: list[AllowedSuggestionField] = Field(min_length=1)


class OGFieldSuggestable(OGFieldDetailView):
    @property
    def suggestable_fields(self) -> tuple[AllowedSuggestionField, ...]:
        return ALL_SUGGESTION_FIELDS
