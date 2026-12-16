from collections.abc import Collection, Sequence

from sqlalchemy import func, select

from stitch.api.db.config import AsyncSession
from stitch.api.db.errors import (
    ResourceIntegrityError,
    ResourceNotFoundError,
    SourceIntegrityError,
    SourceNotFoundError,
)
from stitch.api.db.utils import partition_by_id_none
from stitch.api.entities import FacilityQueryParams, User
from stitch.api.observability.context import named_query
from stitch.ogsi.model import FacilitySource, FacilityResource
from stitch.ogsi.model.types import FacilitySrcKey

from .model import (
    FacilitySourceModel,
    ResourceModel,
    MembershipModel,
)
from .queries import (
    base_source_query,
)
from .read_model.state import lock_resources, refresh_resource_state
from .utils import resource_model_to_entity


async def create_source(
    session: AsyncSession,
    user: User,
    source: FacilitySource,
) -> FacilitySource:
    """Validate raw JSON into domain model, persist canonical + original."""

    # domain validation (pydantic)
    model = FacilitySourceModel.create_from_entity(source, created_by=user)

    session.add(model)
    with named_query("sources.create"):
        await session.flush()
    return model.as_entity()


async def _get_attachable_resource(
    session: AsyncSession, resource_id: int
) -> ResourceModel:
    """Lock and fetch a resource that is a valid attachment target.

    The row lock is taken before anything is read or written for the attach,
    and held to the end of the transaction: concurrent writes to the resource
    then queue here, and the resource is re-read after locking, so a merge that
    committed while we waited is seen (rather than attaching to a resource that
    was just merged away).

    Raises:
        ResourceNotFoundError: if no resource exists for ``resource_id``.
        ResourceIntegrityError: if the resource has been merged (repointed);
            memberships on it would never surface in coalescing/queries.
    """
    await lock_resources(session, [resource_id])
    resource = await session.get(ResourceModel, resource_id, populate_existing=True)
    if resource is None:
        raise ResourceNotFoundError(f"No resource found for id: {resource_id}")
    if resource.repointed_id is not None:
        raise ResourceIntegrityError(
            f"Cannot attach sources to a resource that has been merged "
            f"(id: `{resource_id}`, repointed to: `{resource.repointed_id}`)."
        )
    return resource


async def create_and_attach_sources(
    session: AsyncSession,
    user: User,
    sources: Sequence[FacilitySource],
    resource_id: int,
) -> Sequence[FacilitySource]:
    """Create new sources and attach them to an existing resource.

    Each source is always created (never resolved by id here), then linked to
    ``resource_id`` via an ACTIVE membership, all within the caller's unit of
    work. The resource is validated first, so an invalid target fails before any
    source is written.

    Args:
        session: db session (transaction context)
        user: the logged in User (recorded as creator)
        sources: raw source data; none may carry an ``id``
        resource_id: the resource to attach the new sources to

    Returns:
        The created FacilitySources, each with its assigned id, in input order.

    Raises:
        SourceIntegrityError: if any source carries a non-None id.
        ResourceNotFoundError: if ``resource_id`` does not exist.
        ResourceIntegrityError: if the resource has been merged (repointed).
    """
    supplied_ids = [src.id for src in sources if src.id is not None]
    if supplied_ids:
        raise SourceIntegrityError(
            f"Cannot create sources with client-supplied ids: {supplied_ids}"
        )
    # Fail fast: validate the target before creating any source, so an invalid
    # resource_id never leaves a source insert to roll back.
    with named_query("sources.create_and_attach"):
        resource = await _get_attachable_resource(session, resource_id)
        models = await _create_source_models(session, user, sources)
        await _attach_source_models(session, resource, models, user)
    return [model.as_entity() for model in models]


async def create_and_attach_source(
    session: AsyncSession,
    user: User,
    source: FacilitySource,
    resource_id: int,
) -> FacilitySource:
    """Create a single source and attach it to an existing resource.

    Thin convenience wrapper over :func:`create_and_attach_sources` for the
    common single-source path; see that function for full semantics.

    Raises:
        SourceIntegrityError: if ``source`` carries a non-None id.
        ResourceNotFoundError: if ``resource_id`` does not exist.
        ResourceIntegrityError: if the resource has been merged (repointed).
    """
    [created] = await create_and_attach_sources(session, user, [source], resource_id)
    return created


async def get_or_create_sources(
    session: AsyncSession,
    user: User,
    data: Sequence[FacilitySource],
) -> Sequence[FacilitySource]:

    with named_query("sources.get_or_create"):
        models = await _get_or_create_source_models(session, user, data)
    return [src.as_entity() for src in models]


async def _get_or_create_source_models(
    session: AsyncSession,
    user: User,
    data: Sequence[FacilitySource],
) -> Sequence[FacilitySourceModel]:
    new_, ex_ = partition_by_id_none(data)
    src_models: list[FacilitySourceModel] = [
        *(await _create_source_models(session, user, new_)),
        *(await _get_source_models(session, ex_)),
    ]
    await session.flush()

    return src_models


async def _create_source_models(
    session: AsyncSession, user: User, sources: Sequence[FacilitySource]
) -> Sequence[FacilitySourceModel]:
    if any((src.id is not None for src in sources)):
        existing = [src for src in sources if src.id is not None]
        raise SourceIntegrityError(
            f"Cannot create sources with non-None ids: {existing}"
        )
    models = [FacilitySourceModel.create_from_entity(src, user) for src in sources]
    session.add_all(models)
    await session.flush()
    return models


async def _get_source_models(
    session: AsyncSession, sources: Sequence[FacilitySource | int]
) -> Sequence[FacilitySourceModel]:
    ids = [
        id_
        for id_ in [s if isinstance(s, int) else s.id for s in sources]
        if id_ is not None
    ]
    stmt = select(FacilitySourceModel).where(FacilitySourceModel.id.in_(ids))
    return (await session.scalars(stmt)).all()


async def _attach_source_models(
    session: AsyncSession,
    resource: ResourceModel,
    src_models: Sequence[FacilitySourceModel],
    user: User,
) -> None:
    """Create ACTIVE memberships linking each source model to ``resource``.

    The single place the attach paths (create, attach, create-and-attach) add
    memberships, so it also refreshes the resource's read-model state in the
    same transaction.
    """
    already_attached = set(
        (
            await session.scalars(
                select(MembershipModel.source_pk).where(
                    MembershipModel.resource_id == resource.id,
                    MembershipModel.source_pk.in_([src.id for src in src_models]),
                )
            )
        ).all()
    )
    memberships: list[MembershipModel] = []
    for src in src_models:
        if src.id in already_attached:
            continue
        already_attached.add(src.id)
        memberships.append(
            MembershipModel.create(
                created_by=user,
                resource_id=resource.id,
                source=src.source,
                source_pk=src.id,
            )
        )
    session.add_all(memberships)
    await session.flush()
    await refresh_resource_state(session, resource.id)


async def attach_sources_to_resource(
    session: AsyncSession,
    resource_id: int,
    source_rows: Sequence[FacilitySource],
    user: User,
) -> FacilityResource:
    """Link a facility source to a resource via membership."""
    with named_query("sources.attach"):
        resource = await _get_attachable_resource(session, resource_id)
        if len(source_rows) < 1:
            raise ResourceIntegrityError(
                f"Must pass at least 1 source row to attach to resource "
                f"(id: `{resource_id}`)."
            )

        src_models = await _get_or_create_source_models(session, user, source_rows)
        await _attach_source_models(session, resource, src_models, user)
        return await resource_model_to_entity(session, resource)


async def get_source(
    session: AsyncSession,
    id: int,
    licensed_sources: Collection[FacilitySrcKey] | None = None,
) -> FacilitySource:
    with named_query("sources.detail"):
        model = await session.get(FacilitySourceModel, id)
    if model is None:
        raise SourceNotFoundError(f"No facility source found for id `{id}`")
    if licensed_sources is not None and model.source not in licensed_sources:
        # Hide existence of unlicensed source rows.
        raise SourceNotFoundError(f"No facility source found for id `{id}`")
    return model.as_entity()


async def get_source_detail(
    session: AsyncSession,
    id: int,
    licensed_sources: Collection[FacilitySrcKey] | None = None,
) -> FacilitySource:
    return await get_source(session=session, id=id, licensed_sources=licensed_sources)


async def get_sources(
    session: AsyncSession, ids: Sequence[int]
) -> Sequence[FacilitySource]:
    stmt = select(FacilitySourceModel).where(FacilitySourceModel.id.in_(ids))
    with named_query("sources.get_by_ids"):
        models = (await session.scalars(stmt)).all()
    return [model.as_entity() for model in models]


async def query(
    session: AsyncSession,
    params: FacilityQueryParams,
    licensed_sources: Collection[FacilitySrcKey] | None = None,
) -> tuple[Sequence[FacilitySource], int]:
    """Filtered/sorted/paginated source records (id-ordered) plus total count."""
    stmt = base_source_query(params, licensed_sources)
    count_stmt = select(func.count()).select_from(stmt.subquery())
    with named_query("sources.count"):
        total = (await session.scalar(count_stmt)) or 0
    stmt = stmt.limit(params.limit).offset(params.offset)
    with named_query("sources.list_ids"):
        ids = list((await session.scalars(stmt)).all())

    if not ids:
        return (), total

    with named_query("sources.list_hydrate"):
        headers = (
            await session.scalars(
                select(FacilitySourceModel).where(FacilitySourceModel.id.in_(ids))
            )
        ).all()
    by_id = {h.id: h for h in headers}
    return tuple(by_id[i].as_entity() for i in ids if i in by_id), total
