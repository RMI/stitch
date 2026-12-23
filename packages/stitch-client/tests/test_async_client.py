from __future__ import annotations

import json
from typing import Any

import httpx
import pytest
from pydantic import ValidationError
from stitch.ogsi.model import OGFieldResource

from stitch.client import (
    AsyncStitchClient,
    MAX_PAGE_SIZE,
    STITCH_CLIENT_BEARER_TOKEN_ENV_VAR,
    StitchAPIError,
    env_bearer_token_headers_provider,
)


def make_client(
    handler,
    *,
    base_url: str = "http://example.test/api/v2",
    headers_provider=None,
    **client_kwargs,
) -> tuple[AsyncStitchClient, httpx.AsyncClient]:
    raw_client = httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
        base_url=base_url,
    )
    client = AsyncStitchClient(
        headers_provider=headers_provider,
        client=raw_client,
        **client_kwargs,
    )
    return client, raw_client


def make_valid_og_field_payload() -> dict[str, Any]:
    return {
        "id": None,
        "source_data": [
            {
                "id": None,
                "source": "gem",
                "name": "Alpha Field",
                "country": "USA",
                "source_record": {
                    "observed_at": "2026-01-01T00:00:00Z",
                    "producer": "test",
                    "payload": {"kind": "fixture"},
                },
            }
        ],
        "constituents": [],
    }


@pytest.mark.anyio
async def test_injected_client_allows_omitting_base_url() -> None:
    raw_client = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(200, json={"items": [], "total_pages": 1})
        ),
        base_url="http://example.test/api/v2",
    )

    client = AsyncStitchClient(client=raw_client)

    payload = await client.list_oil_gas_fields_page()

    assert payload == {"items": [], "total_pages": 1}

    await raw_client.aclose()


@pytest.mark.anyio
async def test_aclose_does_not_close_injected_client() -> None:
    raw_client = httpx.AsyncClient(base_url="http://example.test/api/v2")
    client = AsyncStitchClient(client=raw_client)

    await client.aclose()

    assert raw_client.is_closed is False

    await raw_client.aclose()


@pytest.mark.anyio
async def test_aclose_closes_owned_client() -> None:
    client = AsyncStitchClient(base_url="http://example.test/api/v2")
    raw_client = client._client

    await client.aclose()

    assert raw_client.is_closed is True


def test_init_requires_base_url_without_injected_client() -> None:
    with pytest.raises(ValueError) as exc_info:
        AsyncStitchClient()

    assert str(exc_info.value) == "base_url is required when client is not provided"


@pytest.mark.anyio
async def test_init_rejects_base_url_when_client_is_injected() -> None:
    raw_client = httpx.AsyncClient(base_url="http://example.test/api/v2")

    with pytest.raises(ValueError) as exc_info:
        AsyncStitchClient(
            base_url="http://example.test/api/v2",
            client=raw_client,
        )

    assert (
        str(exc_info.value)
        == "base_url cannot be provided when client is already configured"
    )

    await raw_client.aclose()


@pytest.mark.anyio
async def test_init_rejects_timeout_when_client_is_injected() -> None:
    raw_client = httpx.AsyncClient(base_url="http://example.test/api/v2")

    with pytest.raises(ValueError) as exc_info:
        AsyncStitchClient(
            timeout=10.0,
            client=raw_client,
        )

    assert (
        str(exc_info.value)
        == "timeout cannot be provided when client is already configured"
    )

    await raw_client.aclose()


@pytest.mark.anyio
async def test_headers_provider_is_applied_to_each_request() -> None:
    calls = {"count": 0}
    captured: list[str | None] = []

    def headers_provider() -> dict[str, str]:
        calls["count"] += 1
        return {"X-Call": str(calls["count"])}

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request.headers.get("X-Call"))
        return httpx.Response(200, json={"items": [], "total_pages": 1})

    client, raw_client = make_client(handler, headers_provider=headers_provider)

    await client.list_oil_gas_fields_page()
    await client.list_oil_gas_fields_page(page=2)

    assert captured == ["1", "2"]

    await raw_client.aclose()


@pytest.mark.anyio
async def test_env_bearer_token_mode_sends_token_on_requests(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(STITCH_CLIENT_BEARER_TOKEN_ENV_VAR, "env-token-123")
    captured: list[str | None] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request.headers.get("Authorization"))
        return httpx.Response(200, json={"items": [], "total_pages": 1})

    client, raw_client = make_client(
        handler,
        headers_provider=env_bearer_token_headers_provider(),
    )

    await client.list_oil_gas_fields_page()

    assert captured == ["Bearer env-token-123"]

    await raw_client.aclose()


def test_env_bearer_token_headers_provider_rejects_missing_token(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv(STITCH_CLIENT_BEARER_TOKEN_ENV_VAR, raising=False)
    provider = env_bearer_token_headers_provider()

    with pytest.raises(ValueError) as exc_info:
        provider()

    assert str(exc_info.value) == f"{STITCH_CLIENT_BEARER_TOKEN_ENV_VAR} must be set"


def test_env_bearer_token_headers_provider_rejects_blank_token(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(STITCH_CLIENT_BEARER_TOKEN_ENV_VAR, "   ")
    provider = env_bearer_token_headers_provider()

    with pytest.raises(ValueError) as exc_info:
        provider()

    assert str(exc_info.value) == f"{STITCH_CLIENT_BEARER_TOKEN_ENV_VAR} must be set"


@pytest.mark.anyio
async def test_wait_for_health_succeeds_after_retry() -> None:
    calls: list[int] = []
    observed_timeouts: list[dict[str, float]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(len(calls) + 1)
        observed_timeouts.append(request.extensions["timeout"])
        assert request.url.path == "/api/v2/health"
        if len(calls) == 1:
            return httpx.Response(503, text="warming up")
        return httpx.Response(200, json={"ok": True})

    client, raw_client = make_client(handler)

    await client.wait_for_health(retries=2, delay=0)

    assert calls == [1, 2]
    assert observed_timeouts == [
        {"connect": 2.0, "read": 2.0, "write": 2.0, "pool": 2.0},
        {"connect": 2.0, "read": 2.0, "write": 2.0, "pool": 2.0},
    ]

    await raw_client.aclose()


@pytest.mark.anyio
async def test_wait_for_health_raises_after_retries_are_exhausted() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, text="still starting")

    client, raw_client = make_client(handler)

    with pytest.raises(RuntimeError) as exc_info:
        await client.wait_for_health(retries=2, delay=0)

    assert str(exc_info.value) == "GET /health did not become ready in time"

    await raw_client.aclose()


# --- opt-in retry on transient statuses -------------------------------------


@pytest.mark.anyio
async def test_retry_statuses_retries_then_succeeds() -> None:
    calls: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(len(calls) + 1)
        if len(calls) == 1:
            return httpx.Response(503, text="unavailable")
        return httpx.Response(200, json={"ok": True})

    client, raw_client = make_client(
        handler, retry_statuses=frozenset({503}), backoff_base_seconds=0
    )

    assert await client.get_auth_me() == {"ok": True}
    assert calls == [1, 2]

    await raw_client.aclose()


@pytest.mark.anyio
async def test_retry_statuses_raises_after_attempts_exhausted() -> None:
    calls: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(len(calls) + 1)
        return httpx.Response(503, text="still unavailable")

    client, raw_client = make_client(
        handler,
        retry_statuses=frozenset({503}),
        max_attempts=3,
        backoff_base_seconds=0,
    )

    with pytest.raises(StitchAPIError) as exc_info:
        await client.get_auth_me()

    assert exc_info.value.status_code == 503
    assert calls == [1, 2, 3]

    await raw_client.aclose()


@pytest.mark.anyio
async def test_status_not_in_retry_set_fast_fails() -> None:
    calls: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(len(calls) + 1)
        return httpx.Response(422, text="unprocessable")

    client, raw_client = make_client(handler, retry_statuses=frozenset({503}))

    with pytest.raises(StitchAPIError) as exc_info:
        await client.get_auth_me()

    assert exc_info.value.status_code == 422
    assert calls == [1]  # a non-listed status is never retried

    await raw_client.aclose()


@pytest.mark.anyio
async def test_default_client_does_not_retry_statuses() -> None:
    """No ``retry_statuses`` (the default) preserves fast-fail on a 5xx, so
    existing callers are unaffected."""
    calls: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(len(calls) + 1)
        return httpx.Response(503, text="unavailable")

    client, raw_client = make_client(handler)

    with pytest.raises(StitchAPIError):
        await client.get_auth_me()

    assert calls == [1]

    await raw_client.aclose()


@pytest.mark.anyio
async def test_post_is_not_retried_on_5xx_status() -> None:
    """A listed 5xx is not retried on a non-idempotent POST: the request may
    have already taken effect, so re-sending it could duplicate the write."""
    calls: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(len(calls) + 1)
        return httpx.Response(503, text="unavailable")

    client, raw_client = make_client(
        handler, retry_statuses=frozenset({503}), backoff_base_seconds=0
    )

    with pytest.raises(StitchAPIError) as exc_info:
        await client.create_merge_candidate([1, 2])

    assert exc_info.value.status_code == 503
    assert calls == [1]  # POST + 5xx: fast-fail, no retry

    await raw_client.aclose()


@pytest.mark.anyio
async def test_post_is_retried_on_429_status() -> None:
    """A listed status < 500 (e.g. 429) is unprocessed, so it retries even on a
    non-idempotent POST."""
    calls: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(len(calls) + 1)
        if len(calls) == 1:
            return httpx.Response(429, text="slow down")
        return httpx.Response(200, json={"created": [{"id": 5}], "skipped": []})

    client, raw_client = make_client(
        handler, retry_statuses=frozenset({429}), backoff_base_seconds=0
    )

    assert await client.create_merge_candidate([1, 2]) == {
        "created": [{"id": 5}],
        "skipped": [],
    }
    assert calls == [1, 2]

    await raw_client.aclose()


@pytest.mark.anyio
async def test_post_is_not_retried_on_post_send_transport_error() -> None:
    """A read timeout may follow a write the server already applied, so it is not
    retried on a non-idempotent POST."""
    calls: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(len(calls) + 1)
        raise httpx.ReadTimeout("read timed out", request=request)

    client, raw_client = make_client(handler, backoff_base_seconds=0)

    with pytest.raises(httpx.ReadTimeout):
        await client.create_merge_candidate([1, 2])

    assert calls == [1]  # POST + post-send transport error: no retry

    await raw_client.aclose()


@pytest.mark.anyio
async def test_post_is_retried_on_connect_error() -> None:
    """A connect failure never reached the server, so it is safe to retry even a
    non-idempotent POST."""
    calls: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(len(calls) + 1)
        if len(calls) == 1:
            raise httpx.ConnectError("connection refused", request=request)
        return httpx.Response(200, json={"created": [{"id": 5}], "skipped": []})

    client, raw_client = make_client(handler, backoff_base_seconds=0)

    assert await client.create_merge_candidate([1, 2]) == {
        "created": [{"id": 5}],
        "skipped": [],
    }
    assert calls == [1, 2]

    await raw_client.aclose()


def test_negative_backoff_base_seconds_is_rejected() -> None:
    with pytest.raises(ValueError, match="backoff_base_seconds must be >= 0"):
        AsyncStitchClient(
            base_url="http://example.test/api/v2", backoff_base_seconds=-1.0
        )


@pytest.mark.anyio
async def test_retry_after_header_is_honored(monkeypatch: pytest.MonkeyPatch) -> None:
    import stitch.client.async_client as async_client_module

    slept: list[float] = []

    async def fake_sleep(delay: float) -> None:
        slept.append(delay)

    monkeypatch.setattr(async_client_module.asyncio, "sleep", fake_sleep)

    def handler(request: httpx.Request) -> httpx.Response:
        if not slept:
            return httpx.Response(429, headers={"Retry-After": "7"})
        return httpx.Response(200, json={"ok": True})

    client, raw_client = make_client(
        handler, retry_statuses=frozenset({429}), backoff_base_seconds=0.5
    )

    assert await client.get_auth_me() == {"ok": True}
    # The header wins over the 0.5s exponential backoff.
    assert slept == [7.0]

    await raw_client.aclose()


@pytest.mark.anyio
async def test_list_oil_gas_fields_page_sends_expected_request() -> None:
    captured: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["method"] = request.method
        captured["path"] = request.url.path
        captured["query"] = request.url.query.decode("utf-8")
        return httpx.Response(
            200,
            json={
                "items": [{"id": 1, "data": {"name": "Alpha", "country": "US"}}],
                "total_pages": 1,
            },
        )

    client, raw_client = make_client(handler)

    payload = await client.list_oil_gas_fields_page(page=3, page_size=25)

    assert payload["items"][0]["id"] == 1
    assert captured == {
        "method": "GET",
        "path": "/api/v2/oil-gas-fields",
        "query": "page=3&page_size=25",
    }

    await raw_client.aclose()


@pytest.mark.anyio
async def test_list_oil_gas_fields_page_sends_filter_params() -> None:
    captured: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["query"] = dict(request.url.params)
        return httpx.Response(200, json={"items": [], "total_pages": 1})

    client, raw_client = make_client(handler)

    await client.list_oil_gas_fields_page(
        page=1,
        page_size=50,
        q="Ghawar",
        name="Ghawar",
        country="Saudi Arabia",
    )

    assert captured["query"] == {
        "page": "1",
        "page_size": "50",
        "q": "Ghawar",
        "name": "Ghawar",
        "country": "Saudi Arabia",
    }

    await raw_client.aclose()


@pytest.mark.anyio
async def test_list_oil_gas_fields_page_omits_unset_filters() -> None:
    captured: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["query"] = request.url.query.decode("utf-8")
        return httpx.Response(200, json={"items": [], "total_pages": 1})

    client, raw_client = make_client(handler)

    await client.list_oil_gas_fields_page(q="Ghawar")

    assert captured["query"] == "page=1&page_size=50&q=Ghawar"

    await raw_client.aclose()


@pytest.mark.anyio
async def test_iter_oil_gas_fields_streams_items_across_pages() -> None:
    calls: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        page = int(request.url.params["page"])
        calls.append(page)
        payloads = {
            1: {
                "items": [
                    {"id": 1, "data": {"name": "Alpha"}},
                    {"id": 2, "data": {"name": "Beta"}},
                ],
                "total_pages": 2,
            },
            2: {
                "items": [{"id": 3, "data": {"name": "Gamma"}}],
                "total_pages": 2,
            },
        }
        return httpx.Response(200, json=payloads[page])

    client, raw_client = make_client(handler)

    collected = [item["id"] async for item in client.iter_oil_gas_fields(page_size=2)]

    assert calls == [1, 2]
    assert collected == [1, 2, 3]

    await raw_client.aclose()


@pytest.mark.anyio
async def test_iter_oil_gas_fields_respects_max_pages_and_forwards_q() -> None:
    captured_q: list[str | None] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured_q.append(request.url.params.get("q"))
        page = int(request.url.params["page"])
        return httpx.Response(
            200,
            json={
                "items": [{"id": page * 10 + 1}, {"id": page * 10 + 2}],
                "total_pages": 50,
            },
        )

    client, raw_client = make_client(handler)

    collected = [
        item["id"]
        async for item in client.iter_oil_gas_fields(
            start_page=1, page_size=2, max_pages=2, q="Alpha"
        )
    ]

    assert collected == [11, 12, 21, 22]
    assert captured_q == ["Alpha", "Alpha"]

    await raw_client.aclose()


@pytest.mark.anyio
async def test_list_merge_candidates_page_sends_expected_request() -> None:
    captured: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["method"] = request.method
        captured["path"] = request.url.path
        captured["params"] = list(request.url.params.multi_items())
        return httpx.Response(
            200,
            json={"items": [], "total_count": 0, "page": 2, "page_size": 10},
        )

    client, raw_client = make_client(handler)

    payload = await client.list_merge_candidates_page(
        page=2, page_size=10, status=["PENDING", "DENIED"]
    )

    assert payload["page"] == 2
    assert captured == {
        "method": "GET",
        "path": "/api/v2/oil-gas-fields/merges",
        "params": [
            ("page", "2"),
            ("page_size", "10"),
            # Pinned oldest first, so a scan isn't shifted by new candidates.
            ("sort_by", "created"),
            ("sort_order", "asc"),
            ("status", "PENDING"),
            ("status", "DENIED"),
        ],
    }

    await raw_client.aclose()


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("status", "error"),
    [("PENDING", TypeError), (b"PENDING", TypeError), ([], ValueError)],
)
async def test_list_merge_candidates_page_rejects_a_bare_string_or_empty_status(
    status: Any, error: type[Exception]
) -> None:
    """A bare string would be split into single letters, and an empty sequence
    vanishes from the query string and would select every status, so both are
    refused before the request goes out."""
    called = False

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal called
        called = True
        return httpx.Response(200, json={"items": [], "total_pages": 1})

    client, raw_client = make_client(handler)

    with pytest.raises(error):
        await client.list_merge_candidates_page(status=status)
    assert not called

    await raw_client.aclose()


@pytest.mark.anyio
async def test_list_merge_candidates_page_rejects_non_object_payload() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=[{"id": 1}])

    client, raw_client = make_client(handler)

    with pytest.raises(StitchAPIError):
        await client.list_merge_candidates_page()

    await raw_client.aclose()


@pytest.mark.anyio
async def test_list_merge_candidates_page_validates_page_size() -> None:
    client, raw_client = make_client(lambda request: httpx.Response(200, json={}))

    with pytest.raises(ValueError, match="page_size"):
        await client.list_merge_candidates_page(page_size=201)

    await raw_client.aclose()


@pytest.mark.anyio
async def test_iter_merge_candidates_follows_total_pages() -> None:
    requested_pages: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        page = int(request.url.params["page"])
        requested_pages.append(page)
        items = {1: [{"id": 3}, {"id": 2}], 2: [{"id": 1}]}[page]
        return httpx.Response(
            200,
            json={
                "items": items,
                "total_count": 3,
                "page": page,
                "page_size": 2,
                "total_pages": 2,
            },
        )

    client, raw_client = make_client(handler)

    ids = [c["id"] async for c in client.iter_merge_candidates(page_size=2)]

    assert ids == [3, 2, 1]
    assert requested_pages == [1, 2]

    await raw_client.aclose()


@pytest.mark.anyio
async def test_collect_oil_gas_fields_follows_total_pages() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        page = int(request.url.params["page"])
        payloads = {
            1: {
                "items": [
                    {"id": 1, "data": {"name": "Alpha", "country": "US"}},
                    {"id": 2, "data": {"name": "Beta", "country": "CA"}},
                ],
                "total_pages": 2,
            },
            2: {
                "items": [
                    {"id": 3, "data": {"name": "Gamma", "country": "MX"}},
                ],
                "total_pages": 2,
            },
        }
        return httpx.Response(200, json=payloads[page])

    client, raw_client = make_client(handler)

    items, pages_fetched = await client.collect_oil_gas_fields(
        start_page=1,
        page_size=2,
    )

    assert pages_fetched == 2
    assert [item["id"] for item in items] == [1, 2, 3]

    await raw_client.aclose()


@pytest.mark.anyio
async def test_collect_oil_gas_fields_stops_when_page_is_short() -> None:
    calls: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        page = int(request.url.params["page"])
        calls.append(page)
        payloads = {
            5: {
                "items": [
                    {"id": 10, "data": {"name": "Alpha", "country": "US"}},
                    {"id": 11, "data": {"name": "Beta", "country": "CA"}},
                ],
            },
            6: {
                "items": [
                    {"id": 12, "data": {"name": "Gamma", "country": "MX"}},
                ],
            },
        }
        return httpx.Response(200, json=payloads[page])

    client, raw_client = make_client(handler)

    items, pages_fetched = await client.collect_oil_gas_fields(
        start_page=5,
        page_size=2,
    )

    assert calls == [5, 6]
    assert pages_fetched == 2
    assert [item["id"] for item in items] == [10, 11, 12]

    await raw_client.aclose()


@pytest.mark.anyio
async def test_collect_oil_gas_fields_treats_non_list_items_as_empty() -> None:
    calls: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(int(request.url.params["page"]))
        return httpx.Response(200, json={"items": {"not": "a-list"}})

    client, raw_client = make_client(handler)

    items, pages_fetched = await client.collect_oil_gas_fields()

    assert calls == [1]
    assert items == []
    assert pages_fetched == 1

    await raw_client.aclose()


@pytest.mark.anyio
async def test_collect_oil_gas_fields_does_not_stop_on_filtered_full_page() -> None:
    calls: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        page = int(request.url.params["page"])
        calls.append(page)
        payloads = {
            1: {
                "items": [
                    {"id": 1, "data": {"name": "Alpha", "country": "US"}},
                    "not-a-dict",
                ],
                "total_pages": 2,
            },
            2: {
                "items": [
                    {"id": 2, "data": {"name": "Beta", "country": "CA"}},
                ],
                "total_pages": 2,
            },
        }
        return httpx.Response(200, json=payloads[page])

    client, raw_client = make_client(handler)

    items, pages_fetched = await client.collect_oil_gas_fields(page_size=2)

    assert calls == [1, 2]
    assert pages_fetched == 2
    assert [item["id"] for item in items] == [1, 2]

    await raw_client.aclose()


@pytest.mark.anyio
async def test_collect_oil_gas_fields_respects_max_pages() -> None:
    calls: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        page = int(request.url.params["page"])
        calls.append(page)
        return httpx.Response(
            200,
            json={
                "items": [
                    {"id": page * 100 + 1},
                    {"id": page * 100 + 2},
                ],
                "total_pages": 50,
            },
        )

    client, raw_client = make_client(handler)

    items, pages_fetched = await client.collect_oil_gas_fields(
        start_page=2,
        page_size=2,
        max_pages=2,
    )

    assert calls == [2, 3]
    assert pages_fetched == 2
    assert [item["id"] for item in items] == [201, 202, 301, 302]

    await raw_client.aclose()


@pytest.mark.anyio
async def test_create_oil_gas_field_sends_expected_request() -> None:
    captured: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["method"] = request.method
        captured["path"] = request.url.path
        captured["body"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(200, json={"id": 7})

    client, raw_client = make_client(handler)

    validated_payload = make_valid_og_field_payload()
    payload = await client.create_oil_gas_field(validated_payload)

    assert payload == {"id": 7}
    assert captured == {
        "method": "POST",
        "path": "/api/v2/oil-gas-fields",
        "body": validated_payload,
    }

    await raw_client.aclose()


@pytest.mark.anyio
async def test_create_oil_gas_field_accepts_typed_model() -> None:
    captured: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(200, json={"id": 7})

    client, raw_client = make_client(handler)
    model_payload = OGFieldResource.model_validate(make_valid_og_field_payload())

    await client.create_oil_gas_field(model_payload)

    assert captured["body"] == make_valid_og_field_payload()

    await raw_client.aclose()


@pytest.mark.anyio
async def test_create_oil_gas_field_rejects_invalid_mapping_before_request() -> None:
    called = False

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal called
        called = True
        return httpx.Response(200, json={"id": 7})

    client, raw_client = make_client(handler)

    with pytest.raises(ValidationError):
        await client.create_oil_gas_field(
            {
                "id": None,
                "source_data": [
                    {
                        "source": "gem",
                        "country": "USA",
                    }
                ],
            }
        )

    assert called is False

    await raw_client.aclose()


@pytest.mark.anyio
async def test_create_merge_candidate_sends_expected_request() -> None:
    captured: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["method"] = request.method
        captured["path"] = request.url.path
        captured["body"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(
            200, json={"created": [{"resource_ids": [7, 8]}], "skipped": []}
        )

    client, raw_client = make_client(handler)

    payload = await client.create_merge_candidate([7, 8])

    assert payload == {"created": [{"resource_ids": [7, 8]}], "skipped": []}
    assert captured == {
        "method": "POST",
        "path": "/api/v2/oil-gas-fields/merges",
        "body": [{"resource_ids": [7, 8]}],
    }

    await raw_client.aclose()


@pytest.mark.parametrize("page_size", [0, 201, 1000])
@pytest.mark.anyio
async def test_list_oil_gas_fields_page_rejects_out_of_range_page_size(
    page_size: int,
) -> None:
    """The resource list route shares the server's 1..200 cap."""
    called = False

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal called
        called = True
        return httpx.Response(200, json={"items": [], "total_pages": 1})

    client, raw_client = make_client(handler)

    with pytest.raises(ValueError) as exc_info:
        await client.list_oil_gas_fields_page(page_size=page_size)

    assert "page_size must be between 1 and 200" in str(exc_info.value)
    assert called is False

    await raw_client.aclose()


@pytest.mark.anyio
async def test_iter_oil_gas_fields_rejects_out_of_range_page_size() -> None:
    """The guard reaches the iter_/collect_ wrappers through the page fetch."""
    called = False

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal called
        called = True
        return httpx.Response(200, json={"items": [], "total_pages": 1})

    client, raw_client = make_client(handler)

    with pytest.raises(ValueError):
        [item async for item in client.iter_oil_gas_fields(page_size=201)]

    assert called is False

    await raw_client.aclose()


@pytest.mark.anyio
async def test_list_oil_gas_fields_page_rejects_page_below_one() -> None:
    called = False

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal called
        called = True
        return httpx.Response(200, json={"items": [], "total_pages": 1})

    client, raw_client = make_client(handler)

    with pytest.raises(ValueError, match="page must be >= 1"):
        await client.list_oil_gas_fields_page(page=0)

    assert called is False

    await raw_client.aclose()


def test_max_page_size_is_publicly_exported() -> None:
    """Callers sizing a full scan should not reach into the private module."""
    import stitch.client

    assert stitch.client.MAX_PAGE_SIZE == 200
    assert "MAX_PAGE_SIZE" in stitch.client.__all__


@pytest.mark.anyio
async def test_list_oil_gas_field_sources_page_sends_expected_request() -> None:
    """Path, method, and the stable-scan sort defaults reach the wire."""
    captured: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["method"] = request.method
        captured["path"] = request.url.path
        captured["query"] = request.url.query.decode("utf-8")
        return httpx.Response(
            200,
            json={
                "items": [
                    {"id": 1, "source": "gem", "name": "Alpha", "country": "USA"}
                ],
                "total_count": 1,
                "page": 1,
                "page_size": 50,
                "total_pages": 1,
            },
        )

    client, raw_client = make_client(handler)

    payload = await client.list_oil_gas_field_sources_page()

    assert payload["items"][0]["source"] == "gem"
    assert captured == {
        "method": "GET",
        "path": "/api/v2/oil-gas-fields/sources",
        "query": "page=1&page_size=50&sort_by=id&sort_order=asc",
    }

    await raw_client.aclose()


@pytest.mark.anyio
async def test_list_oil_gas_field_sources_page_repeats_source_param() -> None:
    """A sequence of source keys serializes as repeated params, not a CSV value."""
    captured: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        # dict(request.url.params) would collapse the repeats to the first value.
        captured["source"] = request.url.params.get_list("source")
        captured["query"] = request.url.query.decode("utf-8")
        return httpx.Response(200, json={"items": [], "total_pages": 1})

    client, raw_client = make_client(handler)

    await client.list_oil_gas_field_sources_page(source=["gem", "wm"])

    assert captured["source"] == ["gem", "wm"]
    assert captured["query"].endswith("&source=gem&source=wm")

    await raw_client.aclose()


@pytest.mark.anyio
async def test_list_oil_gas_field_sources_page_omits_source_when_unset() -> None:
    captured: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["query"] = request.url.query.decode("utf-8")
        return httpx.Response(200, json={"items": [], "total_pages": 1})

    client, raw_client = make_client(handler)

    await client.list_oil_gas_field_sources_page()

    assert "source" not in captured["query"]

    await raw_client.aclose()


@pytest.mark.anyio
async def test_list_oil_gas_field_sources_page_rejects_empty_source() -> None:
    """An empty sequence vanishes from the query string and would select *every*
    source, so it is refused before the request goes out."""
    called = False

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal called
        called = True
        return httpx.Response(200, json={"items": [], "total_pages": 1})

    client, raw_client = make_client(handler)

    with pytest.raises(ValueError) as exc_info:
        await client.list_oil_gas_field_sources_page(source=[])

    assert str(exc_info.value) == "source must not be empty when provided"
    assert called is False

    await raw_client.aclose()


@pytest.mark.parametrize("source", ["gem", b"gem"])
@pytest.mark.anyio
async def test_list_oil_gas_field_sources_page_rejects_a_bare_string_source(
    source: str | bytes,
) -> None:
    """A bare string is a Sequence, so list("gem") would send source=g&source=e
    &source=m. The API rejects those as invalid enum values, surfacing a 422 far
    from the actual mistake -- so refuse before the request."""
    called = False

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal called
        called = True
        return httpx.Response(200, json={"items": [], "total_pages": 1})

    client, raw_client = make_client(handler)

    with pytest.raises(TypeError) as exc_info:
        await client.list_oil_gas_field_sources_page(source=source)

    assert "not a bare" in str(exc_info.value)
    assert called is False

    await raw_client.aclose()


@pytest.mark.anyio
async def test_iter_oil_gas_field_sources_rejects_a_bare_string_source() -> None:
    """The guard reaches the streaming wrapper through the page fetch."""
    called = False

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal called
        called = True
        return httpx.Response(200, json={"items": [], "total_pages": 1})

    client, raw_client = make_client(handler)

    with pytest.raises(TypeError):
        [item async for item in client.iter_oil_gas_field_sources(source="gem")]

    assert called is False

    await raw_client.aclose()


@pytest.mark.parametrize("page_size", [0, 201, 1000])
@pytest.mark.anyio
async def test_list_oil_gas_field_sources_page_rejects_out_of_range_page_size(
    page_size: int,
) -> None:
    """The server caps page_size at 200; fail locally instead of on a 422."""
    called = False

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal called
        called = True
        return httpx.Response(200, json={"items": [], "total_pages": 1})

    client, raw_client = make_client(handler)

    with pytest.raises(ValueError) as exc_info:
        await client.list_oil_gas_field_sources_page(page_size=page_size)

    assert "page_size must be between 1 and 200" in str(exc_info.value)
    assert called is False

    await raw_client.aclose()


@pytest.mark.anyio
async def test_list_oil_gas_field_sources_page_accepts_max_page_size() -> None:
    captured: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["page_size"] = request.url.params["page_size"]
        return httpx.Response(200, json={"items": [], "total_pages": 1})

    client, raw_client = make_client(handler)

    await client.list_oil_gas_field_sources_page(page_size=MAX_PAGE_SIZE)

    assert captured["page_size"] == "200"

    await raw_client.aclose()


@pytest.mark.anyio
async def test_iter_oil_gas_field_sources_streams_items_across_pages() -> None:
    calls: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        page = int(request.url.params["page"])
        calls.append(page)
        payloads = {
            1: {
                "items": [
                    {"id": 1, "source": "gem", "name": "Alpha"},
                    {"id": 2, "source": "gem", "name": "Beta"},
                ],
                "total_count": 3,
                "total_pages": 2,
            },
            2: {
                "items": [{"id": 3, "source": "gem", "name": "Gamma"}],
                "total_count": 3,
                "total_pages": 2,
            },
        }
        return httpx.Response(200, json=payloads[page])

    client, raw_client = make_client(handler)

    collected = [
        item["id"]
        async for item in client.iter_oil_gas_field_sources(page_size=2, source=["gem"])
    ]

    assert calls == [1, 2]
    assert collected == [1, 2, 3]

    await raw_client.aclose()


@pytest.mark.anyio
async def test_iter_oil_gas_field_sources_forwards_source_on_every_page() -> None:
    """The source filter must survive into page 2+, not just the first request."""
    captured: list[list[str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request.url.params.get_list("source"))
        page = int(request.url.params["page"])
        return httpx.Response(
            200,
            json={
                "items": [{"id": page * 10 + 1}, {"id": page * 10 + 2}],
                "total_count": 100,
                "total_pages": 50,
            },
        )

    client, raw_client = make_client(handler)

    collected = [
        item["id"]
        async for item in client.iter_oil_gas_field_sources(
            page_size=2, max_pages=2, source=["gem"]
        )
    ]

    assert collected == [11, 12, 21, 22]
    assert captured == [["gem"], ["gem"]]

    await raw_client.aclose()


@pytest.mark.anyio
async def test_iter_oil_gas_field_sources_yields_nothing_when_empty() -> None:
    """An empty first page ends the walk without a second request."""
    calls: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(int(request.url.params["page"]))
        return httpx.Response(
            200,
            json={
                "items": [],
                "total_count": 0,
                "page": 1,
                "page_size": 50,
                "total_pages": 0,
            },
        )

    client, raw_client = make_client(handler)

    collected = [item async for item in client.iter_oil_gas_field_sources()]

    assert calls == [1]
    assert collected == []

    await raw_client.aclose()


@pytest.mark.anyio
async def test_iter_oil_gas_field_sources_stops_on_short_page() -> None:
    """Terminates on a short page even when total_pages is absent."""
    calls: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        page = int(request.url.params["page"])
        calls.append(page)
        payloads = {
            1: {"items": [{"id": 1}, {"id": 2}]},
            2: {"items": [{"id": 3}]},
        }
        return httpx.Response(200, json=payloads[page])

    client, raw_client = make_client(handler)

    collected = [
        item["id"] async for item in client.iter_oil_gas_field_sources(page_size=2)
    ]

    assert calls == [1, 2]
    assert collected == [1, 2, 3]

    await raw_client.aclose()


@pytest.mark.anyio
async def test_list_oil_gas_field_sources_page_raises_on_forbidden() -> None:
    """A token carrying no source:read:<key> gets a 403 the caller can branch on."""
    detail = "Missing required permission(s): source:read:gem"

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(403, json={"detail": detail})

    client, raw_client = make_client(handler)

    with pytest.raises(StitchAPIError) as exc_info:
        await client.list_oil_gas_field_sources_page(source=["gem"])

    assert exc_info.value.status_code == 403
    assert "source:read:" in (exc_info.value.response_text or "")

    await raw_client.aclose()


@pytest.mark.anyio
async def test_iter_oil_gas_field_sources_propagates_forbidden() -> None:
    """The 403 surfaces on first iteration rather than as an empty stream."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(403, json={"detail": "Missing required permission(s)"})

    client, raw_client = make_client(handler)

    with pytest.raises(StitchAPIError) as exc_info:
        [item async for item in client.iter_oil_gas_field_sources(source=["gem"])]

    assert exc_info.value.status_code == 403

    await raw_client.aclose()


@pytest.mark.parametrize(
    ("status_code", "text", "operation"),
    [
        (500, "server exploded", "GET /oil-gas-fields"),
        (404, "missing", "GET /oil-gas-fields/123"),
        (400, "bad request", "POST /oil-gas-fields/merges"),
    ],
)
def test_raise_for_status_raises_stitch_api_error(
    status_code: int,
    text: str,
    operation: str,
) -> None:
    response = httpx.Response(status_code, text=text)

    with pytest.raises(StitchAPIError) as exc_info:
        AsyncStitchClient._raise_for_status(response, operation)

    assert (
        str(exc_info.value) == f"{operation} failed with status {status_code}: {text}"
    )
    assert exc_info.value.status_code == status_code
    assert exc_info.value.response_text == text


def _retry_client(
    handler,
    *,
    max_attempts: int = 3,
) -> tuple[AsyncStitchClient, httpx.AsyncClient]:
    """Build a client whose transport runs ``handler`` with zero backoff delay."""
    raw_client = httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
        base_url="http://example.test/api/v2",
    )
    client = AsyncStitchClient(
        client=raw_client,
        max_attempts=max_attempts,
        backoff_base_seconds=0.0,
    )
    return client, raw_client


@pytest.mark.anyio
async def test_transient_timeout_is_retried_then_succeeds() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise httpx.ReadTimeout("read timed out", request=request)
        return httpx.Response(200, json={"items": [], "total_pages": 1})

    client, raw_client = _retry_client(handler)

    payload = await client.list_oil_gas_fields_page()

    assert payload == {"items": [], "total_pages": 1}
    assert calls == 2

    await raw_client.aclose()


@pytest.mark.anyio
async def test_persistent_transient_error_reraises_after_max_attempts() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        raise httpx.ReadTimeout("read timed out", request=request)

    client, raw_client = _retry_client(handler, max_attempts=3)

    with pytest.raises(httpx.ReadTimeout):
        await client.list_oil_gas_fields_page()

    assert calls == 3

    await raw_client.aclose()


@pytest.mark.anyio
async def test_status_error_is_not_retried() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(404, text="missing")

    client, raw_client = _retry_client(handler)

    with pytest.raises(StitchAPIError) as exc_info:
        await client.list_oil_gas_fields_page()

    assert exc_info.value.status_code == 404
    assert calls == 1

    await raw_client.aclose()


@pytest.mark.anyio
async def test_max_attempts_one_disables_retry() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        raise httpx.ReadTimeout("read timed out", request=request)

    client, raw_client = _retry_client(handler, max_attempts=1)

    with pytest.raises(httpx.ReadTimeout):
        await client.list_oil_gas_fields_page()

    assert calls == 1

    await raw_client.aclose()


def test_max_attempts_below_one_is_rejected() -> None:
    with pytest.raises(ValueError, match="max_attempts must be >= 1"):
        AsyncStitchClient(base_url="http://example.test/api/v2", max_attempts=0)
