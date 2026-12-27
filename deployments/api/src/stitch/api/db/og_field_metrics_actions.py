"""Stitch-wide counts for the Metrics and Data sources pages.

Unlike every other read, these are not limited to the caller's licensed sources:
everyone gets the same two sets of numbers, one counting every source and one
counting only the public ones. Only counts leave this module, never a source's
values or which resources it is attached to.
"""

from datetime import datetime
from typing import Final

from sqlalchemy import Select, case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from stitch.api.entities import (
    CountryMetrics,
    OGFieldMetrics,
    OGFieldMetricsResponse,
    SourceMetrics,
)
from stitch.api.observability.context import named_query

from .model import (
    MembershipModel,
    MembershipStatus,
    OGFieldResourceState,
    OilGasFieldSourceModel,
    ResourceModel,
)
from .read_model.permissions import visible_sources_for_mask

# The read-model profiles behind the two sets of numbers.
PUBLIC_SOURCES_MASK: Final = 0
ALL_SOURCES_MASK: Final = 3

TOP_COUNTRY_COUNT: Final = 25


async def metrics(session: AsyncSession) -> OGFieldMetricsResponse:
    return OGFieldMetricsResponse(
        all_sources=await _metrics_for_profile(session, ALL_SOURCES_MASK),
        public_sources=await _metrics_for_profile(session, PUBLIC_SOURCES_MASK),
    )


async def _metrics_for_profile(session: AsyncSession, mask: int) -> OGFieldMetrics:
    with named_query("metrics.resources"):
        totals = (await session.execute(_resource_totals_query(mask))).one()
    with named_query("metrics.sources"):
        source_rows = (await session.execute(_source_counts_query(mask))).all()
    with named_query("metrics.countries"):
        country_rows = (await session.execute(_top_countries_query(mask))).all()

    # A source with nothing in Stitch has no rows to count; report it as zero.
    empty = [
        SourceMetrics(
            source=source,
            record_count=0,
            resource_count=0,
            multi_source_resource_count=0,
            last_imported_at=None,
        )
        for source in visible_sources_for_mask(mask) - {r.source for r in source_rows}
    ]
    sources = [
        SourceMetrics.model_validate(row, from_attributes=True) for row in source_rows
    ]
    return OGFieldMetrics(
        resource_count=totals.resource_count,
        multi_source_resource_count=totals.multi_source_resource_count,
        sources=sorted([*sources, *empty], key=lambda s: (-s.record_count, s.source)),
        top_countries=[
            CountryMetrics.model_validate(row, from_attributes=True)
            for row in country_rows
        ],
    )


def _attached_records(mask: int) -> Select[tuple[int, str, int]]:
    """Every record of the profile's sources attached to a current resource."""
    m = MembershipModel
    r = ResourceModel
    return (
        select(m.resource_id, m.source, m.source_pk)
        .join(r, r.id == m.resource_id)
        .where(
            r.repointed_id.is_(None),
            m.status == MembershipStatus.ACTIVE,
            m.source.in_(sorted(visible_sources_for_mask(mask))),
        )
    )


def _resource_totals_query(mask: int) -> Select[tuple[int, int]]:
    """Resources with at least one of the profile's sources, and with several.

    Two records from the same source count as one source.
    """
    attached = _attached_records(mask).subquery()
    per_resource = (
        select(func.count(attached.c.source.distinct()).label("source_count"))
        .group_by(attached.c.resource_id)
        .subquery()
    )
    return select(
        func.count().label("resource_count"),
        func.count(case((per_resource.c.source_count > 1, 1))).label(
            "multi_source_resource_count"
        ),
    ).select_from(per_resource)


def _source_counts_query(mask: int) -> Select[tuple[str, int, int, int, datetime]]:
    """Per source: its records, their resources, how many of those resources also
    have another of the profile's sources, and when its newest record was added."""
    attached = _attached_records(mask).cte("attached")
    multi_source = (
        select(attached.c.resource_id)
        .group_by(attached.c.resource_id)
        .having(func.count(attached.c.source.distinct()) > 1)
        .subquery()
    )
    return (
        select(
            attached.c.source,
            func.count(attached.c.source_pk.distinct()).label("record_count"),
            func.count(attached.c.resource_id.distinct()).label("resource_count"),
            func.count(multi_source.c.resource_id.distinct()).label(
                "multi_source_resource_count"
            ),
            func.max(OilGasFieldSourceModel.created).label("last_imported_at"),
        )
        .join(
            OilGasFieldSourceModel,
            OilGasFieldSourceModel.id == attached.c.source_pk,
        )
        .outerjoin(multi_source, multi_source.c.resource_id == attached.c.resource_id)
        .group_by(attached.c.source)
    )


def _top_countries_query(mask: int) -> Select[tuple[str, int]]:
    """The countries most resources are in, by each resource's winning country."""
    state = OGFieldResourceState
    resource_count = func.count().label("resource_count")
    return (
        select(state.country, resource_count)
        .where(state.permission_mask == mask, state.country.is_not(None))
        .group_by(state.country)
        .order_by(resource_count.desc(), state.country)
        .limit(TOP_COUNTRY_COUNT)
    )
