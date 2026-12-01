from types import SimpleNamespace

import pytest
from fastapi import HTTPException, Request

from stitch.llm import auth as auth_module
from stitch.llm.auth import (
    SERVICE_LLM_SUGGEST,
    TokenClaims,
    get_token_claims,
    require_permissions,
)
from stitch.llm.settings import Settings


def _use_auth0(monkeypatch: pytest.MonkeyPatch, verify) -> None:
    """Enable auth and stand in for the Auth0 library's token verification."""
    monkeypatch.setattr(
        auth_module, "get_settings", lambda: Settings(auth_disabled=False)
    )
    monkeypatch.setattr(
        auth_module, "get_auth0", lambda: SimpleNamespace(require_auth=lambda: verify)
    )


def _request(authorization: bytes | None) -> Request:
    headers = [] if authorization is None else [(b"authorization", authorization)]
    return Request({"type": "http", "headers": headers})


@pytest.mark.anyio
async def test_get_token_claims_returns_claims_for_valid_token(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    raw = {"sub": "auth0|1", "name": "U", "permissions": [SERVICE_LLM_SUGGEST]}

    async def verify(_request: Request) -> dict:
        return raw

    _use_auth0(monkeypatch, verify)

    claims = await get_token_claims(_request(b"Bearer t"))

    assert claims == TokenClaims(
        sub="auth0|1", name="U", permissions=frozenset({SERVICE_LLM_SUGGEST}), raw=raw
    )


@pytest.mark.anyio
@pytest.mark.parametrize(
    "authorization",
    [None, b"Basic x", b"Bearer"],
    ids=["missing", "basic", "no-token"],
)
async def test_get_token_claims_rejects_bad_header_with_401(
    monkeypatch: pytest.MonkeyPatch, authorization: bytes | None
) -> None:
    async def verify(_request: Request) -> dict:
        raise AssertionError("a bad header must not reach the Auth0 library")

    _use_auth0(monkeypatch, verify)

    with pytest.raises(HTTPException) as exc_info:
        await get_token_claims(_request(authorization))

    assert exc_info.value.status_code == 401
    assert exc_info.value.headers == {"WWW-Authenticate": "Bearer"}


@pytest.mark.anyio
async def test_get_token_claims_passes_through_library_rejection(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rejection = HTTPException(status_code=401, detail="invalid_token")

    async def verify(_request: Request) -> dict:
        raise rejection

    _use_auth0(monkeypatch, verify)

    with pytest.raises(HTTPException) as exc_info:
        await get_token_claims(_request(b"Bearer t"))

    assert exc_info.value is rejection


@pytest.mark.anyio
async def test_require_permissions_names_missing_permission() -> None:
    claims = TokenClaims(sub="auth0|1", permissions=frozenset({"other:perm"}))

    with pytest.raises(HTTPException) as exc_info:
        await require_permissions(SERVICE_LLM_SUGGEST)(claims)

    assert exc_info.value.status_code == 403
    assert exc_info.value.detail == (
        f"Missing required permission(s): {SERVICE_LLM_SUGGEST}"
    )
