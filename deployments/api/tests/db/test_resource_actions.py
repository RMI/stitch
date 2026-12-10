"""Database integration tests for domain-agnostic resource_actions."""

import pytest
from fastapi import HTTPException
from sqlalchemy import event, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from stitch.api.db import merge_candidate_actions
from stitch.api.db import og_field_resource_actions as resource_actions
from stitch.api.db.errors import (
    InvalidActionError,
    ResourceIntegrityError,
    ResourceNotFoundError,
)
from stitch.api.db.model import (
    MembershipModel,
    MembershipStatus,
    FacilityResourceSourcePriority,
    FacilitySourceValueModel,
    ResourceModel,
)
from stitch.api.db.read_model.permissions import (
    PERMISSION_MASKS,
    PROFILES,
    PUBLIC_SOURCES,
)
from stitch.api.db.read_model.state import refresh_resource_states
from stitch.api.entities import (
    FILTER_OPTION_FIELDS,
    MergeCandidateQueryParams,
    FacilityFilterParams,
    FacilityQueryParams,
    User,
)
from tests.factories import ResourceCreateFactory
from tests.utils import make_source_model


_QueryParams = FacilityQueryParams

# Callers hold exactly one of the read model's profiles: every public source,
# plus any of the restricted ones (wm, ccr). Licensing tests hide a restricted
# source by leaving it out.
_PUBLIC = PROFILES[0]
_PUBLIC_AND_WM = PROFILES[2]


async def _create_resource_with_sources(
    session: AsyncSession,
    user: User,
    *source_rows: dict,
    repointed_to: int | None = None,
) -> int:
    resource = ResourceModel.create(created_by=user, repointed_to=repointed_to)
    session.add(resource)
    await session.flush()

    for row in source_rows:
        attrs = {k: v for k, v in row.items() if k != "source"}
        source = make_source_model(
            source=row["source"],
            created_by_id=user.id,
            **attrs,
        )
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
    # Seeded directly, not through a write action: bring the read model the
    # list reads from up to date, as the write actions do.
    await refresh_resource_states(session, [resource.id])
    return resource.id


async def _add_source(session, user, rid: int, **attrs) -> int:
    """Attach one active source record (with values) to an existing resource."""
    source = make_source_model(
        source=attrs.pop("source"), created_by_id=user.id, **attrs
    )
    session.add(source)
    await session.flush()
    session.add(
        MembershipModel.create(
            created_by=user,
            resource_id=rid,
            source=source.source,
            source_pk=source.id,
            status=MembershipStatus.ACTIVE,
        )
    )
    await session.flush()
    await refresh_resource_states(session, [rid])
    return source.id


async def _source_pks(session, rid: int, source_key: str) -> list[int]:
    """Active source-record ids for one source of a resource, ascending by id."""
    stmt = (
        select(MembershipModel.source_pk)
        .where(
            MembershipModel.resource_id == rid,
            MembershipModel.source == source_key,
        )
        .order_by(MembershipModel.source_pk)
    )
    return list((await session.scalars(stmt)).all())


async def _override(
    session, user, rid: int, source_key: str, field: str, priority: int
):
    """Insert one per-field override row for the (single) record of a source."""
    (pk,) = await _source_pks(session, rid, source_key)
    session.add(
        FacilityResourceSourcePriority.create(
            created_by=user,
            resource_id=rid,
            source=source_key,
            source_pk=pk,
            colname=field,
            priority=priority,
        )
    )
    await session.flush()
    await refresh_resource_states(session, [rid])
    return pk


class TestCreateResourceActionIntegration:
    """Integration tests for resource_actions.create() with real database."""

    @pytest.mark.anyio
    async def test_creates_resource_with_minimal_payload(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
        og_create_res_fact: ResourceCreateFactory,
    ):
        resource_in = og_create_res_fact()

        result = await resource_actions.create(
            session=seeded_integration_session,
            user=test_user,
            resource=resource_in,
        )

        assert result.id is not None

        db_resource = await seeded_integration_session.get(ResourceModel, result.id)
        assert db_resource is not None

    @pytest.mark.anyio
    async def test_creates_resource_with_label(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
        og_create_res_fact: ResourceCreateFactory,
    ):
        resource_in = og_create_res_fact(name="Test Label")

        result = await resource_actions.create(
            session=seeded_integration_session,
            user=test_user,
            resource=resource_in,
        )

        assert result.id is not None
        assert result.view is not None
        assert result.view.name == "Test Label"

        db_resource = await seeded_integration_session.get(ResourceModel, result.id)
        assert db_resource is not None
        # DB ResourceModel may store `.name`; tolerate either while refactor settles.
        assert getattr(db_resource, "name", None) in (None, "Test Label")


class TestGetResourceActionIntegration:
    """Integration tests for resource_actions.get() with real database."""

    @pytest.mark.anyio
    async def test_get_returns_resource(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
        og_create_res_fact: ResourceCreateFactory,
    ):
        res = og_create_res_fact(name="Get Test")
        created = await resource_actions.create(
            session=seeded_integration_session,
            user=test_user,
            resource=res,
        )

        result = await resource_actions.get(
            session=seeded_integration_session,
            id=created.id,
        )

        assert result.id == created.id
        assert result.view is not None
        assert result.view.name == "Get Test"

    @pytest.mark.anyio
    async def test_get_nonexistent_raises_404(
        self,
        seeded_integration_session: AsyncSession,
    ):
        with pytest.raises(HTTPException) as exc_info:
            await resource_actions.get(
                session=seeded_integration_session,
                id=99999,
            )
        assert exc_info.value.status_code == 404


class TestGetResolvedResourceAction:
    """resource_actions.get_resolved() follows repoints to the terminal resource."""

    @pytest.mark.anyio
    async def test_resolves_multi_hop_chain_to_root(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        # Build the chain root-first so each repointed_to target already exists:
        # A -> C -> F -> J, each a distinct row carrying its own data. Only J is
        # a root (repointed_to is None). Three hops, not two: a 2-hop chain can
        # pass an implementation that only handles one extra level.
        session = seeded_integration_session
        j = await _create_resource_with_sources(
            session, test_user, {"source": "osm", "name": "Root J", "country": "USA"}
        )
        f = await _create_resource_with_sources(
            session,
            test_user,
            {"source": "osm", "name": "Mid F", "country": "USA"},
            repointed_to=j,
        )
        c = await _create_resource_with_sources(
            session,
            test_user,
            {"source": "osm", "name": "Mid C", "country": "USA"},
            repointed_to=f,
        )
        a = await _create_resource_with_sources(
            session,
            test_user,
            {"source": "osm", "name": "Leaf A", "country": "USA"},
            repointed_to=c,
        )

        # Every non-root id in the chain resolves to J with J's real data.
        for origin in (a, c, f):
            resolved = await resource_actions.get_resolved(session, origin)
            assert resolved.id == j
            assert resolved.view is not None
            assert resolved.view.name == "Root J"

    @pytest.mark.anyio
    async def test_non_repointed_returns_self(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        session = seeded_integration_session
        rid = await _create_resource_with_sources(
            session, test_user, {"source": "osm", "name": "Live", "country": "USA"}
        )

        resolved = await resource_actions.get_resolved(session, rid)

        assert resolved.id == rid
        assert resolved.view is not None
        assert resolved.view.name == "Live"

    @pytest.mark.anyio
    async def test_nonexistent_raises_404(
        self,
        seeded_integration_session: AsyncSession,
    ):
        with pytest.raises(HTTPException) as exc_info:
            await resource_actions.get_resolved(
                session=seeded_integration_session, id=99999
            )
        assert exc_info.value.status_code == 404

    @pytest.mark.anyio
    async def test_broken_chain_raises_404_not_500(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
        monkeypatch,
    ):
        # Defensive: an unresolvable repoint chain (corrupt data, impossible under
        # current invariants) must surface as a 404, not an unhandled
        # ResourceNotFoundError that FastAPI turns into a 500.
        session = seeded_integration_session
        root_id = await _create_resource_with_sources(
            session, test_user, {"source": "osm", "name": "Root", "country": "USA"}
        )
        old_id = await _create_resource_with_sources(
            session,
            test_user,
            {"source": "osm", "name": "Old", "country": "USA"},
            repointed_to=root_id,
        )

        async def _boom(self, _session):
            raise ResourceNotFoundError("no root")

        monkeypatch.setattr(ResourceModel, "get_root", _boom)

        with pytest.raises(HTTPException) as exc_info:
            await resource_actions.resolve_root_id(session, old_id)
        assert exc_info.value.status_code == 404


class TestResourceQueryAction:
    """Integration tests for resource_actions.query() and count()."""

    @pytest.fixture
    async def seeded_resources(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
        og_create_res_fact: ResourceCreateFactory,
    ):
        """Create 3 resources for query tests."""
        for name in ["Alpha", "Bravo", "Charlie"]:
            await resource_actions.create(
                session=seeded_integration_session,
                user=test_user,
                resource=og_create_res_fact(name=name),
            )

    @pytest.mark.anyio
    @pytest.mark.parametrize(
        "params_kwargs, expected_count",
        [
            pytest.param(
                {"page": 1, "page_size": 2},
                2,
                id="first-page",
            ),
            pytest.param(
                {"page": 2, "page_size": 2},
                1,
                id="offset-past-partial",
            ),
            pytest.param(
                {"page": 50, "page_size": 10},
                0,
                id="offset-past-end",
            ),
        ],
    )
    async def test_query_pagination(
        self,
        seeded_integration_session: AsyncSession,
        seeded_resources,
        params_kwargs: dict,
        expected_count: int,
    ):
        params = _QueryParams(**params_kwargs)
        items, total = await resource_actions.query(seeded_integration_session, params)
        assert total == 3
        assert len(items) == expected_count

    @pytest.mark.anyio
    async def test_items_have_data_and_provenance(
        self,
        seeded_integration_session: AsyncSession,
        seeded_resources,
    ):
        """List items include coalesced data and provenance dict."""
        params = _QueryParams(page=1, page_size=10)
        items, _ = await resource_actions.query(seeded_integration_session, params)
        assert len(items) > 0
        for item in items:
            assert item.id is not None
            assert item.data is not None
            assert isinstance(item.provenance, dict)

    @pytest.mark.anyio
    async def test_source_param_is_ignored_resources_not_source_gated(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        """``params.source`` is ignored: resources are not source-gated.

        The universe is membership-derived (only licensing narrows it), so a
        ``source=['osm']`` filter does not exclude resources lacking a gem
        membership, and coalescing still resolves the full-priority winner.
        """
        included_id = await _create_resource_with_sources(
            seeded_integration_session,
            test_user,
            {"source": "ghgrp", "name": "RMI Name", "country": "USA"},
            {"source": "osm", "name": "GEM Name", "country": "USA"},
        )
        only_rmi_id = await _create_resource_with_sources(
            seeded_integration_session,
            test_user,
            {"source": "ghgrp", "name": "Only RMI", "country": "USA"},
        )

        params = _QueryParams(source=["osm"], page=1, page_size=10)
        items, total = await resource_actions.query(seeded_integration_session, params)

        # Both resources appear -- source is not a resource-level filter.
        assert total == 2
        assert {item.id for item in items} == {included_id, only_rmi_id}

        # The rmi+gem resource still coalesces the rmi-priority winner.
        included = next(item for item in items if item.id == included_id)
        assert included.data.name == "RMI Name"
        assert included.provenance["name"] == "ghgrp"

    @pytest.mark.anyio
    async def test_no_redaction_uses_priority_coalesced_scalar_fields(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        resource_id = await _create_resource_with_sources(
            seeded_integration_session,
            test_user,
            {"source": "ghgrp", "name": "RMI Name", "country": None},
            {
                "source": "osm",
                "name": "GEM Name",
                "country": "CAN",
                "operator": "GEM Basin",
            },
            {
                "source": "lmop",
                "name": "WM Name",
                "country": "USA",
                "operator": "WM Basin",
                "owner": "WM Owner",
            },
        )

        params = _QueryParams(page=1, page_size=10)
        items, total = await resource_actions.query(seeded_integration_session, params)

        assert total == 1
        assert [item.id for item in items] == [resource_id]
        assert items[0].data.name == "RMI Name"
        assert items[0].provenance["name"] == "ghgrp"
        assert items[0].data.country == "USA"
        assert items[0].provenance["country"] == "lmop"
        assert items[0].data.operator == "WM Basin"
        assert items[0].provenance["operator"] == "lmop"
        assert items[0].data.owner == "WM Owner"
        assert items[0].provenance["owner"] == "lmop"

    @pytest.mark.anyio
    async def test_empty_string_value_loses_to_lower_priority_nonempty(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        # Highest-priority source (rmi) supplies an empty-string operator. It is
        # dropped on write (empty == unset), so it never becomes a value row and
        # coalescing falls through to the lower-priority non-empty value.
        resource_id = await _create_resource_with_sources(
            seeded_integration_session,
            test_user,
            {"source": "ghgrp", "name": "RMI Name", "country": "USA", "operator": ""},
            {
                "source": "osm",
                "name": "GEM Name",
                "country": "USA",
                "operator": "GEM Basin",
            },
        )

        params = _QueryParams(page=1, page_size=10)
        items, total = await resource_actions.query(seeded_integration_session, params)

        assert total == 1
        assert items[0].data.operator == "GEM Basin"
        assert items[0].provenance["operator"] == "osm"

        # The empty value was never persisted, so the all-sources view lists
        # only gem and its winner-first order agrees with the coalesced winner.
        values = await resource_actions.field_source_values(
            seeded_integration_session, resource_id, "operator"
        )
        assert [v.source for v in values] == ["osm"]

    @pytest.mark.anyio
    async def test_empty_string_value_row_rejected_by_db_constraint(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        # Defense in depth: even if a caller bypasses the write-path skip, the
        # DB refuses to persist an empty-string value row.
        source = make_source_model(
            source="ghgrp", created_by_id=test_user.id, name="RMI Name"
        )
        seeded_integration_session.add(source)
        await seeded_integration_session.flush()

        empty = FacilitySourceValueModel.from_attribute("operator", "")
        empty.source_pk = source.id
        seeded_integration_session.add(empty)

        with pytest.raises(IntegrityError):
            await seeded_integration_session.flush()
        await seeded_integration_session.rollback()

    @pytest.mark.anyio
    async def test_licensed_sources_none_returns_all(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        """``licensed_sources=None`` must be a no-op preserving every membership."""
        resource_id = await _create_resource_with_sources(
            seeded_integration_session,
            test_user,
            {"source": "ghgrp", "name": "RMI Name", "country": "USA"},
            {"source": "osm", "name": "GEM Name", "country": "CAN"},
        )

        params = _QueryParams(page=1, page_size=10)
        items, total = await resource_actions.query(
            seeded_integration_session, params, licensed_sources=None
        )

        assert total == 1
        assert [item.id for item in items] == [resource_id]
        assert items[0].data.name == "RMI Name"
        assert items[0].provenance["name"] == "ghgrp"

    @pytest.mark.anyio
    async def test_unlicensed_source_falls_through_to_lower_priority_source(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        resource_id = await _create_resource_with_sources(
            seeded_integration_session,
            test_user,
            {"source": "lmop", "name": "WoodMac Name", "country": "USA"},
            {"source": "llm", "name": "LLM Name", "country": "USA"},
        )

        params = _QueryParams(page=1, page_size=10)
        items, total = await resource_actions.query(
            seeded_integration_session,
            params,
            licensed_sources=_PUBLIC,
        )

        assert total == 1
        assert [item.id for item in items] == [resource_id]
        assert items[0].data.name == "LLM Name"
        assert items[0].provenance["name"] == "llm"


class TestResourceUniverseAndNarrowing:
    """Membership-derived universe, source-ignoring, and pivot-narrowing proofs."""

    @pytest.mark.anyio
    async def test_source_param_ignored_across_multiple_keys(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        """``params.source`` never narrows the resource universe, any key(s)."""
        gem_id = await _create_resource_with_sources(
            seeded_integration_session,
            test_user,
            {"source": "osm", "name": "Gem", "country": "USA"},
        )
        wm_id = await _create_resource_with_sources(
            seeded_integration_session,
            test_user,
            {"source": "lmop", "name": "WM", "country": "USA"},
        )
        rmi_id = await _create_resource_with_sources(
            seeded_integration_session,
            test_user,
            {"source": "ghgrp", "name": "RMI", "country": "USA"},
        )

        # A source filter naming a key none of them have still returns all three.
        params = _QueryParams(source=["llm"], page=1, page_size=10)
        items, total = await resource_actions.query(seeded_integration_session, params)
        assert total == 3
        assert {item.id for item in items} == {gem_id, wm_id, rmi_id}

        # An explicit subset is equally ignored.
        params = _QueryParams(source=["osm"], page=1, page_size=10)
        _, total = await resource_actions.query(seeded_integration_session, params)
        assert total == 3

    @pytest.mark.anyio
    async def test_all_null_source_resource_appears_as_null_shell(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        """A resource whose only source has all-null attributes still appears.

        It emits zero coalesced rows but is membership-derived, so it is counted
        and hydrated as a null-shell.
        """
        resource_id = await _create_resource_with_sources(
            seeded_integration_session,
            test_user,
            {"source": "osm"},
        )

        params = _QueryParams(page=1, page_size=10)
        items, total = await resource_actions.query(seeded_integration_session, params)

        assert total == 1
        assert [item.id for item in items] == [resource_id]
        assert items[0].data.name is None
        assert items[0].data.country is None
        assert items[0].provenance["name"] is None

    @pytest.mark.anyio
    async def test_filter_by_basin_narrows(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        """operator filter proves operator is pivoted and filtered on coalesced values."""
        permian_id = await _create_resource_with_sources(
            seeded_integration_session,
            test_user,
            {"source": "osm", "name": "A", "country": "USA", "operator": "Permian"},
        )
        await _create_resource_with_sources(
            seeded_integration_session,
            test_user,
            {"source": "osm", "name": "B", "country": "USA", "operator": "Neuquen"},
        )

        params = _QueryParams(operator=["Permian"], page=1, page_size=10)
        items, total = await resource_actions.query(seeded_integration_session, params)

        assert total == 1
        assert [item.id for item in items] == [permian_id]
        assert items[0].data.operator == "Permian"

    @pytest.mark.anyio
    async def test_filter_by_multiple_countries_returns_all_of_them(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        """Several values for one filter are OR'd, not silently narrowed to one."""
        nor_id = await _create_resource_with_sources(
            seeded_integration_session,
            test_user,
            {"source": "osm", "name": "N", "country": "NOR", "operator": "North Sea"},
        )
        sau_id = await _create_resource_with_sources(
            seeded_integration_session,
            test_user,
            {"source": "osm", "name": "S", "country": "SAU", "operator": "Arabian"},
        )
        await _create_resource_with_sources(
            seeded_integration_session,
            test_user,
            {"source": "osm", "name": "U", "country": "USA", "operator": "Permian"},
        )

        params = _QueryParams(country=["NOR", "SAU"], page=1, page_size=10)
        items, total = await resource_actions.query(seeded_integration_session, params)

        assert total == 2
        assert {item.id for item in items} == {nor_id, sau_id}

    @pytest.mark.anyio
    async def test_empty_filter_list_does_not_narrow(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        """An empty list means "no filter", never "match nothing" (IN () matches none)."""
        await _create_resource_with_sources(
            seeded_integration_session,
            test_user,
            {"source": "osm", "name": "N", "country": "NOR"},
        )

        params = _QueryParams(country=[], page=1, page_size=10)
        _, total = await resource_actions.query(seeded_integration_session, params)

        assert total == 1

    @pytest.mark.anyio
    async def test_sort_by_discovery_year_numeric_nulls_last(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        """opening_year sorts numerically (from value_num) with NULLs last."""
        y2000 = await _create_resource_with_sources(
            seeded_integration_session,
            test_user,
            {"source": "osm", "name": "C", "country": "USA", "opening_year": 2000},
        )
        y1990 = await _create_resource_with_sources(
            seeded_integration_session,
            test_user,
            {"source": "osm", "name": "A", "country": "USA", "opening_year": 1990},
        )
        ynull = await _create_resource_with_sources(
            seeded_integration_session,
            test_user,
            {"source": "osm", "name": "B", "country": "USA"},
        )

        params = _QueryParams(
            sort_by="opening_year", sort_order="asc", page=1, page_size=10
        )
        items, total = await resource_actions.query(seeded_integration_session, params)

        assert total == 3
        assert [item.id for item in items] == [y1990, y2000, ynull]
        assert [item.data.opening_year for item in items] == [1990, 2000, None]

    @pytest.mark.anyio
    async def test_empty_involved_returns_all_active_ordered_by_id(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        """sort_by=id, no q/filters: no pivot at all, all active resources by id."""
        ids = [
            await _create_resource_with_sources(
                seeded_integration_session,
                test_user,
                {"source": "osm", "name": name, "country": "USA"},
            )
            for name in ["Zeta", "Alpha", "Mu"]
        ]

        params = _QueryParams(sort_by="id", page=1, page_size=10)
        items, total = await resource_actions.query(seeded_integration_session, params)

        assert total == 3
        assert [item.id for item in items] == sorted(ids)

    @pytest.mark.anyio
    async def test_sort_by_id_and_resource_id_honor_sort_order(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        """On resources, both id and resource_id are real id-sorts with direction."""
        ids = [
            await _create_resource_with_sources(
                seeded_integration_session,
                test_user,
                {"source": "osm", "name": name, "country": "USA"},
            )
            for name in ["A", "B", "C"]
        ]
        ascending = sorted(ids)

        items, _ = await resource_actions.query(
            seeded_integration_session,
            _QueryParams(sort_by="id", sort_order="desc", page_size=10),
        )
        assert [i.id for i in items] == list(reversed(ascending))

        items, _ = await resource_actions.query(
            seeded_integration_session,
            _QueryParams(sort_by="resource_id", sort_order="asc", page_size=10),
        )
        assert [i.id for i in items] == ascending

        items, _ = await resource_actions.query(
            seeded_integration_session,
            _QueryParams(sort_by="resource_id", sort_order="desc", page_size=10),
        )
        assert [i.id for i in items] == list(reversed(ascending))

    @pytest.mark.anyio
    async def test_query_hydration_round_trips_constant_in_page_size(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        """query hydrates in constant round-trips, independent of page size (no N+1)."""
        for name in ["A", "B", "C", "D"]:
            await _create_resource_with_sources(
                seeded_integration_session,
                test_user,
                {"source": "osm", "name": name, "country": "USA"},
            )
        sync_engine = seeded_integration_session.bind.sync_engine

        async def _count(page_size):
            executions = 0

            def _inc(conn, cursor, statement, parameters, context, executemany):
                nonlocal executions
                executions += 1

            event.listen(sync_engine, "before_cursor_execute", _inc)
            try:
                items, _ = await resource_actions.query(
                    seeded_integration_session,
                    _QueryParams(page=1, page_size=page_size),
                )
            finally:
                event.remove(sync_engine, "before_cursor_execute", _inc)
            return executions, items

        one_count, _ = await _count(1)
        all_count, all_items = await _count(10)

        # No N+1: a 4-row page costs the same round-trips as a 1-row page.
        assert one_count == all_count
        # Small constant: ids + count + source/priority join + selectin values.
        assert all_count <= 5
        assert len(all_items) == 4


class TestResourceFilterOptionsAction:
    """Integration tests for resource_actions.filter_options()."""

    @pytest.mark.anyio
    async def test_returns_distinct_sorted_coalesced_values(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        await _create_resource_with_sources(
            seeded_integration_session,
            test_user,
            {"source": "ghgrp", "country": None},
            {"source": "osm", "country": "CAN"},
        )
        await _create_resource_with_sources(
            seeded_integration_session,
            test_user,
            {"source": "ghgrp", "country": "USA"},
            {"source": "llm", "country": "GBR"},
        )
        await _create_resource_with_sources(
            seeded_integration_session,
            test_user,
            {"source": "ghgrp", "country": ""},
        )
        await _create_resource_with_sources(
            seeded_integration_session,
            test_user,
            {"source": "ghgrp", "country": None},
        )

        options = await resource_actions.filter_options(
            seeded_integration_session, FacilityFilterParams()
        )

        assert options["country"] == ["CAN", "USA"]

    @pytest.mark.anyio
    async def test_honors_licensed_sources_after_coalescing(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        await _create_resource_with_sources(
            seeded_integration_session,
            test_user,
            {"source": "lmop", "country": None},
            {"source": "osm", "country": "CAN"},
        )
        await _create_resource_with_sources(
            seeded_integration_session,
            test_user,
            {"source": "lmop", "country": "USA"},
        )

        options = await resource_actions.filter_options(
            seeded_integration_session,
            FacilityFilterParams(),
            licensed_sources=_PUBLIC,
        )

        assert options["country"] == ["CAN"]

    @pytest.mark.anyio
    async def test_licensing_promotes_next_priority_value(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        """Dropping the winning source's license promotes the runner-up value,
        rather than blanking the field.
        """
        await _create_resource_with_sources(
            seeded_integration_session,
            test_user,
            {"source": "lmop", "country": "USA"},
            {"source": "osm", "country": "CAN"},
        )

        with_wm = await resource_actions.filter_options(
            seeded_integration_session,
            FacilityFilterParams(),
            licensed_sources=_PUBLIC_AND_WM,
        )
        assert with_wm["country"] == ["USA"]

        without_wm = await resource_actions.filter_options(
            seeded_integration_session,
            FacilityFilterParams(),
            licensed_sources=_PUBLIC,
        )
        assert without_wm["country"] == ["CAN"]

    @pytest.mark.anyio
    async def test_excludes_inactive_memberships(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        await _create_resource_with_sources(
            seeded_integration_session,
            test_user,
            {"source": "ghgrp", "country": "USA"},
        )
        inactive_id = await _create_resource_with_sources(
            seeded_integration_session,
            test_user,
            {"source": "ghgrp", "country": "CAN"},
        )

        inactive_membership = await seeded_integration_session.scalar(
            select(MembershipModel).where(MembershipModel.resource_id == inactive_id)
        )
        assert inactive_membership is not None
        inactive_membership.status = MembershipStatus.INACTIVE
        await seeded_integration_session.flush()
        await refresh_resource_states(seeded_integration_session, [inactive_id])

        options = await resource_actions.filter_options(
            seeded_integration_session, FacilityFilterParams()
        )

        assert options["country"] == ["USA"]

    @pytest.mark.anyio
    async def test_returns_every_field_including_empty_ones(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        await _create_resource_with_sources(
            seeded_integration_session,
            test_user,
            {"source": "ghgrp", "country": "USA"},
        )

        options = await resource_actions.filter_options(
            seeded_integration_session, FacilityFilterParams()
        )

        assert set(options.keys()) == set(FILTER_OPTION_FIELDS)
        assert options["country"] == ["USA"]
        assert options["facility_status"] == []
        assert options["operator"] == []

    @pytest.mark.anyio
    async def test_returns_each_field_from_one_pass(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        await _create_resource_with_sources(
            seeded_integration_session,
            test_user,
            {
                "source": "ghgrp",
                "country": "USA",
                "owner": "Texas",
                "operator": "Permian",
                "facility_type": "Dumpsite",
            },
        )
        await _create_resource_with_sources(
            seeded_integration_session,
            test_user,
            {
                "source": "osm",
                "country": "CAN",
                "owner": "Alberta",
                "operator": "Texas",
            },
        )

        options = await resource_actions.filter_options(
            seeded_integration_session, FacilityFilterParams()
        )

        assert options["country"] == ["CAN", "USA"]
        assert options["owner"] == ["Alberta", "Texas"]
        assert options["operator"] == ["Permian", "Texas"]
        assert options["facility_type"] == ["Dumpsite"]

    @pytest.mark.anyio
    async def test_only_unlicensed_selected_sources_still_return_resource(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        resource_id = await _create_resource_with_sources(
            seeded_integration_session,
            test_user,
            {"source": "lmop", "name": "Hidden Name", "country": "USA"},
        )

        params = _QueryParams(page=1, page_size=10)
        items, total = await resource_actions.query(
            seeded_integration_session,
            params,
            licensed_sources=_PUBLIC,
        )

        assert total == 1
        assert [item.id for item in items] == [resource_id]
        assert items[0].data.name is None
        assert items[0].data.country is None
        assert items[0].data.owner is None
        assert items[0].data.operator is None
        assert items[0].provenance["name"] is None
        assert items[0].provenance["country"] is None
        assert items[0].provenance["owner"] is None
        assert items[0].provenance["operator"] is None

    @pytest.mark.anyio
    async def test_filters_apply_to_final_coalesced_values_after_licensing(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        resource_id = await _create_resource_with_sources(
            seeded_integration_session,
            test_user,
            {
                "source": "lmop",
                "name": "State Test",
                "country": "USA",
                "owner": "New Mexico",
            },
            {
                "source": "osm",
                "name": "State Test",
                "country": "USA",
                "owner": "Texas",
            },
        )

        params = _QueryParams(owner=["Texas"], page=1, page_size=10)
        items, total = await resource_actions.query(seeded_integration_session, params)

        assert total == 0
        assert items == []

        items, total = await resource_actions.query(
            seeded_integration_session,
            params,
            licensed_sources=_PUBLIC,
        )

        assert total == 1
        assert [item.id for item in items] == [resource_id]
        assert items[0].data.owner == "Texas"
        assert items[0].provenance["owner"] == "osm"

    @pytest.mark.anyio
    async def test_count_is_after_licensed_coalesced_filter_before_pagination(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        await _create_resource_with_sources(
            seeded_integration_session,
            test_user,
            {"source": "lmop", "name": "Hidden", "country": "USA"},
            {"source": "osm", "name": "Target Alpha", "country": "USA"},
        )
        await _create_resource_with_sources(
            seeded_integration_session,
            test_user,
            {"source": "osm", "name": "Target Bravo", "country": "USA"},
        )
        await _create_resource_with_sources(
            seeded_integration_session,
            test_user,
            {"source": "osm", "name": "Other", "country": "USA"},
        )

        params = _QueryParams(q="Target", page=1, page_size=1)
        items, total = await resource_actions.query(
            seeded_integration_session,
            params,
            licensed_sources=_PUBLIC,
        )

        assert total == 2
        assert len(items) == 1
        assert items[0].data.name == "Target Alpha"

    @pytest.mark.anyio
    async def test_sort_uses_final_values_nulls_last_and_id_tiebreak(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        null_id = await _create_resource_with_sources(
            seeded_integration_session,
            test_user,
            {"source": "osm", "name": None, "country": "USA"},
        )
        bravo_id = await _create_resource_with_sources(
            seeded_integration_session,
            test_user,
            {"source": "osm", "name": "Bravo", "country": "USA"},
        )
        alpha_one_id = await _create_resource_with_sources(
            seeded_integration_session,
            test_user,
            {"source": "osm", "name": "Alpha", "country": "USA"},
        )
        alpha_two_id = await _create_resource_with_sources(
            seeded_integration_session,
            test_user,
            {"source": "osm", "name": "Alpha", "country": "USA"},
        )

        params = _QueryParams(sort_by="name", page=1, page_size=10)
        items, total = await resource_actions.query(seeded_integration_session, params)

        assert total == 4
        assert [item.id for item in items] == [
            alpha_one_id,
            alpha_two_id,
            bravo_id,
            null_id,
        ]

    @pytest.mark.anyio
    async def test_repointed_resources_are_excluded(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        root_id = await _create_resource_with_sources(
            seeded_integration_session,
            test_user,
            {"source": "osm", "name": "Root", "country": "USA"},
        )
        await _create_resource_with_sources(
            seeded_integration_session,
            test_user,
            {"source": "osm", "name": "Repointed", "country": "USA"},
            repointed_to=root_id,
        )

        params = _QueryParams(page=1, page_size=10)
        items, total = await resource_actions.query(seeded_integration_session, params)

        assert total == 1
        assert [item.id for item in items] == [root_id]


class TestResourceFilterOptionsCascade:
    """Options offered for one field reflect the *other* fields' selections."""

    async def _seed_two_countries(
        self,
        session: AsyncSession,
        user: User,
    ) -> None:
        await _create_resource_with_sources(
            session,
            user,
            {
                "source": "osm",
                "name": "Canadian field",
                "country": "CAN",
                "owner": "Alberta",
                "operator": "Western Canadian",
            },
        )
        await _create_resource_with_sources(
            session,
            user,
            {
                "source": "osm",
                "name": "American field",
                "country": "USA",
                "owner": "Alaska",
                "operator": "North Slope",
            },
        )

    @pytest.mark.anyio
    async def test_country_narrows_state_province(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        await self._seed_two_countries(seeded_integration_session, test_user)

        options = await resource_actions.filter_options(
            seeded_integration_session, FacilityFilterParams(country=["CAN"])
        )

        assert options["owner"] == ["Alberta"]
        assert options["operator"] == ["Western Canadian"]

    @pytest.mark.anyio
    async def test_state_province_narrows_country(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        """The reverse direction: picking a province narrows Country."""
        await self._seed_two_countries(seeded_integration_session, test_user)

        options = await resource_actions.filter_options(
            seeded_integration_session,
            FacilityFilterParams(owner=["Alberta"]),
        )

        assert options["country"] == ["CAN"]

    @pytest.mark.anyio
    async def test_basin_spanning_two_countries_keeps_both(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        """Narrowing is by reachability, not by a one-to-one hierarchy."""
        await _create_resource_with_sources(
            seeded_integration_session,
            test_user,
            {"source": "osm", "country": "CAN", "operator": "Williston"},
        )
        await _create_resource_with_sources(
            seeded_integration_session,
            test_user,
            {"source": "osm", "country": "USA", "operator": "Williston"},
        )
        await _create_resource_with_sources(
            seeded_integration_session,
            test_user,
            {"source": "osm", "country": "NOR", "operator": "North Sea"},
        )

        options = await resource_actions.filter_options(
            seeded_integration_session, FacilityFilterParams(operator=["Williston"])
        )

        assert options["country"] == ["CAN", "USA"]

    @pytest.mark.anyio
    async def test_field_is_narrowed_by_its_own_selection(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        """Every field answers for the query as given, its own selection included.

        Keeping a multi-select's un-ticked values on offer is the frontend's job:
        it holds the options from before the selection and compares them with
        this response.
        """
        await self._seed_two_countries(seeded_integration_session, test_user)

        options = await resource_actions.filter_options(
            seeded_integration_session, FacilityFilterParams(country=["CAN"])
        )

        assert options["country"] == ["CAN"]

    @pytest.mark.anyio
    async def test_multi_select_unions_the_other_fields(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        """Two countries ticked -> the other fields offer both countries' values."""
        await self._seed_two_countries(seeded_integration_session, test_user)

        options = await resource_actions.filter_options(
            seeded_integration_session,
            FacilityFilterParams(country=["CAN", "USA"]),
        )

        assert options["owner"] == ["Alaska", "Alberta"]

    @pytest.mark.anyio
    async def test_search_term_cascades_into_every_field(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        await self._seed_two_countries(seeded_integration_session, test_user)

        options = await resource_actions.filter_options(
            seeded_integration_session, FacilityFilterParams(q="Canadian")
        )

        assert options["country"] == ["CAN"]
        assert options["owner"] == ["Alberta"]

    @pytest.mark.anyio
    async def test_search_term_is_not_self_excluded(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        """``q`` is never a branch target, so it narrows even the fields it
        matches on. ``operator`` is searchable, so a term matching only the Canadian
        operator must still leave Basin showing that one value alone."""
        await self._seed_two_countries(seeded_integration_session, test_user)

        options = await resource_actions.filter_options(
            seeded_integration_session, FacilityFilterParams(q="Western Canadian")
        )

        assert options["operator"] == ["Western Canadian"]

    @pytest.mark.anyio
    async def test_unfiltered_params_offer_every_value(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        """No filters set -> the pre-cascade behaviour, every reachable value."""
        await self._seed_two_countries(seeded_integration_session, test_user)

        options = await resource_actions.filter_options(
            seeded_integration_session, FacilityFilterParams()
        )

        assert options["country"] == ["CAN", "USA"]
        assert options["owner"] == ["Alaska", "Alberta"]

    @pytest.mark.anyio
    async def test_excludes_repointed_resources(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        """A merged-away resource's values are not offered."""
        root_id = await _create_resource_with_sources(
            seeded_integration_session,
            test_user,
            {"source": "osm", "country": "USA"},
        )
        await _create_resource_with_sources(
            seeded_integration_session,
            test_user,
            {"source": "osm", "country": "CAN"},
            repointed_to=root_id,
        )

        options = await resource_actions.filter_options(
            seeded_integration_session, FacilityFilterParams()
        )

        assert options["country"] == ["USA"]

    @pytest.mark.anyio
    async def test_cascade_respects_licensed_sources(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        """Filtering on an unlicensed source's value offers nothing elsewhere."""
        await _create_resource_with_sources(
            seeded_integration_session,
            test_user,
            {"source": "lmop", "country": "USA", "operator": "Permian"},
        )

        options = await resource_actions.filter_options(
            seeded_integration_session,
            FacilityFilterParams(country=["USA"]),
            licensed_sources=_PUBLIC,
        )

        assert options["operator"] == []
        assert options["country"] == []


class TestResourcePriorityOverride:
    """A per-field override re-ranks sources, flipping the coalesced winner."""

    async def _seed(self, session, user) -> int:
        # Default priority: wm(2) outranks gem(6), so wm wins by default.
        return await _create_resource_with_sources(
            session,
            user,
            {"source": "osm", "name": "GEM Name", "country": "USA"},
            {"source": "lmop", "name": "WM Name", "country": "CAN"},
        )

    @pytest.mark.anyio
    async def test_override_flips_winner_in_detail_and_list(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        session = seeded_integration_session
        rid = await self._seed(session, test_user)

        # Default: wm wins.
        before = await resource_actions.get(session, rid)
        assert before.view.name == "WM Name"
        assert before.provenance["name"][1] == "lmop"

        # Override gem to top priority for the NAME field of THIS resource only.
        await _override(session, test_user, rid, "osm", "name", priority=0)

        # Detail path reflects the override on name (value + provenance)...
        after = await resource_actions.get(session, rid)
        assert after.view.name == "GEM Name"
        assert after.provenance["name"][1] == "osm"
        # ...but country is a different field with no override, so it still
        # coalesces to wm -- overrides are per-field.
        assert after.view.country == "CAN"
        assert after.provenance["country"][1] == "lmop"

        # List path reflects it too.
        items, _ = await resource_actions.query(session, _QueryParams())
        item = next(i for i in items if i.id == rid)
        assert item.data.name == "GEM Name"
        assert item.provenance["name"] == "osm"

    @pytest.mark.anyio
    async def test_override_is_scoped_to_its_resource(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        session = seeded_integration_session
        overridden = await self._seed(session, test_user)
        untouched = await self._seed(session, test_user)

        await _override(session, test_user, overridden, "osm", "name", priority=0)

        assert (await resource_actions.get(session, overridden)).view.name == "GEM Name"
        # The other resource keeps the default ranking.
        assert (await resource_actions.get(session, untouched)).view.name == "WM Name"


class TestFieldSourceValues:
    """Per-field source-value listing, best-priority first."""

    async def _seed(self, session, user) -> int:
        # wm(2) outranks gem(6) by default; llm has no owner.
        return await _create_resource_with_sources(
            session,
            user,
            {
                "source": "osm",
                "name": "GEM Name",
                "country": "USA",
                "operator": "Alpha",
            },
            {"source": "lmop", "name": "WM Name", "country": "CAN", "operator": "Beta"},
            {"source": "llm", "name": "LLM Name", "country": "GBR"},
        )

    @pytest.mark.anyio
    async def test_lists_values_sorted_by_priority_with_winner_first(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        session = seeded_integration_session
        rid = await self._seed(session, test_user)

        rows = await resource_actions.field_source_values(session, rid, "name")

        # wm(2) < gem(6) < llm(7): winner (wm) first, then in priority order.
        assert [(r.source, r.value) for r in rows] == [
            ("lmop", "WM Name"),
            ("osm", "GEM Name"),
            ("llm", "LLM Name"),
        ]
        assert [r.priority for r in rows] == sorted(r.priority for r in rows)

    @pytest.mark.anyio
    async def test_override_reorders_field_values(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        session = seeded_integration_session
        rid = await self._seed(session, test_user)
        await _override(session, test_user, rid, "osm", "operator", priority=0)

        rows = await resource_actions.field_source_values(session, rid, "operator")

        # gem promoted above wm; llm has no operator so it is omitted.
        assert [(r.source, r.value) for r in rows] == [
            ("osm", "Alpha"),
            ("lmop", "Beta"),
        ]
        # The curated row is flagged; the untouched one is not.
        assert [r.is_override for r in rows] == [True, False]
        # Priority is the 0-based rank position, winner first.
        assert [r.priority for r in rows] == [0, 1]

    @pytest.mark.anyio
    async def test_omits_sources_without_a_value(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        session = seeded_integration_session
        rid = await self._seed(session, test_user)

        rows = await resource_actions.field_source_values(session, rid, "owner")

        assert rows == []

    @pytest.mark.anyio
    async def test_unlicensed_sources_are_excluded(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        session = seeded_integration_session
        rid = await self._seed(session, test_user)

        rows = await resource_actions.field_source_values(
            session, rid, "name", licensed_sources=["osm"]
        )

        assert [r.source for r in rows] == ["osm"]

    @pytest.mark.anyio
    async def test_unknown_field_is_rejected(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        session = seeded_integration_session
        rid = await self._seed(session, test_user)

        with pytest.raises(HTTPException) as exc:
            await resource_actions.field_source_values(session, rid, "not_a_field")
        assert exc.value.status_code == 422

    @pytest.mark.anyio
    async def test_missing_resource_is_404(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        with pytest.raises(HTTPException) as exc:
            await resource_actions.field_source_values(
                seeded_integration_session, 9_999_999, "name"
            )
        assert exc.value.status_code == 404

    @pytest.mark.anyio
    async def test_repointed_resource_resolves_to_root(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        # STIT-418: a merged-away id returns the terminal resource's field
        # sources, matching the redirect on the single-resource read endpoints.
        session = seeded_integration_session
        root_id = await self._seed(session, test_user)
        old_id = await _create_resource_with_sources(
            session,
            test_user,
            {"source": "osm", "name": "Old Shell", "country": "USA"},
            repointed_to=root_id,
        )

        via_old = await resource_actions.field_source_values(session, old_id, "name")
        via_root = await resource_actions.field_source_values(session, root_id, "name")

        assert [(r.source, r.value) for r in via_old] == [
            (r.source, r.value) for r in via_root
        ]
        # It resolves to the root's data, not the old shell's.
        assert ("lmop", "WM Name") in [(r.source, r.value) for r in via_old]


class TestSetFieldSourcePriority:
    """Write path: persist and enforce a curator's per-field source ordering."""

    async def _seed(self, session, user) -> int:
        # wm(2) wins name & operator by default; gem(4) is second.
        return await _create_resource_with_sources(
            session,
            user,
            {"source": "osm", "name": "GEM Name", "operator": "Alpha"},
            {"source": "lmop", "name": "WM Name", "operator": "Beta"},
        )

    @pytest.mark.anyio
    async def test_reorder_flips_winner_detail_and_list(
        self, seeded_integration_session: AsyncSession, test_user: User
    ):
        session = seeded_integration_session
        rid = await self._seed(session, test_user)
        (gem_pk,) = await _source_pks(session, rid, "osm")
        (wm_pk,) = await _source_pks(session, rid, "lmop")

        result = await resource_actions.set_field_source_priority(
            session, test_user, rid, "name", [gem_pk, wm_pk]
        )

        # Returned ranking is winner-first and flags the curated rows.
        assert [(r.source, r.source_id) for r in result] == [
            ("osm", gem_pk),
            ("lmop", wm_pk),
        ]
        assert all(r.is_override for r in result)

        # Detail and list agree on the new coalesced winner.
        detail = await resource_actions.get(session, rid)
        assert detail.view.name == "GEM Name"
        items, _ = await resource_actions.query(session, _QueryParams())
        assert next(i for i in items if i.id == rid).data.name == "GEM Name"

        # operator was not curated -> still wm by default (per-field isolation).
        assert detail.view.operator == "Beta"

    @pytest.mark.anyio
    async def test_noop_when_order_unchanged_writes_nothing(
        self, seeded_integration_session: AsyncSession, test_user: User
    ):
        session = seeded_integration_session
        rid = await self._seed(session, test_user)
        (gem_pk,) = await _source_pks(session, rid, "osm")
        (wm_pk,) = await _source_pks(session, rid, "lmop")

        # wm, gem is already the default order -> no-op, no rows written.
        await resource_actions.set_field_source_priority(
            session, test_user, rid, "name", [wm_pk, gem_pk]
        )

        count = await session.scalar(
            select(func.count()).select_from(FacilityResourceSourcePriority)
        )
        assert count == 0

    @pytest.mark.anyio
    async def test_duplicate_pks_rejected(
        self, seeded_integration_session: AsyncSession, test_user: User
    ):
        session = seeded_integration_session
        rid = await self._seed(session, test_user)
        (wm_pk,) = await _source_pks(session, rid, "lmop")
        with pytest.raises(InvalidActionError):
            await resource_actions.set_field_source_priority(
                session, test_user, rid, "name", [wm_pk, wm_pk]
            )

    @pytest.mark.anyio
    async def test_incomplete_set_rejected(
        self, seeded_integration_session: AsyncSession, test_user: User
    ):
        session = seeded_integration_session
        rid = await self._seed(session, test_user)
        (wm_pk,) = await _source_pks(session, rid, "lmop")
        with pytest.raises(InvalidActionError):
            # gem omitted.
            await resource_actions.set_field_source_priority(
                session, test_user, rid, "name", [wm_pk]
            )

    @pytest.mark.anyio
    async def test_extra_pk_rejected(
        self, seeded_integration_session: AsyncSession, test_user: User
    ):
        session = seeded_integration_session
        rid = await self._seed(session, test_user)
        (gem_pk,) = await _source_pks(session, rid, "osm")
        (wm_pk,) = await _source_pks(session, rid, "lmop")
        with pytest.raises(InvalidActionError):
            await resource_actions.set_field_source_priority(
                session, test_user, rid, "name", [wm_pk, gem_pk, 9_999_999]
            )

    @pytest.mark.anyio
    async def test_unknown_field_rejected(
        self, seeded_integration_session: AsyncSession, test_user: User
    ):
        session = seeded_integration_session
        rid = await self._seed(session, test_user)
        with pytest.raises(HTTPException) as exc:
            await resource_actions.set_field_source_priority(
                session, test_user, rid, "not_a_field", []
            )
        assert exc.value.status_code == 422

    @pytest.mark.anyio
    async def test_missing_resource_is_404(
        self, seeded_integration_session: AsyncSession, test_user: User
    ):
        with pytest.raises(HTTPException) as exc:
            await resource_actions.set_field_source_priority(
                seeded_integration_session, test_user, 9_999_999, "name", []
            )
        assert exc.value.status_code == 404

    @pytest.mark.anyio
    async def test_repointed_resource_rejected(
        self, seeded_integration_session: AsyncSession, test_user: User
    ):
        session = seeded_integration_session
        base = await self._seed(session, test_user)
        repointed = await _create_resource_with_sources(
            session,
            test_user,
            {"source": "osm", "name": "X"},
            repointed_to=base,
        )
        with pytest.raises(ResourceIntegrityError):
            await resource_actions.set_field_source_priority(
                session, test_user, repointed, "name", []
            )

    @pytest.mark.anyio
    async def test_rejects_reorder_without_read_access_to_all_sources(
        self, seeded_integration_session: AsyncSession, test_user: User
    ):
        # Reordering rewrites the field's whole override set, so a caller not
        # licensed to read every source must be refused -- defense-in-depth behind
        # the route's all-source-read requirement.
        session = seeded_integration_session
        rid = await self._seed(session, test_user)
        (gem_pk,) = await _source_pks(session, rid, "osm")
        (wm_pk,) = await _source_pks(session, rid, "lmop")
        with pytest.raises(InvalidActionError):
            await resource_actions.set_field_source_priority(
                session,
                test_user,
                rid,
                "name",
                [gem_pk, wm_pk],
                licensed_sources={"osm", "lmop"},  # not the full source set
            )

    @pytest.mark.anyio
    async def test_new_source_ranks_last_after_curation(
        self, seeded_integration_session: AsyncSession, test_user: User
    ):
        session = seeded_integration_session
        rid = await self._seed(session, test_user)
        (gem_pk,) = await _source_pks(session, rid, "osm")
        (wm_pk,) = await _source_pks(session, rid, "lmop")

        await resource_actions.set_field_source_priority(
            session, test_user, rid, "name", [gem_pk, wm_pk]
        )

        # A source added AFTER curation has no override row for the field, so it
        # lands in the default tier and ranks last -- even though rmi has the best
        # global default priority (1).
        rmi_pk = await _add_source(
            session, test_user, rid, source="ghgrp", name="RMI Name"
        )

        rows = await resource_actions.field_source_values(session, rid, "name")
        assert [(r.source, r.source_id) for r in rows] == [
            ("osm", gem_pk),
            ("lmop", wm_pk),
            ("ghgrp", rmi_pk),
        ]
        # The coalesced winner is still the curated gem, not the newer rmi.
        assert (await resource_actions.get(session, rid)).view.name == "GEM Name"


class TestResourceDetailCoalescing:
    """Detail-path (``resource_actions.get``) coalescing behavior.

    Characterizes the per-resource detail contract so it survives the move from
    the SQL window-function CTE to in-memory coalescing over already-loaded
    source data. Provenance on the detail path is the ``(value, source,
    source_pk)`` tuple shape.
    """

    @pytest.mark.anyio
    async def test_duplicate_same_source_records_lowest_source_pk_wins(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        """Two active records of the same source: the lowest source_pk wins.

        Both rmi records share priority and source key, so the tiebreak is the
        source_pk; the first-created (lower id) record is the winner.
        """
        session = seeded_integration_session
        rid = await _create_resource_with_sources(
            session,
            test_user,
            {"source": "ghgrp", "name": "RMI First", "country": "USA"},
            {"source": "ghgrp", "name": "RMI Second", "country": "CAN"},
        )

        result = await resource_actions.get(session, rid)

        assert result.view.name == "RMI First"
        assert result.view.country == "USA"
        assert result.provenance["name"][0] == "RMI First"
        assert result.provenance["name"][1] == "ghgrp"

    @pytest.mark.anyio
    async def test_repointed_resource_with_active_membership_is_null_shell(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        """A repointed resource coalesces to a null-shell, repointed_to populated.

        Even with an active membership carrying values, a repointed resource
        contributes no coalesced values; ``repointed_to`` carries its target.
        """
        session = seeded_integration_session
        root_id = await _create_resource_with_sources(
            session,
            test_user,
            {"source": "ghgrp", "name": "Root", "country": "USA"},
        )
        repointed_id = await _create_resource_with_sources(
            session,
            test_user,
            {"source": "osm", "name": "Repointed Name", "country": "CAN"},
            repointed_to=root_id,
        )

        result = await resource_actions.get(session, repointed_id)

        assert result.repointed_to == root_id
        assert result.view.name is None
        assert result.view.country is None
        assert result.provenance["name"] is None
        assert result.provenance["country"] is None

    @pytest.mark.anyio
    async def test_unlicensed_higher_priority_source_falls_through_in_detail(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        """An unlicensed higher-priority source falls through to the next licensed.

        rmi outranks gem by default, but licensing only gem/wm/llm drops rmi, so
        the gem value wins in the detail view and provenance.
        """
        session = seeded_integration_session
        rid = await _create_resource_with_sources(
            session,
            test_user,
            {"source": "ghgrp", "name": "RMI Name", "country": "USA"},
            {"source": "osm", "name": "GEM Name", "country": "CAN"},
        )

        result = await resource_actions.get(
            session, rid, licensed_sources=frozenset({"osm", "lmop", "llm"})
        )

        assert result.view.name == "GEM Name"
        assert result.provenance["name"][1] == "osm"
        assert {s.source for s in result.source_data} == {"osm"}

    @pytest.mark.anyio
    async def test_detail_reconstructs_source_data_from_single_query(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        """Detail builds the winner view *and* raw source_data from one query.

        Both projections come from the same ranked-candidate rows: the winner
        view/provenance (rn == 1) and source_data (all rows, grouped by source,
        best-priority first). Each source keeps its own per-field values.
        """
        session = seeded_integration_session
        rid = await _create_resource_with_sources(
            session,
            test_user,
            {"source": "ghgrp", "name": "RMI Name", "country": "USA"},
            {"source": "osm", "name": "GEM Name", "operator": "GEM Basin"},
        )

        result = await resource_actions.get(session, rid)

        # Winner view: rmi outranks gem for shared fields; gem fills operator.
        assert result.view.name == "RMI Name"
        assert result.view.country == "USA"
        assert result.view.operator == "GEM Basin"
        assert result.provenance["operator"][1] == "osm"

        # source_data: both sources, best-priority first, each with its own values.
        assert [s.source for s in result.source_data] == ["ghgrp", "osm"]
        by_source = {s.source: s for s in result.source_data}
        assert by_source["ghgrp"].name == "RMI Name"
        assert by_source["ghgrp"].operator is None
        assert by_source["osm"].operator == "GEM Basin"
        assert by_source["osm"].country is None

    @pytest.mark.anyio
    async def test_detail_hydration_round_trips_constant_in_source_count(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        """get() costs a fixed number of round-trips regardless of source count.

        The view + source_data come from a single ranked query (no separate
        source-listing query, no per-source N+1), so a 4-source resource costs
        the same as a 1-source one.
        """
        one = await _create_resource_with_sources(
            seeded_integration_session,
            test_user,
            {"source": "osm", "name": "Only GEM", "country": "USA"},
        )
        many = await _create_resource_with_sources(
            seeded_integration_session,
            test_user,
            *[
                {"source": src, "name": f"{src} Name", "country": "USA"}
                for src in ("ghgrp", "osm", "lmop", "llm")
            ],
        )
        sync_engine = seeded_integration_session.bind.sync_engine

        async def _count(rid):
            executions = 0

            def _inc(conn, cursor, statement, parameters, context, executemany):
                nonlocal executions
                executions += 1

            event.listen(sync_engine, "before_cursor_execute", _inc)
            try:
                await resource_actions.get(seeded_integration_session, rid)
            finally:
                event.remove(sync_engine, "before_cursor_execute", _inc)
            return executions

        assert await _count(one) == await _count(many)


class TestBatchedSourceData:
    """ResourceModel.source_data_by_resource_id groups + licensed-filters."""

    @pytest.mark.anyio
    async def test_groups_by_resource_and_filters_licensed(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        session = seeded_integration_session
        rid_a = await _create_resource_with_sources(
            session,
            test_user,
            {"source": "ghgrp", "name": "A-RMI"},
            {"source": "osm", "name": "A-GEM"},
        )
        rid_b = await _create_resource_with_sources(
            session, test_user, {"source": "lmop", "name": "B-WM"}
        )
        empty = ResourceModel.create(created_by=test_user)
        session.add(empty)
        await session.flush()

        by_id = await ResourceModel.source_data_by_resource_id(
            session, [rid_a, rid_b, empty.id]
        )
        assert {s.source for s, _ in by_id[rid_a]} == {"ghgrp", "osm"}
        assert {s.source for s, _ in by_id[rid_b]} == {"lmop"}
        assert all(isinstance(prio, int) for _, prio in by_id[rid_a])
        assert by_id[empty.id] == []

        licensed = await ResourceModel.source_data_by_resource_id(
            session, [rid_a], licensed_sources=frozenset({"osm"})
        )
        assert {s.source for s, _ in licensed[rid_a]} == {"osm"}


class TestCoalescingEngineParity:
    """The list (read model) and the detail view pick the same winner.

    Exercises all three tiebreak paths at once: an unlicensed higher-priority
    source (dropped), a per-resource priority override, and duplicate
    same-source records (lowest source_pk wins).
    """

    @pytest.mark.anyio
    async def test_list_and_detail_agree_on_coalesced_winner(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        session = seeded_integration_session
        rid = await _create_resource_with_sources(
            session,
            test_user,
            {"source": "waste_atlas", "name": "CCR Name", "country": "MEX"},
            {"source": "lmop", "name": "WM First", "country": "USA"},
            {"source": "lmop", "name": "WM Second", "country": "CAN"},
            {"source": "osm", "name": "GEM Name", "country": "BRA"},
        )
        # Overrides for the NAME field: ccr first (it would win if licensed),
        # then both wm records in source_pk order (WM First < WM Second).
        (ccr_pk,) = await _source_pks(session, rid, "waste_atlas")
        for priority, (source, pk) in enumerate(
            [("waste_atlas", ccr_pk)]
            + [("lmop", pk) for pk in await _source_pks(session, rid, "lmop")]
        ):
            session.add(
                FacilityResourceSourcePriority.create(
                    created_by=test_user,
                    resource_id=rid,
                    source=source,
                    source_pk=pk,
                    colname="name",
                    priority=priority,
                )
            )
        await session.flush()
        await refresh_resource_states(session, [rid])

        # ccr unlicensed -> falls through; among licensed sources the wm
        # override wins, and the lowest source_pk among the duplicate wm
        # records wins.
        licensed = _PUBLIC_AND_WM

        # Detail (Python) winner.
        detail = await resource_actions.get(session, rid, licensed_sources=licensed)
        assert detail.view.name == "WM First"
        assert detail.provenance["name"][1] == "lmop"

        # List (read model): filtering on the detail winner's coalesced name must
        # return the resource, with the same value + provenance.
        params = _QueryParams(name=detail.view.name, page=1, page_size=10)
        items, total = await resource_actions.query(
            session, params, licensed_sources=licensed
        )
        assert total == 1
        assert [i.id for i in items] == [rid]
        assert items[0].data.name == detail.view.name
        assert items[0].provenance["name"] == detail.provenance["name"][1]


class TestMembershipUniqueness:
    """(resource_id, source_pk) is unique; merge collapses a shared source."""

    @staticmethod
    async def _resources_sharing_one_source(
        session: AsyncSession, user: User
    ) -> tuple[int, int, int]:
        """Two resources, each with a membership on the same source record."""
        rid_a = await _create_resource_with_sources(session, user)
        rid_b = await _create_resource_with_sources(session, user)
        source = make_source_model(
            source="osm", created_by_id=user.id, name="Shared", country="USA"
        )
        session.add(source)
        await session.flush()
        # A source may belong to several different resources.
        for rid in (rid_a, rid_b):
            session.add(
                MembershipModel.create(
                    created_by=user, resource_id=rid, source="osm", source_pk=source.id
                )
            )
        await session.flush()
        return rid_a, rid_b, source.id

    @staticmethod
    async def _memberships(session: AsyncSession, rid: int, source_pk: int):
        return (
            await session.scalars(
                select(MembershipModel).where(
                    MembershipModel.resource_id == rid,
                    MembershipModel.source_pk == source_pk,
                )
            )
        ).all()

    @pytest.mark.anyio
    async def test_duplicate_membership_rejected(
        self, seeded_integration_session: AsyncSession, test_user: User
    ):
        session = seeded_integration_session
        rid = await _create_resource_with_sources(
            session, test_user, {"source": "osm", "name": "X", "country": "USA"}
        )
        (pk,) = await _source_pks(session, rid, "osm")
        session.add(
            MembershipModel.create(
                created_by=test_user,
                resource_id=rid,
                source="osm",
                source_pk=pk,
                status=MembershipStatus.INACTIVE,
            )
        )
        with pytest.raises(IntegrityError):
            await session.flush()

    @pytest.mark.anyio
    async def test_merge_collapses_source_shared_by_parents(
        self, seeded_integration_session: AsyncSession, test_user: User
    ):
        session = seeded_integration_session
        rid_a, rid_b, pk = await self._resources_sharing_one_source(session, test_user)

        merged = await resource_actions.apply_resource_merge(
            session, test_user, [rid_a, rid_b]
        )
        await session.flush()

        [target] = await self._memberships(session, merged.id, pk)
        assert target.status == MembershipStatus.ACTIVE
        for rid in (rid_a, rid_b):
            [parent] = await self._memberships(session, rid, pk)
            assert parent.status == MembershipStatus.INACTIVE

    @pytest.mark.anyio
    async def test_merge_target_active_if_any_parent_active(
        self, seeded_integration_session: AsyncSession, test_user: User
    ):
        session = seeded_integration_session
        rid_a, rid_b, pk = await self._resources_sharing_one_source(session, test_user)
        # The earlier (lower id) membership is inactive, the later one active.
        [first] = await self._memberships(session, rid_a, pk)
        first.status = MembershipStatus.INACTIVE
        await session.flush()

        merged = await resource_actions.apply_resource_merge(
            session, test_user, [rid_a, rid_b]
        )
        await session.flush()

        [target] = await self._memberships(session, merged.id, pk)
        assert target.status == MembershipStatus.ACTIVE


class TestProfileMask:
    """Callers must hold exactly one stored read-model profile."""

    @pytest.mark.parametrize(
        ("sources", "reason"),
        [
            (frozenset(), "missing read access to public source"),
            (PUBLIC_SOURCES - {"ghgrp"}, "missing read access to public source"),
            (PUBLIC_SOURCES | {"foo"}, "a source that isn't supported yet"),
        ],
    )
    def test_refuses_callers_without_a_profile(self, sources, reason):
        with pytest.raises(HTTPException) as exc_info:
            resource_actions.profile_mask(sources)
        assert exc_info.value.status_code == 403
        assert reason in exc_info.value.detail

    @pytest.mark.parametrize("mask", PERMISSION_MASKS)
    def test_accepts_each_stored_profile(self, mask):
        assert resource_actions.profile_mask(PROFILES[mask]) == mask

    @pytest.mark.anyio
    @pytest.mark.parametrize(
        "call",
        [
            lambda s, src: resource_actions.query(s, _QueryParams(), src),
            lambda s, src: resource_actions.filter_options(
                s, FacilityFilterParams(), src
            ),
            lambda s, src: merge_candidate_actions.list_merge_candidates(
                s, MergeCandidateQueryParams(), licensed_sources=src
            ),
            lambda s, src: merge_candidate_actions.get_merge_candidate(
                s, 1, licensed_sources=src
            ),
        ],
        ids=["query", "filter_options", "list_merge_candidates", "get_merge_candidate"],
    )
    async def test_read_model_actions_refuse_callers_without_a_profile(
        self, seeded_integration_session: AsyncSession, call
    ):
        with pytest.raises(HTTPException) as exc_info:
            await call(seeded_integration_session, frozenset({"osm"}))
        assert exc_info.value.status_code == 403
