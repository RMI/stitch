from collections.abc import Collection, Sequence
from typing import Any, get_args

from fastapi import HTTPException
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from starlette.status import HTTP_403_FORBIDDEN, HTTP_404_NOT_FOUND

from stitch.api.db.errors import (
    InvalidActionError,
    ResourceIntegrityError,
    ResourceNotFoundError,
)
from stitch.api.observability.context import named_query
from stitch.api.entities import (
    FILTER_OPTION_FIELDS,
    OGFieldFilterParams,
    OGFieldQueryParams,
    User,
)
from stitch.api.db.og_field_source_actions import (
    attach_sources_to_resource,
    get_or_create_sources,
)
from stitch.ogsi.model import (
    OGFieldListItemWithSourcesView,
    OGFieldResource,
    OGFieldSourceValueView,
)
from stitch.ogsi.model.og_field import OilGasFieldBase
from stitch.ogsi.model.types import OGSISrcKey

from .model import (
    MembershipModel,
    MembershipStatus,
    OGFieldResourceSourcePriority,
    ResourceModel,
)
from .model.oil_gas_field_source_value import (
    ATTRIBUTE_NAMES,
    materialize_value,
)
from .queries import (
    field_source_candidates,
    resource_source_option_query,
    resource_sources_query,
    resource_state_filter_option_query,
    resource_state_page_query,
    resource_state_query,
)
from .read_model.permissions import PUBLIC_SOURCES, read_model_mask
from .read_model.state import (
    lock_resources,
    refresh_resource_state,
    refresh_resource_states,
)
from .utils import (
    resource_model_to_entity,
)


_ALL_SOURCES: frozenset[OGSISrcKey] = frozenset(get_args(OGSISrcKey))


def profile_mask(licensed_sources: Collection[OGSISrcKey] | None) -> int:
    """The read-model profile to answer from, or 403 if the caller has none.

    ``None`` comes only from internal callers and means every source, as it
    always has. Anyone else must hold exactly one of the stored profiles (see
    ``read_model.permissions``): a caller missing a public source, or holding a
    source not in any profile, is refused rather than shown a different set.
    """
    if licensed_sources is None:
        licensed_sources = _ALL_SOURCES
    mask = read_model_mask(licensed_sources)
    if mask is not None:
        return mask
    # Worded for every page that reads the read model (the field list, its
    # filter options, and the merge-candidate queue and detail).
    if missing := sorted(PUBLIC_SOURCES - frozenset(licensed_sources)):
        reason = f"it is missing read access to public source(s) {missing}"
    else:
        reason = "it holds read access to a source that isn't supported yet"
    raise HTTPException(
        status_code=HTTP_403_FORBIDDEN,
        detail=f"This account can't view oil & gas field data: {reason}. "
        "Ask an administrator to update its source permissions.",
    )


async def query(
    session: AsyncSession,
    params: OGFieldQueryParams,
    licensed_sources: Collection[OGSISrcKey] | None = None,
) -> tuple[list[OGFieldListItemWithSourcesView], int]:
    """Query coalesced resource list items, restricted to licensed sources.

    Served from the precomputed read model (``og_field_resource_state``) for
    the caller's permission profile; 403 if they have none. The page's rows are
    read by the same statement that picks them, so a write that lands
    mid-request (e.g. a merge removing a resource's rows) can't remove a row
    between choosing the page and loading it. Each item's attached ``sources``
    are not in the read model; one more statement reads them for the page.
    """
    if params.sort_by == "source":
        raise HTTPException(
            status_code=422,
            detail="sort_by=source is not supported for resource list queries.",
        )
    mask = profile_mask(licensed_sources)

    # Count without the ORDER BY: Postgres would otherwise sort every matching
    # row just to count them (~40ms at 50K resources for a non-indexed sort).
    count_stmt = select(func.count()).select_from(
        resource_state_query(params, mask).order_by(None).subquery()
    )
    with named_query("resources.count"):
        total = (await session.scalar(count_stmt)) or 0
    with named_query("resources.list_page"):
        rows = (await session.execute(resource_state_page_query(params, mask))).all()

    sources: dict[int, list[OGSISrcKey]] = {row.resource_id: [] for row in rows}
    with named_query("resources.list_sources"):
        stmt = resource_sources_query(list(sources), licensed_sources)
        for resource_id, source in await session.execute(stmt):
            sources[resource_id].append(source)

    items = [
        _state_row_to_list_item_view(row, sources[row.resource_id]) for row in rows
    ]
    return items, total


def _state_row_to_list_item_view(
    row: Any, sources: list[OGSISrcKey]
) -> OGFieldListItemWithSourcesView:
    """Build the list item from a stored row: the same ``OilGasFieldBase``
    inputs the detail view coalesces, and provenance keyed in attribute order
    (JSONB does not keep key order)."""
    return OGFieldListItemWithSourcesView(
        id=row.resource_id,
        data=OilGasFieldBase(
            **{field: getattr(row, field) for field in ATTRIBUTE_NAMES}
        ),
        provenance={field: row.provenance.get(field) for field in ATTRIBUTE_NAMES},
        sources=sources,
    )


async def filter_options(
    session: AsyncSession,
    params: OGFieldFilterParams,
    licensed_sources: Collection[OGSISrcKey] | None = None,
) -> dict[str, list[str]]:
    """Distinct coalesced values for every filterable field, plus the attached
    sources, among the resources ``params`` matches.

    Read from the precomputed read model for the caller's permission profile;
    403 if they have none. Attached sources come from the memberships.
    """
    mask = profile_mask(licensed_sources)
    options: dict[str, set[str]] = {field: set() for field in FILTER_OPTION_FIELDS}
    with named_query("resources.filter_options"):
        stmt = resource_state_filter_option_query(mask, params)
        for row in await session.execute(stmt):
            for field, values in options.items():
                value = getattr(row, field)
                if value is not None:
                    values.add(value)
    with named_query("resources.filter_option_sources"):
        sources = await session.scalars(resource_source_option_query(mask, params))
    return {field: sorted(values) for field, values in options.items()} | {
        "source": list(sources)
    }


async def get(
    session: AsyncSession,
    id: int,
    licensed_sources: Collection[OGSISrcKey] | None = None,
) -> OGFieldResource:
    with named_query("resources.detail"):
        stmt = (
            select(ResourceModel)
            .options(selectinload(ResourceModel.memberships))
            .where(ResourceModel.id == id)
        )
        model = await session.scalar(stmt)
        if model is None:
            raise HTTPException(
                status_code=HTTP_404_NOT_FOUND,
                detail=f"No Resource with id `{id}` found.",
            )
        await session.refresh(model, ["memberships"])
        return await resource_model_to_entity(
            session, model, licensed_sources=licensed_sources
        )


async def resolve_root_id(session: AsyncSession, id: int) -> int:
    """Resolve a resource id to its terminal (root) resource id, following repoints.

    404 if ``id`` does not exist; a non-repointed id returns itself. Read-only
    endpoints use this so a request for a merged-away resource acts on the
    resource it was merged into. The write path (merges, priority edits)
    intentionally does NOT resolve -- it must act on the exact requested row.

    Resolution collapses the whole chain: ``A -> C -> F -> J`` resolves ``A`` to
    ``J``. The ``repointed_id`` graph is acyclic by construction
    (``apply_resource_merge`` always targets a brand-new row), so ``get_root``
    terminates.
    """
    with named_query("resources.resolve_root"):
        model = await session.scalar(
            select(ResourceModel).where(ResourceModel.id == id)
        )
        if model is None:
            raise HTTPException(
                status_code=HTTP_404_NOT_FOUND,
                detail=f"No Resource with id `{id}` found.",
            )
        if model.repointed_id is None:
            return id
        try:
            return (await model.get_root(session)).id
        except ResourceNotFoundError as exc:
            # Unreachable under current invariants (FK + acyclic merges + the
            # self-reference validator), but a corrupt repoint chain must not
            # surface as an unhandled 500 on a read path.
            raise HTTPException(
                status_code=HTTP_404_NOT_FOUND,
                detail=(
                    f"Resource `{id}` could not be resolved to a current resource."
                ),
            ) from exc


async def get_resolved(
    session: AsyncSession,
    id: int,
    licensed_sources: Collection[OGSISrcKey] | None = None,
) -> OGFieldResource:
    """Return resource ``id``, following repoints to the terminal (root) resource.

    Read-only wrapper over ``resolve_root_id`` + ``get``; see ``resolve_root_id``
    for the resolution semantics.
    """
    root_id = await resolve_root_id(session, id)
    return await get(session, root_id, licensed_sources=licensed_sources)


async def field_source_values(
    session: AsyncSession,
    id: int,
    field: str,
    licensed_sources: Collection[OGSISrcKey] | None = None,
) -> list[OGFieldSourceValueView]:
    """Every source's value for one field of a resource, winner-first.

    Returns only sources that carry a value for ``field`` (unset omitted), in the
    same tiered per-field ranking coalescing uses -- curated (overridden) records
    first by override priority, then the rest by global default priority. The
    first entry is the coalesced winner. Licensing is applied. Each view's
    ``priority`` is its 0-based rank position (list order is authoritative);
    ``is_override`` flags the curated rows.
    """
    if field not in ATTRIBUTE_NAMES:
        raise HTTPException(
            status_code=422,
            detail=f"field={field} is not a known resource field.",
        )
    # Resolve repoints so a merged-away id returns the terminal resource's field
    # sources (and 404s a genuinely missing id), consistent with the
    # single-resource read endpoints.
    root_id = await resolve_root_id(session, id)

    # field_source_candidates ranks in SQL by the same tiered key as the coalesce
    # winner, so the row order is winner-first and rank is just the enumerate
    # index. Empty text can't be persisted, so every returned row is a real value.
    with named_query("resources.field_source_values"):
        rows = (
            await session.execute(
                field_source_candidates(root_id, field, licensed_sources)
            )
        ).all()
    return [
        OGFieldSourceValueView(
            source=row.source,
            source_id=row.source_pk,
            value=materialize_value(
                field,
                value_text=row.value_text,
                value_num=row.value_num,
                value_json=row.value_json,
            ),
            priority=rank,
            is_override=bool(row.is_override),
        )
        for rank, row in enumerate(rows)
    ]


async def set_field_source_priority(
    session: AsyncSession,
    user: User,
    id: int,
    field: str,
    ordered_source_pks: Sequence[int],
    licensed_sources: Collection[OGSISrcKey] | None = None,
) -> list[OGFieldSourceValueView]:
    """Persist a curator's per-field source ordering; return the new ranking.

    ``ordered_source_pks`` must cover *exactly* the source records that currently
    carry a value for ``field`` (licensed, non-empty) -- the same set
    ``field_source_values`` returns -- each once, best-first. The save is a
    complete snapshot: every override row for ``(resource, field)`` is replaced
    with one row per record at ``priority = index``. Records added later have no
    override row, so they land in the default tier and rank last until re-curated
    (see ``add_ranking``). Writing nothing when the order is unchanged keeps the
    default tier (and its "new source ranks by default priority" behaviour) intact.
    """
    if field not in ATTRIBUTE_NAMES:
        raise HTTPException(
            status_code=422,
            detail=f"field={field} is not a known resource field.",
        )
    # Lock before reading or writing anything, so concurrent writes to this
    # resource queue here and each reads the other's committed changes; then
    # re-read it in case it was merged while we waited.
    with named_query("resources.set_field_source_priority.load"):
        await lock_resources(session, [id])
        resource = await session.get(ResourceModel, id, populate_existing=True)
    if resource is None:
        raise HTTPException(
            status_code=HTTP_404_NOT_FOUND, detail=f"No Resource with id `{id}` found."
        )
    if resource.repointed_id is not None:
        raise ResourceIntegrityError(
            f"Cannot re-prioritize sources of repointed resource `{id}`."
        )
    if len(set(ordered_source_pks)) != len(ordered_source_pks):
        raise InvalidActionError("ordered_source_pks contains duplicate ids.")

    # Belt-and-suspenders behind the route's all-source-read requirement: this
    # write replaces the field's entire override set, so a caller who cannot read
    # every source could clobber rankings for sources they can't see. Require the
    # full set here too. (Revisit when partial-license reordering is supported.)
    if licensed_sources is not None and set(licensed_sources) != _ALL_SOURCES:
        raise InvalidActionError(
            "You must have read permissions for all sources to reorder a field's "
            "sources."
        )

    # Eligibility + current effective order come from the same ranked read the GET
    # endpoint uses: licensed sources with a non-empty value for the field,
    # winner-first.
    with named_query("resources.set_field_source_priority.candidates"):
        rows = (
            await session.execute(field_source_candidates(id, field, licensed_sources))
        ).all()
    current_order = [row.source_pk for row in rows]
    eligible = set(current_order)
    requested = set(ordered_source_pks)
    if requested != eligible:
        raise InvalidActionError(
            "ordered_source_pks must cover exactly the sources with a value for "
            f"field {field!r} (missing={sorted(eligible - requested)}, "
            f"unexpected={sorted(requested - eligible)})."
        )

    # No-op: the requested order already matches the effective order, so persist
    # nothing (and leave any records in the default tier there).
    if list(ordered_source_pks) == current_order:
        return await field_source_values(session, id, field, licensed_sources)

    source_by_pk = {row.source_pk: row.source for row in rows}
    with named_query("resources.set_field_source_priority.persist"):
        await session.execute(
            delete(OGFieldResourceSourcePriority).where(
                OGFieldResourceSourcePriority.resource_id == id,
                OGFieldResourceSourcePriority.colname == field,
            )
        )
        for priority, source_pk in enumerate(ordered_source_pks):
            session.add(
                OGFieldResourceSourcePriority.create(
                    created_by=user,
                    resource_id=id,
                    source=source_by_pk[source_pk],
                    source_pk=source_pk,
                    colname=field,
                    priority=priority,
                )
            )
        await session.flush()
        # The new order can change this resource's winners.
        await refresh_resource_state(session, id)
    return await field_source_values(session, id, field, licensed_sources)


async def create(
    session: AsyncSession, user: User, resource: OGFieldResource
) -> OGFieldResource:
    """
    Here we create a resource either from new source data or existing source data. It's also possible
    to create an empty resource with no reference to source data.

    - create the resource
    - create the sources
    - create membership
    """
    if resource.repointed_to is not None:
        raise ResourceIntegrityError(
            f"Cannot create resource that has been repointed.\n\tNew: {repr(resource)}"
        )
    with named_query("resources.create"):
        model = ResourceModel.create(created_by=user)
        session.add(model)
        await session.flush()
        if resource.source_data:
            src_models = await get_or_create_sources(
                session, user, resource.source_data
            )
            res = await attach_sources_to_resource(
                session=session, resource_id=model.id, source_rows=src_models, user=user
            )
            return res
        await session.refresh(model, ["memberships"])
        return await resource_model_to_entity(session, model)


async def apply_resource_merge(
    session: AsyncSession,
    user: User,
    resource_ids: Sequence[int],
) -> OGFieldResource:
    """Merge ``resource_ids`` into a brand-new resource.

    - Create a new resource and set every input resource's ``repointed_id`` to it.
    - Repoint memberships onto the new resource, one per source record (see
      ``_repoint_memberships``).
    """
    # preserve order but drop duplicates
    unique_ids = list(dict.fromkeys(resource_ids))
    if len(unique_ids) < 2:
        raise InvalidActionError(
            f"Merging only possible between multiple ids: received: {unique_ids}"
        )

    # Lock the originals (in id order, so overlapping merges can't deadlock)
    # before reading them, and re-read their current state rather than any copy
    # the session already holds: a merge that waited on the lock must see that
    # a concurrent merge already repointed them.
    stmt = (
        select(ResourceModel)
        .where(ResourceModel.id.in_(unique_ids))
        .execution_options(populate_existing=True)
    )

    with named_query("resources.merge.load"):
        await lock_resources(session, unique_ids)
        results = (await session.scalars(stmt)).all()
    missing_ids = set(unique_ids).difference(set([r.id for r in results]))
    if len(missing_ids) > 0:
        msg = f"Resources not found for ids: [{','.join(map(str, missing_ids))}]"
        raise ResourceNotFoundError(msg)

    if len(repointed := [r for r in results if r.repointed_id is not None]) > 0:
        moved = ", ".join(
            f"resource {r.id} is now resource {r.repointed_id}" for r in repointed
        )
        raise ResourceIntegrityError(
            f"Cannot merge any resource that has already been merged: {moved}."
        )

    # all ids exist, none have already been repointed
    #
    # The merge target is a brand-new resource with no rows in
    # og_field_resource_source_priority, so it resolves fields in the default
    # global source order. Any per-field/per-resource priority overrides on the
    # originals are intentionally NOT carried over -- merging resets ordering to
    # default. (No-op reset today since the target is fresh; a later PR handles
    # an explicit reset if merge semantics ever preserve an existing resource.)
    with named_query("resources.merge.apply"):
        new_resource = ResourceModel.create(created_by=user)
        session.add(new_resource)
        await session.flush()

        # all results are still members of the session
        # changes will be picked up on commit
        for res in results:
            res.repointed_id = new_resource.id

        _ = await _repoint_memberships(session, user, new_resource.id, unique_ids)

        # The originals stop being listable (their rows are removed) and the new
        # resource becomes listable with their combined sources.
        await refresh_resource_states(session, [*unique_ids, new_resource.id])

        # Return the canonical resource entity
        await session.refresh(new_resource, ["memberships"])
        return await resource_model_to_entity(session, new_resource)


async def _repoint_memberships(
    session: AsyncSession,
    user: User,
    to_id: int,
    from_ids: Sequence[int],
) -> Sequence[MembershipModel]:
    """Create new memberships pointing to a different resource.

    Collect all memberships whose `resource_id` is in `from_ids`. For each distinct `source_pk` among
    these, create one new membership where `resource_id` = `to_id`. Every ACTIVE original membership is
    set INACTIVE.

    This all takes place after an approved merge candidate is applied and a new ResourceModel is created.

    Args:
        session: the db session
        user: the logged in user
        to_id: the new resource id
        from_ids: the original resource_ids

    Returns:
        Sequence of newly created `MembershipModel` objects.
    """
    res = await session.get(ResourceModel, to_id)
    if res is None:
        raise ResourceNotFoundError(f"No resource found for id = {to_id}.")

    existing_memberships = (
        await session.scalars(
            select(MembershipModel)
            .where(MembershipModel.resource_id.in_(from_ids))
            .order_by(MembershipModel.id)
        )
    ).all()

    new_by_source_pk: dict[int, MembershipModel] = {}
    for mem in existing_memberships:
        new_mem = new_by_source_pk.get(mem.source_pk)
        if new_mem is None:
            new_by_source_pk[mem.source_pk] = MembershipModel.create(
                created_by=user,
                resource_id=res.id,
                source=mem.source,
                source_pk=mem.source_pk,
                status=mem.status,
            )
        elif mem.status == MembershipStatus.ACTIVE:
            new_mem.status = MembershipStatus.ACTIVE
        if mem.status == MembershipStatus.ACTIVE:
            mem.status = MembershipStatus.INACTIVE
    new_memberships = list(new_by_source_pk.values())
    session.add_all(new_memberships)
    return new_memberships
