"""v2 oil & gas field routes.

Routes are matched in declaration order and ``{id}`` matches any segment, so
the fixed paths (``/filter-options``, ``/sources``, ``/merges``...) must stay
above the ``/{id}`` routes at the bottom of this file.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query

from stitch.api.auth import (
    AuthenticatedUser,
    TokenClaims,
    licensed_sources,
    require_auth,
    require_user,
)
from stitch.api.auth.permissions import (
    MERGE_CANDIDATE_CREATE,
    MERGE_CANDIDATE_READ,
    MERGE_CANDIDATE_REVIEW,
    RESOURCE_READ,
    RESOURCE_WRITE,
    SOURCE_READ_ANY,
    SOURCE_READ_PERMISSIONS,
    SOURCE_WRITE,
    SERVICE_LLM_SUGGEST,
)
from stitch.api.db import link_actions, merge_candidate_actions
from stitch.api.db import og_field_metrics_actions as metrics_actions
from stitch.api.db import og_field_resource_actions as resource_actions
from stitch.api.db import og_field_source_actions as source_actions
from stitch.api.db.config import UnitOfWorkDep
from stitch.api.db.utils import resource_to_detail_view, OG_FIELD_SOURCE_VIEW_ADAPTER
from stitch.api.entities import (
    MergeCandidateCreateRequest,
    MergeCandidateDetailView,
    MergeCandidatePage,
    MergeCandidateQueryParams,
    MergeCandidateReviewRequest,
    MergeCandidateStatus,
    MergeCandidateView,
    MergeReviewRequest,
    MergesCreatedResponse,
    MergeSuggestions,
    OGFieldFilterOptionsResponse,
    OGFieldFilterParams,
    OGFieldMetricsResponse,
    OGFieldQueryParams,
    PaginatedResponse,
    SetFieldPriorityRequest,
)
from stitch.api.llm import FieldSuggestionRequest, OGFieldSuggestable
from stitch.core.llm import (
    AzureResponsesError,
    FieldSuggestion,
    LLMConfigurationError,
    ModelOutputError,
    suggest_missing_field_values,
)
from stitch.ogsi.model import (
    OGFieldDetailView,
    OGFieldListItemWithSourcesView,
    OGFieldName,
    OGFieldResource,
    OGFieldResourceView,
    OGFieldSource,
    OGFieldSourceValueView,
    OGFieldSourceView,
)

router = APIRouter(prefix="/oil-gas-fields", tags=["oil_gas_fields"])


@router.get("")
async def list_resources(
    *,
    uow: UnitOfWorkDep,
    user: Annotated[AuthenticatedUser, Depends(require_user(RESOURCE_READ))],
    params: Annotated[OGFieldQueryParams, Query()],
) -> PaginatedResponse[OGFieldListItemWithSourcesView]:
    items, total_count = await resource_actions.query(
        session=uow.session,
        params=params,
        licensed_sources=licensed_sources(user.claims),
    )
    return PaginatedResponse(
        items=items,
        total_count=total_count,
        page=params.page,
        page_size=params.page_size,
    )


@router.post("", response_model=OGFieldResourceView)
async def create_resource(
    *,
    uow: UnitOfWorkDep,
    user: Annotated[AuthenticatedUser, Depends(require_user(RESOURCE_WRITE))],
    resource_in: OGFieldResource,
) -> OGFieldResourceView:
    return await resource_actions.create(
        session=uow.session, user=user, resource=resource_in
    )


@router.get("/filter-options")
async def get_filter_options(
    *,
    uow: UnitOfWorkDep,
    user: Annotated[AuthenticatedUser, Depends(require_user())],
    params: Annotated[OGFieldFilterParams, Query()],
) -> OGFieldFilterOptionsResponse:
    opts = await resource_actions.filter_options(
        session=uow.session,
        params=params,
        licensed_sources=licensed_sources(user.claims),
    )
    return OGFieldFilterOptionsResponse(**opts)


@router.get("/metrics")
async def get_metrics(
    *,
    uow: UnitOfWorkDep,
    _user: Annotated[AuthenticatedUser, Depends(require_user(RESOURCE_READ))],
) -> OGFieldMetricsResponse:
    """Stitch-wide counts: resources, sources, and top countries.

    Every caller gets the same numbers, whichever sources they can read:
    ``all_sources`` counts every source and ``public_sources`` only the public
    ones. No source values are returned.
    """
    return await metrics_actions.metrics(session=uow.session)


@router.get("/sources")
async def list_sources(
    *,
    uow: UnitOfWorkDep,
    user: Annotated[AuthenticatedUser, Depends(require_user(SOURCE_READ_ANY))],
    params: Annotated[OGFieldQueryParams, Query()],
) -> PaginatedResponse[OGFieldSourceView]:
    items, total_count = await source_actions.query(
        session=uow.session,
        params=params,
        licensed_sources=licensed_sources(user.claims),
    )
    return PaginatedResponse(
        items=list(items),
        total_count=total_count,
        page=params.page,
        page_size=params.page_size,
    )


@router.get("/sources/{id}")
async def get_source(
    *,
    uow: UnitOfWorkDep,
    user: Annotated[AuthenticatedUser, Depends(require_user(SOURCE_READ_ANY))],
    id: int,
) -> OGFieldSource:
    return await source_actions.get_source_detail(
        session=uow.session, id=id, licensed_sources=licensed_sources(user.claims)
    )


@router.get("/merges", response_model=MergeCandidatePage)
async def list_merges(
    *,
    uow: UnitOfWorkDep,
    user: Annotated[AuthenticatedUser, Depends(require_user(MERGE_CANDIDATE_READ))],
    params: Annotated[MergeCandidateQueryParams, Query()],
) -> MergeCandidatePage:
    return await merge_candidate_actions.list_merge_candidates(
        session=uow.session,
        params=params,
        licensed_sources=licensed_sources(user.claims),
    )


@router.post("/merges")
async def create_merges(
    *,
    uow: UnitOfWorkDep,
    user: Annotated[AuthenticatedUser, Depends(require_user(MERGE_CANDIDATE_CREATE))],
    request: list[MergeCandidateCreateRequest],
) -> MergesCreatedResponse:
    """Queue one or more merges for review.

    A group that already has a merge (whatever its status) is skipped and
    returned in ``skipped``. Any other invalid group fails the whole request.
    """
    queued = await merge_candidate_actions.existing_candidate_resource_sets(
        session=uow.session
    )
    created: list[MergeCandidateView] = []
    skipped: list[list[int]] = []
    for group in request:
        resource_set = frozenset(group.resource_ids)
        if resource_set in queued:
            skipped.append(group.resource_ids)
            continue
        queued.add(resource_set)
        created.append(
            await merge_candidate_actions.create_merge_candidate(
                session=uow.session, user=user, request=group
            )
        )
    return MergesCreatedResponse(created=created, skipped=skipped)


@router.get("/merges/suggest")
async def suggest_merges(
    *,
    uow: UnitOfWorkDep,
    user: Annotated[AuthenticatedUser, Depends(require_user(MERGE_CANDIDATE_CREATE))],
) -> MergeSuggestions:
    """Groups of likely duplicates that aren't queued yet. To queue them all,
    POST the groups to ``/merges``."""
    groups = await link_actions.match(
        session=uow.session, licensed_sources=licensed_sources(user.claims)
    )
    queued = await merge_candidate_actions.existing_candidate_resource_sets(
        session=uow.session
    )
    new_groups = [list(group) for group in groups if frozenset(group) not in queued]
    return MergeSuggestions(
        groups=new_groups, already_queued=len(groups) - len(new_groups)
    )


@router.get("/merges/{id}", response_model=MergeCandidateDetailView)
async def get_merge(
    *,
    uow: UnitOfWorkDep,
    user: Annotated[AuthenticatedUser, Depends(require_user(MERGE_CANDIDATE_READ))],
    id: int,
) -> MergeCandidateDetailView:
    return await merge_candidate_actions.get_merge_candidate(
        session=uow.session,
        candidate_id=id,
        licensed_sources=licensed_sources(user.claims),
    )


@router.patch("/merges/{id}", response_model=MergeCandidateView)
async def review_merge(
    *,
    uow: UnitOfWorkDep,
    user: Annotated[AuthenticatedUser, Depends(require_user(MERGE_CANDIDATE_REVIEW))],
    id: int,
    request: MergeReviewRequest,
) -> MergeCandidateView:
    """Approve or deny a pending merge. Approving merges the resources."""
    review = MergeCandidateReviewRequest(review_notes=request.review_notes)
    if request.status == MergeCandidateStatus.APPROVED:
        return await merge_candidate_actions.approve_merge_candidate(
            session=uow.session, user=user, candidate_id=id, request=review
        )
    return await merge_candidate_actions.deny_merge_candidate(
        session=uow.session, user=user, candidate_id=id, request=review
    )


# --- Routes under /{id} stay below every fixed path. ---


@router.get("/{id}", response_model=OGFieldDetailView)
async def get_resource(
    *,
    uow: UnitOfWorkDep,
    user: Annotated[AuthenticatedUser, Depends(require_user(RESOURCE_READ))],
    id: int,
) -> OGFieldDetailView:
    """The resource's detail view. A merged-away ``id`` returns the resource it
    was merged into, with ``requested_resource_id`` set to ``id``."""
    res = await resource_actions.get_resolved(
        session=uow.session, id=id, licensed_sources=licensed_sources(user.claims)
    )
    return resource_to_detail_view(
        resource=res, requested_resource_id=id if res.id != id else None
    )


@router.get("/{id}/sources")
async def list_resource_sources(
    *,
    uow: UnitOfWorkDep,
    user: Annotated[AuthenticatedUser, Depends(require_user(RESOURCE_READ))],
    id: int,
) -> list[OGFieldSource]:
    """The sources the caller can see on resource ``id`` (following merges)."""
    res = await resource_actions.get_resolved(
        session=uow.session, id=id, licensed_sources=licensed_sources(user.claims)
    )
    return list(res.source_data)


@router.post("/{id}/sources", response_model=OGFieldSourceView)
async def create_resource_source(
    *,
    uow: UnitOfWorkDep,
    user: Annotated[
        AuthenticatedUser, Depends(require_user(RESOURCE_WRITE, SOURCE_WRITE))
    ],
    id: int,
    source: OGFieldSource,
) -> OGFieldSourceView:
    """Create a source and attach it to resource ``id``."""
    return OG_FIELD_SOURCE_VIEW_ADAPTER.validate_python(
        await source_actions.create_and_attach_source(
            session=uow.session, user=user, source=source, resource_id=id
        )
    )


@router.post("/{id}/suggest")
async def suggest_field_values(
    *,
    uow: UnitOfWorkDep,
    claims: Annotated[
        TokenClaims, Depends(require_auth(RESOURCE_READ, SERVICE_LLM_SUGGEST))
    ],
    id: int,
    request: FieldSuggestionRequest,
) -> list[FieldSuggestion]:
    resource = await resource_actions.get_resolved(
        session=uow.session, id=id, licensed_sources=licensed_sources(claims)
    )
    # LLM calls can be slow; release the DB connection so other requests aren't blocked.
    await uow.rollback()

    detail_view = resource_to_detail_view(resource)
    suggestable_detail = OGFieldSuggestable(**detail_view.model_dump())
    try:
        return await suggest_missing_field_values(
            resource_id=id, detail_view=suggestable_detail, fields=request.fields
        )
    except LLMConfigurationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except (AzureResponsesError, ModelOutputError) as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.get("/{id}/fields/{field}/sources", response_model=list[OGFieldSourceValueView])
async def list_field_source_values(
    *,
    uow: UnitOfWorkDep,
    user: Annotated[AuthenticatedUser, Depends(require_user(RESOURCE_READ))],
    id: int,
    field: OGFieldName,
) -> list[OGFieldSourceValueView]:
    return await resource_actions.field_source_values(
        session=uow.session,
        id=id,
        field=field,
        licensed_sources=licensed_sources(user.claims),
    )


# Requires read access to every source: reordering rewrites the field's whole
# ordering, including sources the caller might not see.
@router.put(
    "/{id}/fields/{field}/sources/priority",
    response_model=list[OGFieldSourceValueView],
)
async def set_field_source_priority(
    *,
    uow: UnitOfWorkDep,
    user: Annotated[
        AuthenticatedUser,
        Depends(require_user(RESOURCE_WRITE, *SOURCE_READ_PERMISSIONS)),
    ],
    id: int,
    field: OGFieldName,
    request: SetFieldPriorityRequest,
) -> list[OGFieldSourceValueView]:
    return await resource_actions.set_field_source_priority(
        session=uow.session,
        user=user,
        id=id,
        field=field,
        ordered_source_pks=request.ordered_source_pks,
        licensed_sources=licensed_sources(user.claims),
    )
