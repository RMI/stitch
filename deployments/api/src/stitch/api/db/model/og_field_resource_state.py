"""Precomputed, permission-scoped current state of waste facility resources (STIT-766).

``facility_resource_state`` holds one row per ``(resource, permission_mask)``: the
already-coalesced value of every ``WasteFacilityBase`` field as that permission
profile sees it, plus the field -> winning source key ``provenance`` map the list
view returns. ``list`` and ``filter-options`` read these rows instead of
re-running the coalescing window on every request.

This is derived data. Every row is reconstructable from memberships, source values
and priorities using the coalescer, so it can be rebuilt at any time (see
``db.read_model``). ``permission_mask`` identifies one of four exact permission
profiles (see ``db.read_model.permissions``).
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column

from stitch.api.entities import FILTER_OPTION_FIELDS

from .common import Base
from .oil_gas_field_source_value import ATTRIBUTE_NAMES
from .types import PORTABLE_BIGINT, PORTABLE_FLOAT, PORTABLE_JSON


class FacilityResourceState(Base):
    __tablename__ = "facility_resource_state"

    resource_id: Mapped[int] = mapped_column(
        PORTABLE_BIGINT,
        ForeignKey("facility_resources.id", ondelete="CASCADE"),
        primary_key=True,
    )
    # One of the exact permission profiles in read_model.permissions.
    permission_mask: Mapped[int] = mapped_column(SmallInteger, primary_key=True)

    # --- Coalesced values, one column per WasteFacilityBase field ---
    # Column types follow ATTRIBUTE_KINDS (text / int / float / bool / json).
    name: Mapped[str | None] = mapped_column(String, nullable=True)
    name_translated: Mapped[str | None] = mapped_column(String, nullable=True)
    country: Mapped[str | None] = mapped_column(String, nullable=True)
    operator: Mapped[str | None] = mapped_column(String, nullable=True)
    owner: Mapped[str | None] = mapped_column(String, nullable=True)
    facility_type: Mapped[str | None] = mapped_column(String, nullable=True)
    facility_status: Mapped[str | None] = mapped_column(String, nullable=True)
    waste_depth: Mapped[str | None] = mapped_column(String, nullable=True)
    latitude: Mapped[float | None] = mapped_column(PORTABLE_FLOAT, nullable=True)
    longitude: Mapped[float | None] = mapped_column(PORTABLE_FLOAT, nullable=True)
    year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    opening_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    closing_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    area_square_meters: Mapped[float | None] = mapped_column(
        PORTABLE_FLOAT, nullable=True
    )
    annual_incoming_waste_metric_tonnes: Mapped[float | None] = mapped_column(
        PORTABLE_FLOAT, nullable=True
    )
    waste_in_place_metric_tonnes: Mapped[float | None] = mapped_column(
        PORTABLE_FLOAT, nullable=True
    )
    ch4_emissions_metric_tonnes: Mapped[float | None] = mapped_column(
        PORTABLE_FLOAT, nullable=True
    )
    gccs_collection_efficiency: Mapped[float | None] = mapped_column(
        PORTABLE_FLOAT, nullable=True
    )
    is_location_exact: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    is_year_exact: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    has_landfill_gas_collection: Mapped[bool | None] = mapped_column(
        Boolean, nullable=True
    )
    has_cover: Mapped[bool | None] = mapped_column(Boolean, nullable=True)

    # field -> winning source key (or None). Returned with list items; never
    # filtered or sorted on.
    provenance: Mapped[dict[str, Any]] = mapped_column(PORTABLE_JSON, nullable=False)

    __table_args__ = (
        CheckConstraint(
            "permission_mask BETWEEN 0 AND 3",
            name="ck_resource_state_permission_mask",
        ),
        # Scans of a single profile.
        Index("ix_resource_state_mask_resource", "permission_mask", "resource_id"),
        # The list's default sort (name ASC NULLS LAST, then resource_id).
        Index("ix_resource_state_mask_name", "permission_mask", "name", "resource_id"),
        # filter-options does one DISTINCT per field within a profile.
        *(
            Index(f"ix_resource_state_mask_{field}", "permission_mask", field)
            for field in FILTER_OPTION_FIELDS
        ),
    )


# Fail fast if the value columns drift from the coalesced entity they mirror
# (like the ATTRIBUTE_KINDS guard against WasteFacilityBase). An explicit raise,
# not assert, so the check survives `python -O`.
_VALUE_COLUMNS = frozenset(FacilityResourceState.__table__.columns.keys()) - {
    "resource_id",
    "permission_mask",
    "provenance",
}
if _VALUE_COLUMNS != frozenset(ATTRIBUTE_NAMES):
    raise RuntimeError(
        "FacilityResourceState value columns out of sync with ATTRIBUTE_NAMES: "
        f"{_VALUE_COLUMNS ^ frozenset(ATTRIBUTE_NAMES)}"
    )
