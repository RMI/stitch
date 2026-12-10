from math import ceil
from datetime import datetime
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, EmailStr, Field, computed_field

from stitch.ogsi.model import (
    SOURCE_PRIORITY,
    FacilitySourceValueView,
)
from stitch.ogsi.model.types import (
    FacilitySrcKey,
    FacilityStatus,
    FacilityType,
    WasteDepth,
)

FACILITY_SOURCE_DEFAULT: tuple[FacilitySrcKey, ...] = SOURCE_PRIORITY


class Timestamped(BaseModel):
    created: datetime = Field(default_factory=datetime.now)
    updated: datetime = Field(default_factory=datetime.now)


# The sources will come in and be initially stored in a raw table.
# That raw table will be an append-only table.
# We'll translate that data into one of the below structures, so each source will have a `UUID` or similar that
# references their id in the "raw" table.
# When pulling into the internal "sources" table, each will get a new unique id which is what the memberships will reference


class User(BaseModel):
    id: int = Field(...)
    sub: str = Field(...)
    role: str | None = None
    email: EmailStr | None = None
    name: str | None = None


class TokenClaimsView(BaseModel):
    sub: str
    email: str | None = None
    name: str | None = None
    permissions: list[str] = Field(default_factory=list)
    raw: dict[str, Any] = Field(default_factory=dict)


class AuthMeView(BaseModel):
    user: User | None = None
    claims: TokenClaimsView


class PaginationParams(BaseModel):
    page: int = Field(1, ge=1)
    page_size: int = Field(50, ge=1, le=200)

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size

    @property
    def limit(self) -> int:
        return self.page_size


class PaginatedResponse[T](BaseModel):
    items: list[T]
    total_count: int
    page: int
    page_size: int

    @computed_field
    @property
    def total_pages(self) -> int:
        return ceil(self.total_count / self.page_size)


SortableField = Literal[
    "name",
    "name_translated",
    "id",
    "country",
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
    "latitude",
    "longitude",
    "resource_id",
]


class FacilityFilterParams(BaseModel):
    """Exact-match filters for the resource list.

    The fields the UI offers as multi-select dropdowns take a list: repeat the
    param once per value (``?country=USA&country=BRA``) to match any of them.
    A single value still works and arrives as a one-item list, so existing
    callers and bookmarked URLs are unaffected.
    """

    q: str | None = None
    id: int | None = None
    name: str | None = None
    name_translated: str | None = None
    operator: list[str] | None = None
    owner: list[str] | None = None
    country: list[str] | None = None
    facility_type: list[FacilityType] | None = None
    facility_status: list[FacilityStatus] | None = None
    waste_depth: list[WasteDepth] | None = None


class FacilitySortParams(BaseModel):
    sort_by: SortableField = "name"
    sort_order: Literal["asc", "desc"] = "asc"


class FacilityQueryParams(PaginationParams, FacilityFilterParams, FacilitySortParams):
    source: list[FacilitySrcKey] = Field(
        default_factory=lambda: list(FACILITY_SOURCE_DEFAULT)
    )


class FacilityFilterOptionsResponse(BaseModel):
    """Every filterable field's distinct coalesced values, one list per field."""

    country: list[str]
    facility_status: list[str]
    facility_type: list[str]
    operator: list[str]
    owner: list[str]
    waste_depth: list[str]


FILTER_OPTION_FIELDS: tuple[str, ...] = tuple(
    FacilityFilterOptionsResponse.model_fields
)


class MergeCandidateStatus(StrEnum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    DENIED = "DENIED"


class MergeCandidateCreateRequest(BaseModel):
    resource_ids: list[int] = Field(..., min_length=2)


class LinkAllResponse(BaseModel):
    apply_merges: bool
    match_groups: list[list[int]]
    merge_candidates_created: int
    merge_candidates_skipped: int


class MergeCandidateReviewRequest(BaseModel):
    review_notes: str | None = None


class SetFieldPriorityRequest(BaseModel):
    """New source ordering for one field, best-first.

    ``ordered_source_pks`` must list *exactly* the source records that currently
    carry a value for the field (same set the read endpoint returns), each once.
    Index 0 becomes the coalesced winner.
    """

    ordered_source_pks: list[int]


class MergeCandidateView(BaseModel):
    id: int
    resource_ids: list[int]
    status: MergeCandidateStatus
    review_notes: str | None = None
    merged_resource_id: int | None = None
    created: datetime
    updated: datetime
    created_by_id: int
    last_updated_by_id: int
    reviewed_at: datetime | None = None
    reviewed_by_id: int | None = None


class MergeCandidateListItemView(MergeCandidateView):
    """A merge candidate as read back by the list and detail endpoints.

    ``name`` is the candidate's display name: the merged resource's name once
    the candidate is approved (its source resources are emptied by the merge),
    otherwise the name of its first resource that has one. Resources are only
    grouped when their names already match, so in practice that is the name
    they share. It is null when no licensed source carries a name.
    """

    name: str | None = None


class MergeCandidateFilterParams(BaseModel):
    """Repeat ``status`` once per value (``?status=PENDING&status=DENIED``) to
    match any of them. Omitted, every status is returned.

    ``q`` matches a candidate when any of its resources -- or, once approved,
    its merged resource -- matches the resource list's ``q`` search (substring
    of the coalesced name, translated name, operator or owner). A
    purely numeric ``q`` also matches those resources' ids, including an
    approved candidate's merged-away originals, so searching an old resource
    id finds the candidate that merged it.
    """

    status: list[MergeCandidateStatus] | None = None
    q: str | None = None


class MergeCandidateSortParams(BaseModel):
    # `id` is always appended in the same direction as a tiebreak, so pages
    # stay stable when candidates share a timestamp (bulk creation) or a name.
    # `name` sorts by the candidate's display name as the caller sees it;
    # candidates without one sort last, like unreviewed ones under
    # `reviewed_at`. `status` puts work still to do first when ascending
    # (pending, denied, approved), newest first within each status.
    sort_by: Literal["created", "reviewed_at", "name", "status"] = "created"
    sort_order: Literal["asc", "desc"] = "desc"


class MergeCandidateQueryParams(
    PaginationParams, MergeCandidateFilterParams, MergeCandidateSortParams
):
    pass


class MergeCandidatePage(PaginatedResponse[MergeCandidateListItemView]):
    """A page of merge candidates.

    ``status_counts`` covers the whole queue regardless of the ``status``
    filter, so a reviewer always sees the full workload. Every status is
    present, zero when none exist.
    """

    status_counts: dict[MergeCandidateStatus, int]


class ComparisonValueView(FacilitySourceValueView):
    """A source's value in a merge comparison, tagged with ``resource_id`` --
    the candidate resource the source is currently attached to.

    ``priority`` here is the *default global* source order -- the order the
    merged resource will use, since a merge drops per-resource priority
    overrides -- not the effective per-resource ranking. So the winner-ordering
    of these values can differ from ``FieldComparisonView.status`` (each
    resource's current effective coalesced value) whenever a per-resource
    override is active. That divergence is expected: ``values`` predicts the
    post-merge winner, ``status`` describes the current state.
    """

    resource_id: int


class FieldComparisonView(BaseModel):
    """One field compared across a merge candidate's resources.

    ``values`` lists every source (across all candidate resources) that carries a
    value for the field, winner-first (lowest ``priority`` wins). Each entry
    carries the ``resource_id`` it is attached to, so the client can group values
    by resource without a separate per-resource payload.

    ``status`` compares the resources' coalesced values for the field:

    - ``match`` -- every resource resolves to the same value (all equal,
      including the case where every resource is null).
    - ``different`` -- the resources disagree, including when one resource has a
      value and another is null.

    Equality is Python ``==``, which errs toward ``different`` (exact float
    equality).

    NOTE: ``values`` (and the derived ``status``) are a best guess at what the
    merge will persist -- overrides are dropped on merge, so the merged resource
    can resolve to a value that differs from any single parent's current winner.
    """

    field: str
    status: Literal["match", "different"]
    values: list[ComparisonValueView]


class MergeCandidateDetailView(MergeCandidateListItemView):
    compare: list[FieldComparisonView]
