"""Metrics count the current resources, for every source and for public ones."""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import get_args

import pytest
from httpx import AsyncClient
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from stitch.api.auth.permissions import RESOURCE_READ
from stitch.api.db import og_field_metrics_actions as metrics_actions
from stitch.api.db.model import OilGasFieldSourceModel
from stitch.api.db.read_model.permissions import PROFILES, PUBLIC_SOURCES
from stitch.api.entities import OGFieldMetrics, User
from stitch.ogsi.model.types import OGSISrcKey

from .dataset import Dataset, attach, new_resource

pytestmark = pytest.mark.anyio


def _nonzero_sources(metrics: OGFieldMetrics) -> dict[str, tuple[int, int, int]]:
    """source -> (records, resources, resources that also have another source)"""
    return {
        s.source: (s.record_count, s.resource_count, s.multi_source_resource_count)
        for s in metrics.sources
        if s.record_count
    }


def _countries(metrics: OGFieldMetrics) -> list[tuple[str, int]]:
    return [(c.country, c.resource_count) for c in metrics.top_countries]


async def test_counts_every_source(
    seeded_integration_session: AsyncSession, rebuilt: Dataset
):
    metrics = (await metrics_actions.metrics(seeded_integration_session)).all_sources

    assert metrics.resource_count == len(rebuilt.listable)
    # alpha, beta, gamma, epsilon and the merged resource; not delta or empty.
    assert metrics.multi_source_resource_count == 5
    assert _nonzero_sources(metrics) == {
        "gem": (4, 4, 3),
        "wm": (3, 3, 2),
        "ccr": (2, 2, 2),
        "rmi": (2, 2, 2),
        "alb": (1, 1, 1),
        "bc": (1, 1, 1),
        "llm": (1, 1, 1),
        "nor": (1, 1, 1),
    }
    # Every resource with a country has a different one, so names break the tie.
    assert _countries(metrics) == [
        (code, 1) for code in ("CAN", "GBR", "IND", "NOR", "SAU", "USA")
    ]


async def test_public_set_ignores_restricted_sources(
    seeded_integration_session: AsyncSession, rebuilt: Dataset
):
    metrics = (await metrics_actions.metrics(seeded_integration_session)).public_sources

    # delta has only wm, so it isn't a resource in this set.
    assert metrics.resource_count == len(rebuilt.listable) - 1
    # beta's only other source is wm, so it no longer counts.
    assert metrics.multi_source_resource_count == 4
    assert {s.source for s in metrics.sources} == PUBLIC_SOURCES
    assert _nonzero_sources(metrics)["gem"] == (4, 4, 2)
    assert "GBR" not in dict(_countries(metrics))


async def test_lists_every_source_most_records_first(
    seeded_integration_session: AsyncSession, rebuilt: Dataset
):
    metrics = (await metrics_actions.metrics(seeded_integration_session)).all_sources

    assert {s.source for s in metrics.sources} == set(get_args(OGSISrcKey))
    counts = [s.record_count for s in metrics.sources]
    assert counts == sorted(counts, reverse=True)


async def test_two_records_from_one_source_are_not_multi_source(
    seeded_integration_session: AsyncSession, test_user: User
):
    session = seeded_integration_session
    resource_id = await new_resource(session, test_user)
    await attach(session, test_user, resource_id, "gem", name="One")
    await attach(session, test_user, resource_id, "gem", name="Two")

    metrics = (await metrics_actions.metrics(session)).all_sources

    assert metrics.resource_count == 1
    assert metrics.multi_source_resource_count == 0
    assert _nonzero_sources(metrics) == {"gem": (2, 1, 0)}


async def test_last_imported_is_when_the_newest_record_was_added(
    seeded_integration_session: AsyncSession, test_user: User
):
    session = seeded_integration_session
    resource_id = await new_resource(session, test_user)
    older = await attach(session, test_user, resource_id, "gem", name="Older")
    newer = await attach(session, test_user, resource_id, "gem", name="Newer")
    for source_pk, month in ((older, 9), (newer, 12)):
        await session.execute(
            update(OilGasFieldSourceModel)
            .where(OilGasFieldSourceModel.id == source_pk)
            .values(created=datetime(2026, month, 4, tzinfo=UTC))
        )

    metrics = (await metrics_actions.metrics(session)).all_sources

    last_imported = {s.source: s.last_imported_at for s in metrics.sources}
    assert last_imported["gem"] is not None
    assert last_imported["gem"].date().isoformat() == "2026-12-04"
    # Nothing has been imported from this one.
    assert last_imported["wm"] is None


async def test_source_details_come_from_the_newest_records_payload(
    seeded_integration_session: AsyncSession, test_user: User
):
    session = seeded_integration_session
    resource_id = await new_resource(session, test_user)
    for source, updated_on in (
        ("tx", "2026-06-01"),
        ("tx", "2026-12-20"),
        ("co", "sometime in 2026"),
    ):
        await attach(
            session,
            test_user,
            resource_id,
            source,
            source_updated_on=updated_on,
            production_reported="monthly",
        )
    await attach(session, test_user, resource_id, "gem")

    metrics = (await metrics_actions.metrics(session)).all_sources

    details = {
        s.source: (s.source_updated_on, s.production_reported) for s in metrics.sources
    }
    assert details["tx"] == (date(2026, 12, 20), "monthly")
    # Raw records can hold anything, so a date that isn't one is left out.
    assert details["co"] == (None, "monthly")
    # The importers of other sources don't send any.
    assert details["gem"] == (None, None)


async def test_returns_the_25_countries_with_most_resources(
    client: AsyncClient, source_maker, og_field_resource_factory
):
    codes = (
        "AGO ARE ARG AUS AZE BRA CAN CHN COL DZA ECU EGY GBR "
        "IDN IND IRN IRQ KAZ KWT LBY MEX MYS NGA NOR SAU USA"
    ).split()
    for country in [*codes, "USA"]:
        resource = og_field_resource_factory.build(
            id=None,
            source_data=[source_maker(source="gem", managed=False, country=country)],
            constituents=frozenset(),
            repointed_to=None,
            view=None,
            provenance={},
        )
        created = await client.post(
            "/oil-gas-fields", json=resource.model_dump(mode="json")
        )
        assert created.status_code == 200, created.text

    body = (await client.get("/oil-gas-fields/metrics")).json()

    top = [
        (c["country"], c["resource_count"])
        for c in body["all_sources"]["top_countries"]
    ]
    assert top == [("USA", 2), *((code, 1) for code in codes[:24])]


async def test_everyone_gets_the_same_numbers(
    client: AsyncClient, rebuilt: Dataset, grant
):
    with_every_source = await client.get("/oil-gas-fields/metrics")
    assert with_every_source.status_code == 200, with_every_source.text
    assert with_every_source.json()["all_sources"]["resource_count"] > 0

    grant({RESOURCE_READ})
    without_any_source = await client.get("/oil-gas-fields/metrics")

    assert without_any_source.json() == with_every_source.json()


def test_metrics_profiles_are_everything_and_public_only():
    assert PROFILES[metrics_actions.ALL_SOURCES_MASK] == set(get_args(OGSISrcKey))
    assert PROFILES[metrics_actions.PUBLIC_SOURCES_MASK] == PUBLIC_SOURCES
