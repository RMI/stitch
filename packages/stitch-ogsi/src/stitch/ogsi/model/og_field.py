from typing import ClassVar, Literal, get_args
from pydantic import BaseModel, ConfigDict, Field

from stitch.core.models import (
    CountryCodeAlpha3,
    Latitude,
    Longitude,
    Year,
)

from .types import (
    FacilityStatus,
    FacilityType,
    NonNegativeFloat,
    Ratio01,
    WasteDepth,
)


class WasteFacilityBase(BaseModel):
    """A waste facility, as described by WasteMAP's standardized facility table.

    Only the latest year per facility is modelled (see SFW-22).
    """

    model_config: ClassVar[ConfigDict] = ConfigDict(use_attribute_docstrings=True)

    name: str | None = Field(min_length=1)
    """Facility name as reported by the source."""

    name_translated: str | None = None
    """English machine translation of the name, for sources in other languages."""

    country: CountryCodeAlpha3 | None
    """ISO 3166-1 alpha-3 country code, plus XKX (Kosovo), ZNC (Northern Cyprus), UNK."""

    latitude: Latitude | None = None
    """Latitude in WGS84 coordinate system."""

    longitude: Longitude | None = None
    """Longitude in WGS84 coordinate system."""

    is_location_exact: bool | None = None
    """Whether the coordinates are the facility's own, not an approximation."""

    operator: str | None = None
    """Organization that runs the facility day to day."""

    owner: str | None = None
    """Organization that owns the facility, often a municipality or state."""

    facility_type: FacilityType | None = None
    """Classification in the standardized facility taxonomy."""

    facility_status: FacilityStatus | None = None
    """Operational status of the facility during the data year."""

    waste_depth: WasteDepth | None = None
    """Estimated average depth of waste during the data year."""

    year: Year | None = None
    """The year the facility's values apply to (latest available)."""

    is_year_exact: bool | None = None
    """Whether ``year`` is the year the values were measured, not an estimate."""

    opening_year: Year | None = None
    """Year the facility opened."""

    closing_year: Year | None = None
    """Year the facility closed or is expected to close."""

    area_square_meters: NonNegativeFloat | None = None
    """Area of the facility footprint, in square meters."""

    annual_incoming_waste_metric_tonnes: NonNegativeFloat | None = None
    """Waste received during the data year, in metric tonnes."""

    waste_in_place_metric_tonnes: NonNegativeFloat | None = None
    """Total waste deposited at the facility so far, in metric tonnes."""

    ch4_emissions_metric_tonnes: NonNegativeFloat | None = None
    """Methane emitted during the data year, in metric tonnes."""

    gccs_collection_efficiency: Ratio01 | None = None
    """Share of generated landfill gas the gas collection system captures (0-1)."""

    has_landfill_gas_collection: bool | None = None
    """Whether the facility has a landfill gas collection system."""

    has_cover: bool | None = None
    """Whether the waste is covered (daily, intermediate or final cover)."""


# Canonical names of the coalesced ``WasteFacilityBase`` fields, as a Literal so
# API boundaries (path params, request models) validate a field name at the
# schema level -- returning a 422 with the allowed set instead of failing deeper
# in the query layer -- and so the allowed values are self-documenting in the
# OpenAPI spec. Spelled out because a Literal cannot be built dynamically for
# static typing; the runtime check below fails fast if it ever drifts from
# ``WasteFacilityBase`` (mirroring the ``ATTRIBUTE_KINDS`` guard in the API layer).
FacilityAttributeName = Literal[
    "name",
    "name_translated",
    "country",
    "latitude",
    "longitude",
    "operator",
    "owner",
    "facility_type",
    "facility_status",
    "waste_depth",
    "year",
    "opening_year",
    "closing_year",
    "area_square_meters",
    "annual_incoming_waste_metric_tonnes",
    "waste_in_place_metric_tonnes",
    "ch4_emissions_metric_tonnes",
    "gccs_collection_efficiency",
    "is_location_exact",
    "is_year_exact",
    "has_landfill_gas_collection",
    "has_cover",
]

if set(get_args(FacilityAttributeName)) != set(WasteFacilityBase.model_fields):
    raise RuntimeError(
        "FacilityAttributeName out of sync with WasteFacilityBase fields: "
        f"{set(get_args(FacilityAttributeName)) ^ set(WasteFacilityBase.model_fields)}"
    )
