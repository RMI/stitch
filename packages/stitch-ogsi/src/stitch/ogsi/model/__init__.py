from typing import Any, Annotated, Final

from pydantic import BaseModel, Field, TypeAdapter, field_validator
from stitch.core.models import (
    Resource,
    Source,
    SourceView,
    SourceRecord,
)

from .og_field import FacilityAttributeName, WasteFacilityBase
from .types import (
    FacilitySrcKey,
    FacilityStatus,
    FacilityType,
    GHGRPSrcKey,
    LLMSrcKey,
    LMOPSrcKey,
    RMISrcKey,
    OSMSrcKey,
    WasteAtlasSrcKey,
    WasteDepth,
)

__all__ = [
    "FacilitySource",
    "FacilitySourceView",
    "FacilitySourceValueView",
    "FacilityResource",
    "FacilityResourceView",
    "FacilityView",
    "RMISource",
    "RMISourceView",
    "GHGRPSource",
    "GHGRPSourceView",
    "LMOPSource",
    "LMOPSourceView",
    "WasteAtlasSource",
    "WasteAtlasSourceView",
    "OSMSource",
    "OSMSourceView",
    "LLMSource",
    "LLMSourceView",
    "SourceRecord",
    "FacilityAttributeName",
    "FacilitySrcKey",
    "FacilityStatus",
    "FacilityType",
    "WasteDepth",
    "SOURCE_PRIORITY",
]


RMI_SRC: Final[RMISrcKey] = "rmi"
GHGRP_SRC: Final[GHGRPSrcKey] = "ghgrp"
LMOP_SRC: Final[LMOPSrcKey] = "lmop"
WASTE_ATLAS_SRC: Final[WasteAtlasSrcKey] = "waste_atlas"
OSM_SRC: Final[OSMSrcKey] = "osm"
LLM_SRC: Final[LLMSrcKey] = "llm"

# Canonical source coalescing priority (highest first), following WasteMAP's
# consolidation order: hand-curated corrections first (rmi; WasteMAP calls
# these manual_entry, and the UI saves curator edits as rmi), then
# regulator-reported data, then global inventories.
# Single source of truth for the coalescer, the query-param default, and the DB seed.
SOURCE_PRIORITY: Final[tuple[FacilitySrcKey, ...]] = (
    RMI_SRC,
    GHGRP_SRC,
    LMOP_SRC,
    WASTE_ATLAS_SRC,
    OSM_SRC,
    LLM_SRC,
)


class RMISource(Source[int, RMISrcKey], WasteFacilityBase):
    source: RMISrcKey = RMI_SRC


class RMISourceView(SourceView[int, RMISrcKey], WasteFacilityBase):
    source: RMISrcKey = RMI_SRC


class GHGRPSource(Source[int, GHGRPSrcKey], WasteFacilityBase):
    source: GHGRPSrcKey = GHGRP_SRC


class GHGRPSourceView(SourceView[int, GHGRPSrcKey], WasteFacilityBase):
    source: GHGRPSrcKey = GHGRP_SRC


class LMOPSource(Source[int, LMOPSrcKey], WasteFacilityBase):
    source: LMOPSrcKey = LMOP_SRC


class LMOPSourceView(SourceView[int, LMOPSrcKey], WasteFacilityBase):
    source: LMOPSrcKey = LMOP_SRC


class WasteAtlasSource(Source[int, WasteAtlasSrcKey], WasteFacilityBase):
    source: WasteAtlasSrcKey = WASTE_ATLAS_SRC


class WasteAtlasSourceView(SourceView[int, WasteAtlasSrcKey], WasteFacilityBase):
    source: WasteAtlasSrcKey = WASTE_ATLAS_SRC


class OSMSource(Source[int, OSMSrcKey], WasteFacilityBase):
    source: OSMSrcKey = OSM_SRC


class OSMSourceView(SourceView[int, OSMSrcKey], WasteFacilityBase):
    source: OSMSrcKey = OSM_SRC


class LLMSource(Source[int, LLMSrcKey], WasteFacilityBase):
    source: LLMSrcKey = LLM_SRC


class LLMSourceView(SourceView[int, LLMSrcKey], WasteFacilityBase):
    source: LLMSrcKey = LLM_SRC


FacilitySource = Annotated[
    RMISource | GHGRPSource | LMOPSource | WasteAtlasSource | OSMSource | LLMSource,
    Field(discriminator="source"),
]

FacilitySourceView = Annotated[
    RMISourceView
    | GHGRPSourceView
    | LMOPSourceView
    | WasteAtlasSourceView
    | OSMSourceView
    | LLMSourceView,
    Field(discriminator="source"),
]

FACILITY_SOURCE_VIEW_ADAPTER = TypeAdapter(FacilitySourceView)


class FacilityView(WasteFacilityBase):
    id: int
    # STIT-418: when a request for a merged-away resource is redirected to the
    # resource it was merged into, this holds the id the caller originally asked
    # for. ``None`` when the caller received exactly the resource it requested.
    requested_resource_id: int | None = None


class FacilityListItemView(BaseModel):
    id: int
    data: WasteFacilityBase
    provenance: dict[str, FacilitySrcKey | None] = Field(default_factory=dict)


class FacilityDetailView(FacilityListItemView):
    source_data: list[FacilitySourceView] = Field(default_factory=list)
    # STIT-418: see ``FacilityView.requested_resource_id``. Set when the detail
    # endpoint redirected a merged-away resource to its terminal resource.
    requested_resource_id: int | None = None

    @field_validator("source_data", mode="before")
    @classmethod
    def _normalize_source_data(cls, value):
        if not isinstance(value, list):
            return value
        normalized = []
        for item in value:
            normalized.append(FACILITY_SOURCE_VIEW_ADAPTER.validate_python(item))
        return normalized


class FacilitySourceValueView(BaseModel):
    """One source's value for a single field, in effective priority order.

    Returned by the per-field source-values endpoint, winner-first. ``source_id``
    is the id of the source record (distinct from any resource id). ``priority``
    is the row's 0-based rank in that order (0 = coalesced winner); it is a rank
    *position*, not the stored priority number, because per-field tiering means
    the raw numbers are no longer a single cross-record total order. **Consumers
    rely on list order**, which is authoritative. ``is_override`` marks a row a
    curator has explicitly re-ranked for this field (tier 0); non-override rows
    (tier 1) fall back to the global default priority and rank below every
    curated row.
    """

    source: FacilitySrcKey
    source_id: int
    value: Any
    priority: int
    is_override: bool = False


class FacilityResource(Resource[int, FacilitySource]):
    provenance: dict[str, tuple[Any, FacilitySrcKey, int] | None] = Field(
        default_factory=dict
    )
    view: WasteFacilityBase | None = None


class FacilityResourceView(Resource[int, FacilitySourceView]):
    provenance: dict[str, tuple[Any, FacilitySrcKey, int] | None] = Field(
        default_factory=dict
    )
    view: WasteFacilityBase | None = None
