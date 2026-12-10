"""Version 2 of the Stitch API, mounted at ``/api/v2``.

v2 is a separate FastAPI app so it has its own OpenAPI document (and so its own
generated SDK), and so it can change without touching v1. Its routes call the
same ``stitch.api.db`` actions as v1; there are no v2-specific tables.

A mounted app does not inherit the parent's exception handlers, so the ones v2
needs are registered here. Health and ``/auth/me`` reuse v1's routers, so the
frontend can talk to v2 alone. The parent's middleware (CORS, request timing,
tracing) wraps the mount, so it applies to v2 as-is.
"""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError
from starlette.status import (
    HTTP_400_BAD_REQUEST,
    HTTP_404_NOT_FOUND,
    HTTP_503_SERVICE_UNAVAILABLE,
)

from stitch.api.db.errors import (
    InvalidActionError,
    ResourceIntegrityError,
    ResourceNotFoundError,
    SourceIntegrityError,
    SourceNotFoundError,
)

from stitch.api.routers.auth import router as auth_router
from stitch.api.routers.health import router as health_router

from .oil_gas_fields import router as oil_gas_fields_router

_ERROR_STATUS: dict[type[Exception], int] = {
    InvalidActionError: HTTP_400_BAD_REQUEST,
    ResourceIntegrityError: HTTP_400_BAD_REQUEST,
    SourceIntegrityError: HTTP_400_BAD_REQUEST,
    ResourceNotFoundError: HTTP_404_NOT_FOUND,
    SourceNotFoundError: HTTP_404_NOT_FOUND,
}


async def _domain_error_handler(_request: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(
        status_code=_ERROR_STATUS[type(exc)], content={"detail": str(exc)}
    )


async def _db_unavailable_handler(
    _request: Request, _exc: OperationalError
) -> JSONResponse:
    return JSONResponse(
        status_code=HTTP_503_SERVICE_UNAVAILABLE,
        content={"detail": "Database unavailable."},
    )


def create_v2_app() -> FastAPI:
    application = FastAPI(title="Stitch API", version="2")
    application.include_router(auth_router)
    application.include_router(health_router)
    application.include_router(oil_gas_fields_router)
    for error_type in _ERROR_STATUS:
        application.add_exception_handler(error_type, _domain_error_handler)
    application.add_exception_handler(OperationalError, _db_unavailable_handler)
    return application
