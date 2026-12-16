"""Unit tests for the auth package and the /auth/me route."""

from unittest.mock import patch

import pytest
from fastapi import HTTPException
from fastapi_plugin import Auth0FastAPI
from starlette.requests import Request
from starlette.testclient import TestClient

from stitch.api.auth import (
    Auth0AuthProvider,
    AuthProvider,
    AuthSettings,
    DEMO_HIDE_SOURCES_HEADER,
    DevAuthProvider,
    StaticAuthProvider,
    TokenClaims,
    check_permissions,
    get_auth_provider,
    licensed_sources,
    require_auth,
)
from stitch.api.auth.permissions import (
    ALL_PERMISSIONS,
    RESOURCE_READ,
    RESOURCE_WRITE,
    SOURCE_READ_ANY,
    SOURCE_WRITE,
)
from stitch.api.main import app
from stitch.api.settings import Settings

_REQUEST_WITH_TOKEN = Request(
    {"type": "http", "headers": [(b"authorization", b"Bearer token")]}
)


def _build_provider(settings: Settings) -> AuthProvider:
    get_auth_provider.cache_clear()
    with (
        patch("stitch.api.auth.get_settings", return_value=settings),
        patch(
            "stitch.api.auth.get_auth_settings",
            return_value=AuthSettings(
                issuer="https://example.us.auth0.com/", audience="aud"
            ),
        ),
    ):
        return get_auth_provider()


@pytest.mark.parametrize(
    ("auth_disabled", "environment", "expected"),
    [
        (True, "pr-123", StaticAuthProvider),
        (True, "production", RuntimeError),
        (False, "production", Auth0AuthProvider),
    ],
)
def test_get_auth_provider_selects_provider(auth_disabled, environment, expected):
    settings = Settings(auth_disabled=auth_disabled, environment=environment)
    if expected is RuntimeError:
        with pytest.raises(RuntimeError, match="AUTH_DISABLED"):
            _build_provider(settings)
    else:
        assert isinstance(_build_provider(settings), expected)


def test_auth0_provider_domain_comes_from_issuer():
    provider = _build_provider(Settings(auth_disabled=False, environment="production"))
    assert provider.api_client.options.domain == "example.us.auth0.com"


def test_startup_fails_when_auth_disabled_in_production():
    settings = Settings(auth_disabled=True, environment="production")
    with patch("stitch.api.auth.get_settings", return_value=settings):
        with pytest.raises(RuntimeError), TestClient(app):
            pass


@pytest.mark.parametrize(
    ("granted", "required", "allowed"),
    [
        ({RESOURCE_READ, RESOURCE_WRITE}, [RESOURCE_READ, RESOURCE_WRITE], True),
        ({"source:read:lmop"}, [SOURCE_READ_ANY], True),
        ({RESOURCE_READ}, [SOURCE_READ_ANY], False),
        ({SOURCE_READ_ANY}, ["source:read:lmop"], False),
    ],
)
def test_check_permissions(granted, required, allowed):
    if allowed:
        check_permissions(frozenset(granted), required)
    else:
        with pytest.raises(HTTPException) as exc_info:
            check_permissions(frozenset(granted), required)
        assert exc_info.value.status_code == 403


def test_check_permissions_names_missing_permissions():
    with pytest.raises(HTTPException) as exc_info:
        check_permissions(frozenset({RESOURCE_READ}), [RESOURCE_READ, RESOURCE_WRITE])
    assert exc_info.value.detail == "Missing required permission(s): resource:write"


def _auth0_provider(monkeypatch, raw: dict) -> Auth0AuthProvider:
    async def verify(_request):
        return raw

    monkeypatch.setattr(Auth0FastAPI, "require_auth", lambda self, scopes=None: verify)
    return Auth0AuthProvider(domain="example.us.auth0.com", audience="aud")


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("identity", "email"),
    [
        ({"email": "e@x.com", "preferred_username": "p@x.com"}, "e@x.com"),
        ({"preferred_username": "p@x.com"}, "p@x.com"),
    ],
)
async def test_auth0_provider_maps_claims(monkeypatch, identity, email):
    raw = {
        "sub": "auth0|1",
        "name": "U",
        "permissions": [RESOURCE_READ],
        "scope": "openid source:read:lmop",
        **identity,
    }
    provider = _auth0_provider(monkeypatch, raw)

    claims = await provider.authenticate(_REQUEST_WITH_TOKEN)

    assert claims.permissions == {RESOURCE_READ}
    assert (claims.sub, claims.name, claims.email, claims.raw) == (
        "auth0|1",
        "U",
        email,
        raw,
    )


@pytest.mark.anyio
@pytest.mark.parametrize("token", [{}, {"permissions": None}], ids=["missing", "null"])
async def test_auth0_provider_defaults_to_no_permissions(monkeypatch, token):
    provider = _auth0_provider(monkeypatch, {"sub": "auth0|1", **token})

    claims = await provider.authenticate(_REQUEST_WITH_TOKEN)

    assert claims.permissions == frozenset()


@pytest.mark.anyio
async def test_require_auth_enforces_permissions(monkeypatch):
    provider = _auth0_provider(monkeypatch, {"sub": "auth0|1"})
    with pytest.raises(HTTPException) as exc_info:
        await require_auth(RESOURCE_READ)(_REQUEST_WITH_TOKEN, provider)
    assert exc_info.value.status_code == 403


@pytest.mark.anyio
@pytest.mark.parametrize(
    "authorization",
    [None, "Basic abc", "Bearer", "Bearer   ", "Bearer not-a-jwt"],
    ids=["missing", "basic", "no-token", "blank-token", "not-a-jwt"],
)
async def test_auth0_provider_rejects_bad_header_with_401(client, authorization):
    provider = Auth0AuthProvider(domain="example.us.auth0.com", audience="aud")
    app.dependency_overrides[get_auth_provider] = lambda: provider
    headers = {"Authorization": authorization} if authorization is not None else {}

    response = await client.get("/auth/me", headers=headers)

    assert response.status_code == 401, response.text
    assert "WWW-Authenticate" in response.headers


def test_licensed_sources_keeps_only_known_source_reads():
    claims = TokenClaims(
        sub="test|user",
        permissions=frozenset(
            {
                "source:read:osm",
                "source:read:lmop",
                "source:read:bogus",
                SOURCE_READ_ANY,
                SOURCE_WRITE,
                RESOURCE_READ,
            }
        ),
    )
    assert licensed_sources(claims) == {"osm", "lmop"}


@pytest.mark.anyio
async def test_auth_me(client, grant):
    known = (await client.get("/auth/me")).json()
    assert known["user"]["id"] == 1
    assert known["claims"]["permissions"] == sorted(ALL_PERMISSIONS)

    grant({RESOURCE_READ}, sub="auth0|unknown")
    response = await client.get("/auth/me")

    assert response.json() == {
        "user": None,
        "claims": {
            "sub": "auth0|unknown",
            "email": "test@test.com",
            "name": "Test User",
            "permissions": [RESOURCE_READ],
            "raw": {},
        },
    }


def _dev_request(hide_sources: str | None) -> Request:
    headers = []
    if hide_sources is not None:
        headers.append((b"x-stitch-demo-hide-sources", hide_sources.encode()))
    return Request({"type": "http", "headers": headers})


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("header", "hidden"),
    [
        (None, set()),
        ("", set()),
        ("lmop", {"lmop"}),
        ("waste_atlas", {"waste_atlas"}),
        (" lmop , waste_atlas ", {"lmop", "waste_atlas"}),
    ],
)
async def test_dev_provider_hides_requested_restricted_sources(header, hidden):
    provider = _build_provider(Settings(auth_disabled=True, environment="dev"))
    assert isinstance(provider, DevAuthProvider)

    claims = await provider.authenticate(_dev_request(header))

    assert claims.permissions == ALL_PERMISSIONS - {
        f"source:read:{key}" for key in hidden
    }
    assert licensed_sources(claims).isdisjoint(hidden)


@pytest.mark.anyio
@pytest.mark.parametrize("header", ["ghgrp", "lmop,nonsense"])
async def test_dev_provider_rejects_hiding_anything_but_restricted_sources(header):
    provider = _build_provider(Settings(auth_disabled=True, environment="dev"))

    with pytest.raises(HTTPException) as exc_info:
        await provider.authenticate(_dev_request(header))

    assert exc_info.value.status_code == 400
    assert DEMO_HIDE_SOURCES_HEADER in exc_info.value.detail
