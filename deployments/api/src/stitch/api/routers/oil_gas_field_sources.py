from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from stitch.ogsi.model import FacilitySource, FacilitySourceView

from stitch.api.auth import (
    AuthenticatedUser,
    licensed_sources,
    require_user,
)
from stitch.api.auth.permissions import (
    SOURCE_READ_ANY,
    SOURCE_WRITE,
)
from stitch.api.db import og_field_source_actions
from stitch.api.db.config import UnitOfWorkDep
from stitch.api.db.errors import SourceNotFoundError
from stitch.api.entities import (
    FacilityQueryParams,
    PaginatedResponse,
)

router = APIRouter(prefix="/facility-sources", tags=["facility_sources"])


@router.post(
    "/",
    response_model=FacilitySourceView,
    deprecated=True,
)
async def create_facility_source(
    source: FacilitySource,
    uow: UnitOfWorkDep,
    user: Annotated[AuthenticatedUser, Depends(require_user(SOURCE_WRITE))],
) -> FacilitySourceView:
    """Create and return a bare Oil & Gas Field Source. Does not create memberships or associated resource.

    Deprecated: creates a source detached from any resource, which breaks the
    invariant that a source is always attached to at least one resource. Use
    ``POST /facilities/{id}/sources`` to create a source and attach it to a
    resource. This route will be removed once STIT-527 lands.

    Args:
        source: raw source data
        uow: unit of work (db transaction context)
        user: the logged in User

    Returns:
        The FacilitySource_ object with created id
    """
    session = uow.session

    return await og_field_source_actions.create_source(
        session=session, user=user, source=source
    )


@router.get(
    "/",
)
async def query_facility_sources(
    uow: UnitOfWorkDep,
    user: Annotated[AuthenticatedUser, Depends(require_user(SOURCE_READ_ANY))],
    params: Annotated[FacilityQueryParams, Query()],
) -> PaginatedResponse[FacilitySourceView]:
    items, total_count = await og_field_source_actions.query(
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


@router.get(
    "/{id}",
    response_model=FacilitySourceView,
)
async def get_facility(
    id: int,
    uow: UnitOfWorkDep,
    user: Annotated[AuthenticatedUser, Depends(require_user(SOURCE_READ_ANY))],
) -> FacilitySourceView:
    try:
        return await og_field_source_actions.get_source(
            session=uow.session,
            id=id,
            licensed_sources=licensed_sources(user.claims),
        )
    except SourceNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.get(
    "/{id}/detail",
)
async def get_facility_detail(
    id: int,
    uow: UnitOfWorkDep,
    user: Annotated[AuthenticatedUser, Depends(require_user(SOURCE_READ_ANY))],
) -> FacilitySource:
    try:
        return await og_field_source_actions.get_source_detail(
            session=uow.session,
            id=id,
            licensed_sources=licensed_sources(user.claims),
        )
    except SourceNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
