"""v2 waste facility routes.

Routes are matched in declaration order and ``{id}`` matches any segment, so
the fixed paths (``/filter-options``, ``/sources``, ``/merges``...) must stay
above the ``/{id}`` routes at the bottom of this file.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from stitch.api.auth import AuthenticatedUser, licensed_sources, require_user
from stitch.api.auth.permissions import RESOURCE_READ, RESOURCE_WRITE
from stitch.api.db import og_field_resource_actions as resource_actions
from stitch.api.db.config import UnitOfWorkDep
from stitch.api.db.utils import resource_to_detail_view
from stitch.api.entities import (
    FacilityFilterOptionsResponse,
    FacilityFilterParams,
    FacilityQueryParams,
    PaginatedResponse,
)
from stitch.ogsi.model import (
    FacilityDetailView,
    FacilityListItemView,
    FacilityResource,
    FacilityResourceView,
)

router = APIRouter(prefix="/facilities", tags=["facilities"])


@router.get("")
async def list_resources(
    *,
    uow: UnitOfWorkDep,
    user: Annotated[AuthenticatedUser, Depends(require_user(RESOURCE_READ))],
    params: Annotated[FacilityQueryParams, Query()],
) -> PaginatedResponse[FacilityListItemView]:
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


@router.post("", response_model=FacilityResourceView)
async def create_resource(
    *,
    uow: UnitOfWorkDep,
    user: Annotated[AuthenticatedUser, Depends(require_user(RESOURCE_WRITE))],
    resource_in: FacilityResource,
) -> FacilityResourceView:
    return await resource_actions.create(
        session=uow.session, user=user, resource=resource_in
    )


@router.get("/filter-options")
async def get_filter_options(
    *,
    uow: UnitOfWorkDep,
    user: Annotated[AuthenticatedUser, Depends(require_user())],
    params: Annotated[FacilityFilterParams, Query()],
) -> FacilityFilterOptionsResponse:
    opts = await resource_actions.filter_options(
        session=uow.session,
        params=params,
        licensed_sources=licensed_sources(user.claims),
    )
    return FacilityFilterOptionsResponse(**opts)


# --- Routes under /{id} stay below every fixed path. ---


@router.get("/{id}", response_model=FacilityDetailView)
async def get_resource(
    *,
    uow: UnitOfWorkDep,
    user: Annotated[AuthenticatedUser, Depends(require_user(RESOURCE_READ))],
    id: int,
) -> FacilityDetailView:
    """The resource's detail view. A merged-away ``id`` returns the resource it
    was merged into, with ``requested_resource_id`` set to ``id``."""
    res = await resource_actions.get_resolved(
        session=uow.session, id=id, licensed_sources=licensed_sources(user.claims)
    )
    return resource_to_detail_view(
        resource=res, requested_resource_id=id if res.id != id else None
    )
