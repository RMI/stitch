"""Boolean attributes (``ValueKind.BOOL``) through storage, coalescing and lists.

Lives beside the read-model tests to share the opt-in Postgres fixture: Postgres
has no ``max(boolean)``, which the source-list pivot would otherwise hit.
"""

from __future__ import annotations

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from stitch.api.db import og_field_resource_actions as resource_actions
from stitch.api.db import og_field_source_actions as source_actions
from stitch.api.db.model import (
    FacilitySourceValueModel,
    MembershipModel,
    MembershipStatus,
    ResourceModel,
)
from stitch.api.db.read_model.state import refresh_resource_states
from stitch.api.entities import FacilityQueryParams, User
from tests.db.read_model.postgres import requires_postgres
from tests.utils import make_source_model


async def _resource(session: AsyncSession, user: User, *sources: dict) -> int:
    """A resource with active source records, its read model brought up to date."""
    resource = ResourceModel.create(created_by=user)
    session.add(resource)
    await session.flush()
    for row in sources:
        attrs = {k: v for k, v in row.items() if k != "source"}
        source = make_source_model(source=row["source"], created_by_id=user.id, **attrs)
        session.add(source)
        await session.flush()
        session.add(
            MembershipModel.create(
                created_by=user,
                resource_id=resource.id,
                source=source.source,
                source_pk=source.id,
                status=MembershipStatus.ACTIVE,
            )
        )
    await session.flush()
    await refresh_resource_states(session, [resource.id])
    return resource.id


@pytest.mark.anyio
async def test_false_is_stored_in_value_bool(
    seeded_integration_session: AsyncSession, test_user: User
):
    """False is a value, not "unset": it gets a row, in the boolean column."""
    await _resource(
        seeded_integration_session,
        test_user,
        {"source": "osm", "name": "A", "country": "USA", "has_cover": False},
    )

    rows = (
        await seeded_integration_session.execute(
            select(FacilitySourceValueModel).where(
                FacilitySourceValueModel.colname == "has_cover"
            )
        )
    ).scalars()

    [row] = list(rows)
    assert row.value_bool is False
    assert (row.value_text, row.value_num, row.value_json) == (None, None, None)
    assert row.to_attribute() == ("has_cover", False)


@pytest.mark.anyio
async def test_false_from_a_higher_priority_source_wins(
    seeded_integration_session: AsyncSession, test_user: User
):
    rid = await _resource(
        seeded_integration_session,
        test_user,
        {"source": "osm", "name": "A", "country": "USA", "has_cover": True},
        {"source": "ghgrp", "name": "A", "country": "USA", "has_cover": False},
    )

    params = FacilityQueryParams(q="A", page=1, page_size=10)
    [item], _ = await resource_actions.query(seeded_integration_session, params)

    assert item.id == rid
    assert item.data.has_cover is False
    assert item.provenance["has_cover"] == "ghgrp"


@pytest.mark.anyio
async def test_resource_list_sorts_booleans_false_first_nulls_last(
    seeded_integration_session: AsyncSession, test_user: User
):
    session = seeded_integration_session
    yes = await _resource(
        session,
        test_user,
        {"source": "osm", "name": "Y", "country": "USA", "has_cover": True},
    )
    unknown = await _resource(
        session, test_user, {"source": "osm", "name": "U", "country": "USA"}
    )
    no = await _resource(
        session,
        test_user,
        {"source": "osm", "name": "N", "country": "USA", "has_cover": False},
    )

    params = FacilityQueryParams(
        sort_by="has_cover", sort_order="asc", page=1, page_size=10
    )
    items, _ = await resource_actions.query(session, params)

    assert [item.id for item in items] == [no, yes, unknown]


async def _source_list_sorted_by_boolean(session: AsyncSession) -> list:
    params = FacilityQueryParams(
        sort_by="has_landfill_gas_collection",
        sort_order="desc",
        page=1,
        page_size=10,
    )
    rows, _ = await source_actions.query(session, params)
    return [row.has_landfill_gas_collection for row in rows]


@pytest.mark.anyio
async def test_source_list_sorts_by_boolean(
    seeded_integration_session: AsyncSession, test_user: User
):
    session = seeded_integration_session
    for name, value in [("A", False), ("B", True), ("C", None)]:
        await _resource(
            session,
            test_user,
            {
                "source": "osm",
                "name": name,
                "country": "USA",
                "has_landfill_gas_collection": value,
            },
        )

    assert await _source_list_sorted_by_boolean(session) == [True, False, None]


@requires_postgres
@pytest.mark.anyio
async def test_source_list_sorts_by_boolean_on_postgres(
    pg_session_factory: async_sessionmaker[AsyncSession], test_user: User
):
    """The pivot casts booleans: Postgres would reject ``max(boolean)``."""
    async with pg_session_factory.begin() as session:
        for name, value in [("A", False), ("B", True), ("C", None)]:
            await _resource(
                session,
                test_user,
                {
                    "source": "osm",
                    "name": name,
                    "country": "USA",
                    "has_landfill_gas_collection": value,
                },
            )

    async with pg_session_factory() as session:
        assert await _source_list_sorted_by_boolean(session) == [True, False, None]
