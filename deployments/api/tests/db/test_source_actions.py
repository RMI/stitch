"""Database integration tests for og_field_source_actions query/count."""

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from stitch.ogsi.model import GemSource, RMISource

from stitch.api.db import og_field_resource_actions as resource_actions
from stitch.api.db import og_field_source_actions as source_actions
from stitch.api.db.errors import (
    ResourceIntegrityError,
    ResourceNotFoundError,
    SourceIntegrityError,
    SourceNotFoundError,
)
from stitch.api.db.model import (
    MembershipModel,
    MembershipStatus,
    OilGasFieldSourceModel,
    ResourceModel,
)
from stitch.api.entities import (
    OGFieldQueryParams,
    User,
)
from tests.factories import ResourceCreateFactory
from tests.utils import make_source_record


_QueryParams = OGFieldQueryParams


class TestSourceQueryAction:
    """Integration tests for source_actions.query() and count()."""

    @pytest.fixture
    async def seeded_sources(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
        og_create_res_fact: ResourceCreateFactory,
    ):
        """Create 3 resources (each with sources + active memberships)."""
        for name in ["Alpha", "Bravo", "Charlie"]:
            await resource_actions.create(
                session=seeded_integration_session,
                user=test_user,
                resource=og_create_res_fact(name=name),
            )

    @pytest.mark.anyio
    async def test_query_paginates(
        self,
        seeded_integration_session: AsyncSession,
        seeded_sources,
    ):
        params = _QueryParams(page=1, page_size=2)
        items, total = await source_actions.query(seeded_integration_session, params)

        assert total > 0
        assert len(items) == min(2, total)

    @pytest.mark.anyio
    async def test_query_empty_table(
        self,
        seeded_integration_session: AsyncSession,
    ):
        items, total = await source_actions.query(
            seeded_integration_session, _QueryParams()
        )
        assert total == 0
        assert len(items) == 0


class TestSourceDetailAction:
    @pytest.mark.anyio
    async def test_get_source_detail_preserves_source_record(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        source = GemSource(
            name="Alpha",
            country="USA",
            source_record=make_source_record(
                {"kind": "seed_static", "source": {"name": "Alpha"}}
            ),
        )

        [created] = await source_actions.get_or_create_sources(
            session=seeded_integration_session,
            user=test_user,
            data=[source],
        )

        detail = await source_actions.get_source_detail(
            session=seeded_integration_session,
            id=created.id,
        )

        assert detail.id is not None
        assert detail.source_record is not None
        assert detail.source_record.producer == "test-producer"


class TestSourceLicensing:
    """Callers only see source rows they are licensed to read."""

    @pytest.fixture
    async def gem_and_rmi_ids(
        self, seeded_integration_session: AsyncSession, test_user: User
    ) -> dict[str, int]:
        session = seeded_integration_session
        resource = ResourceModel.create(created_by=test_user)
        session.add(resource)
        await session.flush()
        created = await source_actions.create_and_attach_sources(
            session,
            test_user,
            [
                GemSource(
                    name="Gem", country="USA", source_record=make_source_record({})
                ),
                RMISource(
                    name="Rmi", country="USA", source_record=make_source_record({})
                ),
            ],
            resource.id,
        )
        return {source.source: source.id for source in created}

    @pytest.mark.anyio
    async def test_query_drops_unlicensed_rows(
        self, seeded_integration_session: AsyncSession, gem_and_rmi_ids
    ):
        items, total = await source_actions.query(
            seeded_integration_session, _QueryParams(), frozenset({"gem"})
        )
        assert [item.id for item in items] == [gem_and_rmi_ids["gem"]]
        assert total == 1

    @pytest.mark.anyio
    async def test_get_source_hides_unlicensed_rows(
        self, seeded_integration_session: AsyncSession, gem_and_rmi_ids
    ):
        session = seeded_integration_session
        licensed = frozenset({"gem"})
        found = await source_actions.get_source(
            session, gem_and_rmi_ids["gem"], licensed_sources=licensed
        )
        assert found.id == gem_and_rmi_ids["gem"]
        with pytest.raises(SourceNotFoundError):
            await source_actions.get_source(
                session, gem_and_rmi_ids["rmi"], licensed_sources=licensed
            )


class TestCreateAndAttachSources:
    """Integration tests for source_actions.create_and_attach_sources()."""

    @staticmethod
    def _gem_source(name: str, **attrs) -> GemSource:
        return GemSource(
            name=name,
            country="USA",
            source_record=make_source_record(
                {"kind": "seed_static", "source": {"name": name}}
            ),
            **attrs,
        )

    @staticmethod
    async def _seed_empty_resource(session: AsyncSession, user: User) -> int:
        resource = ResourceModel.create(created_by=user)
        session.add(resource)
        await session.flush()
        return resource.id

    @pytest.mark.anyio
    async def test_creates_and_attaches_multiple_sources(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        resource_id = await self._seed_empty_resource(
            seeded_integration_session, test_user
        )
        sources = [self._gem_source("Alpha"), self._gem_source("Bravo")]

        created = await source_actions.create_and_attach_sources(
            session=seeded_integration_session,
            user=test_user,
            sources=sources,
            resource_id=resource_id,
        )

        # Returned in input order, each with an assigned id.
        assert [c.name for c in created] == ["Alpha", "Bravo"]
        assert all(c.id is not None for c in created)

        # Each created source has an ACTIVE membership on the resource.
        memberships = (
            (
                await seeded_integration_session.execute(
                    select(MembershipModel).where(
                        MembershipModel.resource_id == resource_id,
                        MembershipModel.status == MembershipStatus.ACTIVE,
                    )
                )
            )
            .scalars()
            .all()
        )
        assert {m.source_pk for m in memberships} == {c.id for c in created}

    @pytest.mark.anyio
    async def test_rejects_client_supplied_ids(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        resource_id = await self._seed_empty_resource(
            seeded_integration_session, test_user
        )

        with pytest.raises(SourceIntegrityError):
            await source_actions.create_and_attach_sources(
                session=seeded_integration_session,
                user=test_user,
                sources=[self._gem_source("Alpha", id=123)],
                resource_id=resource_id,
            )

    @pytest.mark.anyio
    async def test_rejects_missing_resource(
        self, seeded_integration_session: AsyncSession, test_user: User
    ):
        with pytest.raises(ResourceNotFoundError):
            await source_actions.create_and_attach_sources(
                seeded_integration_session, test_user, [self._gem_source("A")], 999_999
            )

    @pytest.mark.anyio
    async def test_rejects_merged_resource_before_creating_sources(
        self, seeded_integration_session: AsyncSession, test_user: User
    ):
        session = seeded_integration_session
        canonical_id = await self._seed_empty_resource(session, test_user)
        merged = ResourceModel.create(created_by=test_user)
        merged.repointed_id = canonical_id
        session.add(merged)
        await session.flush()

        with pytest.raises(ResourceIntegrityError):
            await source_actions.create_and_attach_sources(
                session, test_user, [self._gem_source("A")], merged.id
            )
        assert (await session.scalars(select(OilGasFieldSourceModel))).all() == []


class TestAttachSourcesDedup:
    """A source is attached to a given resource at most once."""

    @staticmethod
    async def _membership_count(
        session: AsyncSession, resource_id: int, source_pk: int
    ) -> int:
        memberships = (
            await session.scalars(
                select(MembershipModel).where(
                    MembershipModel.resource_id == resource_id,
                    MembershipModel.source_pk == source_pk,
                )
            )
        ).all()
        return len(memberships)

    @pytest.mark.anyio
    async def test_reattaching_attached_source_keeps_one_membership(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        session = seeded_integration_session
        resource = ResourceModel.create(created_by=test_user)
        session.add(resource)
        await session.flush()
        [created] = await source_actions.create_and_attach_sources(
            session=session,
            user=test_user,
            sources=[TestCreateAndAttachSources._gem_source("Alpha")],
            resource_id=resource.id,
        )

        await source_actions.attach_sources_to_resource(
            session=session,
            resource_id=resource.id,
            source_rows=[created],
            user=test_user,
        )

        assert await self._membership_count(session, resource.id, created.id) == 1

    @pytest.mark.anyio
    async def test_source_repeated_in_one_batch_attaches_once(
        self,
        seeded_integration_session: AsyncSession,
        test_user: User,
    ):
        session = seeded_integration_session
        resource = ResourceModel.create(created_by=test_user)
        session.add(resource)
        await session.flush()
        [created] = await source_actions.get_or_create_sources(
            session, test_user, [TestCreateAndAttachSources._gem_source("Alpha")]
        )
        [src_model] = await source_actions._get_source_models(session, [created.id])

        await source_actions._attach_source_models(
            session, resource, [src_model, src_model], test_user
        )

        assert await self._membership_count(session, resource.id, created.id) == 1
