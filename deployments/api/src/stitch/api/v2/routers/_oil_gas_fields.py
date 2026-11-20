from stitch.api.v2.auth import require_auth, licensed_sources
from stitch.api.v2.typings import TokenClaims
from stitch.api.entities import (
    OGFieldQueryParams,
    PaginatedResponse,
    OGFieldFilterParams,
    OGFieldFilterOptionsResponse,
)
from typing import Annotated
from stitch.api.db.config import UnitOfWorkDep
import stitch.api.db.og_field_resource_actions as resource_actions
from fastapi import APIRouter, Query, Depends

router = APIRouter(tags=["oil-gas-fields"])


@router.post("/")
def create_resource(): ...


@router.get("/")
async def query_resources(
    uow: UnitOfWorkDep,
    claims: Annotated[TokenClaims, Depends(require_auth())],
    params: Annotated[OGFieldQueryParams, Query()],
):
    items, total_count = await resource_actions.query(
        session=uow.session,
        params=params,
        licensed_sources=licensed_sources(claims),
    )
    return PaginatedResponse(
        items=items,
        total_count=total_count,
        page=params.page,
        page_size=params.page_size,
    )


@router.get("/filter-options")
async def get_resource_filter_options(
    *,
    uow: UnitOfWorkDep,
    claims: Annotated[TokenClaims, Depends(require_auth())],
    params: Annotated[OGFieldFilterParams, Query()],
) -> OGFieldFilterOptionsResponse:
    opts = await resource_actions.filter_options(
        session=uow.session,
        params=params,
        licensed_sources=licensed_sources(claims),
    )
    return OGFieldFilterOptionsResponse(**opts)


@router.get("/{id}")
def get_resource_by_id(id: int): ...


@router.get("/{id}/suggest")
def get_attribute_suggestions(id: int): ...


@router.put("/{id}")
def replace_resource(id: int): ...


@router.patch("/{id}")
def update_resource(id: int): ...
