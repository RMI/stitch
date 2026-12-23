from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator, Callable, Mapping, Sequence
from typing import Any

import httpx
from stitch.ogsi.model import OGFieldResource, OGSISrcKey

from .errors import StitchAPIError

logger = logging.getLogger("stitch.client")

MAX_PAGE_SIZE = 200
"""Server cap on ``page_size`` (``PaginationParams.page_size`` is ``Field(50, ge=1, le=200)``)."""

_IDEMPOTENT_METHODS = frozenset({"GET", "HEAD", "OPTIONS", "TRACE", "PUT", "DELETE"})
"""Methods safe to retry after a completed 5xx response (RFC 7231 idempotent set).

A 5xx may follow a request the server already partially applied, so retrying it
is only safe when repeating the request has no additional effect. POST/PATCH are
excluded. Statuses below 500 (429, 408) are unprocessed/pre-processing and retry
regardless of method.
"""

_UNSENT_TRANSPORT_ERRORS = (
    httpx.ConnectError,
    httpx.ConnectTimeout,
    httpx.PoolTimeout,
)
"""Transport failures that occur before the request is put on the wire.

The connection was never established (or never acquired from the pool), so the
server cannot have seen the request -- these are safe to retry on any method,
idempotent or not. Every other transport error (a read/write timeout, a dropped
connection mid-response, a bare ``OSError``) may follow a request the server
already applied, so it is only retried on an idempotent method.
"""


class AsyncStitchClient:
    def __init__(
        self,
        base_url: str | None = None,
        *,
        timeout: float | None = None,
        headers_provider: Callable[[], Mapping[str, str]] | None = None,
        client: httpx.AsyncClient | None = None,
        max_attempts: int = 3,
        backoff_base_seconds: float = 0.5,
        retry_statuses: frozenset[int] = frozenset(),
    ) -> None:
        if max_attempts < 1:
            raise ValueError(f"max_attempts must be >= 1, got {max_attempts}")
        if backoff_base_seconds < 0:
            raise ValueError(
                f"backoff_base_seconds must be >= 0, got {backoff_base_seconds}"
            )
        self._headers_provider = headers_provider
        # Bounded exponential-backoff retry for transient failures (see
        # ``_request_with_retry``). ``max_attempts`` is the total number of tries
        # per request -- ``1`` disables retries. Applies whether the httpx client
        # is owned or injected, so retry behaviour is exercised in tests too.
        self._max_attempts = max_attempts
        self._backoff_base_seconds = backoff_base_seconds
        # HTTP statuses to treat as transient and retry (e.g. ``{429, 503}``).
        # Empty by default, so a completed response fast-fails unless a caller
        # opts in -- a bulk poster wants 429/5xx retried, an interactive caller
        # usually does not. Transport failures are retried independently of this
        # (see ``_transport_error_is_retryable``).
        self._retry_statuses = frozenset(retry_statuses)
        self._owns_client = client is None
        if client is not None:
            if base_url is not None:
                raise ValueError(
                    "base_url cannot be provided when client is already configured"
                )
            if timeout is not None:
                raise ValueError(
                    "timeout cannot be provided when client is already configured"
                )
            self._client = client
            return

        if base_url is None:
            raise ValueError("base_url is required when client is not provided")

        self._client = httpx.AsyncClient(
            base_url=base_url,
            timeout=timeout if timeout is not None else 30.0,
        )

    async def __aenter__(self) -> "AsyncStitchClient":
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    async def wait_for_health(
        self,
        retries: int = 30,
        delay: float = 2.0,
        request_timeout: float = 2.0,
    ) -> None:
        operation = "GET /health"

        for attempt in range(1, retries + 1):
            try:
                response = await self._client.get(
                    "/health",
                    headers=self._headers(),
                    timeout=request_timeout,
                )
                if response.is_success:
                    logger.info("API ready after %s attempt(s)", attempt)
                    return

                logger.info(
                    "API not ready (status %s), attempt %s of %s",
                    response.status_code,
                    attempt,
                    retries,
                )
            except (httpx.HTTPError, OSError) as exc:
                logger.info(
                    "API not reachable (%s), attempt %s/%s",
                    exc,
                    attempt,
                    retries,
                )

            if attempt < retries:
                await asyncio.sleep(delay)

        raise RuntimeError(f"{operation} did not become ready in time")

    async def list_oil_gas_fields_page(
        self,
        *,
        page: int = 1,
        page_size: int = 50,
        q: str | None = None,
        name: str | None = None,
        country: str | None = None,
    ) -> dict[str, Any]:
        """One page of Oil & Gas Field resources.

        Raises:
            ValueError: if ``page``/``page_size`` are out of range.
            StitchAPIError: on a non-2xx response.
        """
        self._validate_page_params(page, page_size)
        params: dict[str, Any] = {"page": page, "page_size": page_size}
        if q is not None:
            params["q"] = q
        if name is not None:
            params["name"] = name
        if country is not None:
            params["country"] = country
        payload = await self._request_json(
            method="GET",
            path="/oil-gas-fields",
            operation="GET /oil-gas-fields",
            params=params,
        )
        return self._expect_dict(payload, "GET /oil-gas-fields")

    async def iter_oil_gas_fields(
        self,
        *,
        start_page: int = 1,
        page_size: int = 50,
        max_pages: int | None = None,
        q: str | None = None,
        name: str | None = None,
        country: str | None = None,
    ) -> AsyncIterator[dict[str, Any]]:
        """Yield oil-gas-field items one page at a time.

        Bounded-memory counterpart to :meth:`collect_oil_gas_fields`: only a
        single page is held in memory at once, so callers can stream the whole
        result set without materializing it. Page-termination logic mirrors
        ``collect_oil_gas_fields``.
        """
        pages_fetched = 0
        page = start_page

        while True:
            if max_pages is not None and pages_fetched >= max_pages:
                return

            payload = await self.list_oil_gas_fields_page(
                page=page,
                page_size=page_size,
                q=q,
                name=name,
                country=country,
            )
            raw_item_count = self._item_count(payload)
            page_items = self._extract_items(payload)
            pages_fetched += 1

            if raw_item_count == 0:
                return

            for item in page_items:
                yield item

            total_pages = payload.get("total_pages")
            if isinstance(total_pages, int) and page >= total_pages:
                return

            if not isinstance(total_pages, int) and not page_items:
                return

            if raw_item_count < page_size:
                return

            page += 1

    async def collect_oil_gas_fields(
        self,
        *,
        start_page: int = 1,
        page_size: int = 50,
        max_pages: int | None = None,
        q: str | None = None,
        name: str | None = None,
        country: str | None = None,
    ) -> tuple[list[dict[str, Any]], int]:
        items: list[dict[str, Any]] = []
        pages_fetched = 0
        page = start_page

        while True:
            if max_pages is not None and pages_fetched >= max_pages:
                break

            payload = await self.list_oil_gas_fields_page(
                page=page,
                page_size=page_size,
                q=q,
                name=name,
                country=country,
            )
            raw_item_count = self._item_count(payload)
            page_items = self._extract_items(payload)
            pages_fetched += 1

            if raw_item_count == 0:
                break

            items.extend(page_items)

            total_pages = payload.get("total_pages")
            if isinstance(total_pages, int) and page >= total_pages:
                break

            if not isinstance(total_pages, int) and not page_items:
                break

            if raw_item_count < page_size:
                break

            page += 1

        return items, pages_fetched

    async def list_oil_gas_field_sources_page(
        self,
        *,
        page: int = 1,
        page_size: int = 50,
        source: Sequence[OGSISrcKey] | None = None,
    ) -> dict[str, Any]:
        """One page of Oil & Gas Field *source* records.

        Unlike :meth:`list_oil_gas_fields_page`, each item is a flat source view
        -- every business field plus ``id`` and ``source`` -- not an
        ``{"id": ..., "data": {...}}`` resource envelope. ``source_record`` is
        never included; use the per-id detail route for that.

        Only sources reachable through an ACTIVE membership on a live
        (non-merged) resource are listed, so absence from this result does not
        prove a source is absent from the database.

        Args:
            page: 1-based page number.
            page_size: rows per page, 1..``MAX_PAGE_SIZE``.
            source: restrict to these source keys; omit for every licensed
                source. Note a token holding only *some* ``source:read:<key>``
                permissions gets a 200 with the unlicensed rows silently
                dropped -- only a token holding *none* of them gets a 403.

        Raises:
            TypeError: if ``source`` is a bare string rather than a sequence.
            ValueError: if ``page``/``page_size`` are out of range, or ``source``
                is an empty sequence.
            StitchAPIError: on a non-2xx response (403 when the token holds no
                ``source:read:<key>`` permission at all).
        """
        self._validate_page_params(page, page_size)
        params: dict[str, Any] = {
            "page": page,
            "page_size": page_size,
            # Stable forward scan. The route defaults to name-ascending, under
            # which a concurrent insert can land behind the paging cursor and
            # shift every later page, silently skipping rows. Sorting on the
            # source id makes new rows append past the last page instead.
            # As such, `sort_by` and `sort_order` are deliberately NOT overrideable
            "sort_by": "id",
            "sort_order": "asc",
        }
        if source is not None:
            if isinstance(source, (str, bytes)):
                # A bare string is itself a Sequence, so list("gem") would
                # expand to ["g", "e", "m"] and the request would go out as
                # source=g&source=e&source=m. The API rejects those as invalid
                # enum values, so the 422 surfaces far from the actual typo.
                raise TypeError(
                    "source must be a sequence of source keys, not a bare "
                    f"{type(source).__name__} (did you mean [{source!r}]?)"
                )
            source_keys = list(source)
            if not source_keys:
                # httpx drops an empty sequence from the query string entirely,
                # which the API reads as "no filter" -- i.e. every source, the
                # exact opposite of what the caller asked for.
                raise ValueError("source must not be empty when provided")
            params["source"] = source_keys
        payload = await self._request_json(
            method="GET",
            path="/oil-gas-fields/sources",
            operation="GET /oil-gas-fields/sources",
            params=params,
        )
        return self._expect_dict(payload, "GET /oil-gas-fields/sources")

    async def iter_oil_gas_field_sources(
        self,
        *,
        start_page: int = 1,
        page_size: int = 50,
        max_pages: int | None = None,
        source: Sequence[OGSISrcKey] | None = None,
    ) -> AsyncIterator[dict[str, Any]]:
        """Yield Oil & Gas Field source records one page at a time.

        Bounded-memory full scan: only a single page is held in memory at once,
        so callers can fold the whole result set without materializing it.
        Page-termination logic mirrors :meth:`iter_oil_gas_fields`.
        """
        pages_fetched = 0
        page = start_page

        while True:
            if max_pages is not None and pages_fetched >= max_pages:
                return

            payload = await self.list_oil_gas_field_sources_page(
                page=page,
                page_size=page_size,
                source=source,
            )
            raw_item_count = self._item_count(payload)
            page_items = self._extract_items(payload)
            pages_fetched += 1

            if raw_item_count == 0:
                return

            for item in page_items:
                yield item

            total_pages = payload.get("total_pages")
            if isinstance(total_pages, int) and page >= total_pages:
                return

            if not isinstance(total_pages, int) and not page_items:
                return

            if raw_item_count < page_size:
                return

            page += 1

    async def get_oil_gas_field_detail(self, resource_id: int) -> dict[str, Any]:
        payload = await self._request_json(
            method="GET",
            path=f"/oil-gas-fields/{resource_id}",
            operation=f"GET /oil-gas-fields/{resource_id}",
        )
        return self._expect_dict(payload, f"GET /oil-gas-fields/{resource_id}")

    async def get_auth_me(self) -> dict[str, Any]:
        payload = await self._request_json(
            method="GET",
            path="/auth/me",
            operation="GET /auth/me",
        )
        return self._expect_dict(payload, "GET /auth/me")

    async def create_oil_gas_field(
        self,
        payload: OGFieldResource | Mapping[str, Any],
    ) -> dict[str, Any]:
        validated_payload = self._validate_oil_gas_field_payload(payload)
        response_payload = await self._request_json(
            method="POST",
            path="/oil-gas-fields",
            operation="POST /oil-gas-fields",
            json=validated_payload.model_dump(mode="json", exclude_unset=True),
        )
        return self._expect_dict(response_payload, "POST /oil-gas-fields")

    async def create_merge_candidate(self, resource_ids: list[int]) -> dict[str, Any]:
        """Queue one merge. Returns ``{"created": [...], "skipped": [...]}``;
        a group that already has a merge is skipped, not rejected."""
        payload = await self._request_json(
            method="POST",
            path="/oil-gas-fields/merges",
            operation="POST /oil-gas-fields/merges",
            json=[{"resource_ids": resource_ids}],
        )
        return self._expect_dict(payload, "POST /oil-gas-fields/merges")

    async def list_merge_candidates_page(
        self,
        *,
        page: int = 1,
        page_size: int = 50,
        status: Sequence[str] | None = None,
    ) -> dict[str, Any]:
        """One page of merge candidates, oldest first.

        ``status`` limits the page to candidates in any of the given statuses
        (``PENDING``, ``APPROVED``, ``DENIED``); omitted, every status is
        returned.

        Raises:
            TypeError: if ``status`` is a bare string rather than a sequence.
            ValueError: if ``page``/``page_size`` are out of range, or ``status``
                is an empty sequence.
            StitchAPIError: on a non-2xx response.
        """
        self._validate_page_params(page, page_size)
        params: dict[str, Any] = {
            "page": page,
            "page_size": page_size,
            # Stable forward scan, as for ``list_oil_gas_field_sources_page``.
            # The route defaults to newest first, under which a candidate
            # created mid-scan lands on page 1 and shifts every later page,
            # repeating rows. Oldest first (ties broken by id) appends new
            # candidates past the last page instead. Deliberately NOT
            # overrideable.
            "sort_by": "created",
            "sort_order": "asc",
        }
        if status is not None:
            if isinstance(status, (str, bytes)):
                # list("PENDING") would send status=P&status=E&..., which the
                # API rejects as invalid enum values, far from the actual typo.
                raise TypeError(
                    "status must be a sequence of statuses, not a bare "
                    f"{type(status).__name__} (did you mean [{status!r}]?)"
                )
            statuses = list(status)
            if not statuses:
                # httpx drops an empty sequence from the query string, which
                # the API reads as "no filter" -- every status.
                raise ValueError("status must not be empty when provided")
            params["status"] = statuses
        payload = await self._request_json(
            method="GET",
            path="/oil-gas-fields/merges",
            operation="GET /oil-gas-fields/merges",
            params=params,
        )
        return self._expect_dict(payload, "GET /oil-gas-fields/merges")

    async def iter_merge_candidates(
        self,
        *,
        page_size: int = MAX_PAGE_SIZE,
        status: Sequence[str] | None = None,
    ) -> AsyncIterator[dict[str, Any]]:
        """Yield every merge candidate, fetching one page at a time.

        Page-termination logic mirrors ``iter_oil_gas_fields``.

        Not safe to review while iterating: pages are fetched by offset, so a
        candidate leaving an already-fetched page shifts later candidates
        back, and one is skipped per candidate that left. A candidate leaves
        when it is reviewed out of the ``status`` filter, or is deleted
        because an approval made it redundant (which can happen with no
        filter). Candidates added mid-scan are safe; they land past the last
        page. To review in bulk, collect the candidates first, e.g.
        ``[c async for c in client.iter_merge_candidates(...)]``, then review.
        """
        page = 1
        while True:
            payload = await self.list_merge_candidates_page(
                page=page, page_size=page_size, status=status
            )
            raw_item_count = self._item_count(payload)
            page_items = self._extract_items(payload)

            if raw_item_count == 0:
                return

            for item in page_items:
                yield item

            total_pages = payload.get("total_pages")
            if isinstance(total_pages, int) and page >= total_pages:
                return

            if not isinstance(total_pages, int) and not page_items:
                return

            if raw_item_count < page_size:
                return

            page += 1

    def _headers(self) -> dict[str, str]:
        if self._headers_provider is None:
            return {}
        return dict(self._headers_provider())

    async def _request_json(
        self,
        *,
        method: str,
        path: str,
        operation: str,
        params: Mapping[str, Any] | None = None,
        json: Mapping[str, Any] | None = None,
    ) -> Any:
        response = await self._request_with_retry(
            method=method,
            path=path,
            operation=operation,
            params=params,
            json=json,
        )
        # A non-retryable status (or one whose retries were exhausted) raises
        # here: the retry loop returns the completed response and lets this map
        # it to a ``StitchAPIError``.
        self._raise_for_status(response, operation)
        return response.json()

    async def _request_with_retry(
        self,
        *,
        method: str,
        path: str,
        operation: str,
        params: Mapping[str, Any] | None,
        json: Mapping[str, Any] | None,
    ) -> httpx.Response:
        """Send one request, retrying transient failures with bounded backoff.

        Two kinds are retried: transport failures (``httpx.TransportError`` and
        ``OSError``), and -- when the caller opted in via ``retry_statuses`` -- a
        completed response carrying one of those statuses (e.g. 429/503), which
        honours a ``Retry-After`` header when present and otherwise the
        exponential backoff.

        Both are gated on idempotency so a non-idempotent POST is never
        duplicated. A listed status ``>= 500`` (which may follow a side effect
        the server already applied) is retried only on an idempotent method (see
        ``_IDEMPOTENT_METHODS``); a transport failure is retried on any method
        only when the request provably never reached the server (see
        ``_UNSENT_TRANSPORT_ERRORS``), and otherwise only on an idempotent
        method. Any other exception propagates, and any non-retried status is
        returned for the caller to raise on.
        """
        for attempt in range(1, self._max_attempts + 1):
            try:
                response = await self._client.request(
                    method,
                    path,
                    params=params,
                    json=json,
                    headers=self._headers(),
                )
            except (httpx.TransportError, OSError) as exc:
                if (
                    not self._transport_error_is_retryable(method, exc)
                    or attempt >= self._max_attempts
                ):
                    raise
                delay = self._backoff_base_seconds * 2 ** (attempt - 1)
                logger.warning(
                    "%s failed (%s), retrying in %.1fs (attempt %s/%s)",
                    operation,
                    exc,
                    delay,
                    attempt,
                    self._max_attempts,
                )
                await asyncio.sleep(delay)
                continue

            if (
                not self._should_retry_status(method, response.status_code)
                or attempt >= self._max_attempts
            ):
                return response
            retry_after = self._retry_after_seconds(response)
            delay = (
                retry_after
                if retry_after is not None
                else self._backoff_base_seconds * 2 ** (attempt - 1)
            )
            logger.warning(
                "%s returned status %s, retrying in %.1fs (attempt %s/%s)",
                operation,
                response.status_code,
                delay,
                attempt,
                self._max_attempts,
            )
            await asyncio.sleep(delay)
        # Unreachable: the loop either returns a response or re-raises on the
        # final attempt, but keeps the type checker satisfied.
        raise RuntimeError(f"{operation} exhausted retries without a response")

    @staticmethod
    def _transport_error_is_retryable(method: str, exc: Exception) -> bool:
        """Whether a transport failure may be safely retried.

        Connect-phase failures (``_UNSENT_TRANSPORT_ERRORS``) never reached the
        server, so they retry on any method. Every other transport error may have
        been applied before the failure, so it retries only on an idempotent
        method -- a non-idempotent POST is not re-sent.
        """
        if isinstance(exc, _UNSENT_TRANSPORT_ERRORS):
            return True
        return method.upper() in _IDEMPOTENT_METHODS

    def _should_retry_status(self, method: str, status_code: int) -> bool:
        """Whether a completed response's status should be retried.

        The status must be opted in via ``retry_statuses``. A ``>= 500`` status
        is additionally gated on an idempotent method, so a non-idempotent POST
        is never retried on a 5xx that may have already taken effect.
        """
        if status_code not in self._retry_statuses:
            return False
        if status_code >= 500 and method.upper() not in _IDEMPOTENT_METHODS:
            return False
        return True

    @staticmethod
    def _retry_after_seconds(response: httpx.Response) -> float | None:
        """Seconds to wait per a ``Retry-After`` header, or None if unusable.

        Only the delta-seconds form (``Retry-After: 5``) is honoured; the
        HTTP-date form is ignored (falls back to backoff) to avoid depending on
        client/server clock agreement. A negative or non-numeric value is
        likewise ignored.
        """
        value = response.headers.get("Retry-After")
        if value is None:
            return None
        value = value.strip()
        if not value.isdigit():
            return None
        return float(value)

    @staticmethod
    def _validate_page_params(page: int, page_size: int) -> None:
        """Reject out-of-range pagination locally rather than on a server 422.

        Applied by every paging entry point, so the ``iter_``/``collect_``
        wrappers inherit it through the page fetch they delegate to.
        """
        if page < 1:
            raise ValueError(f"page must be >= 1, got {page}")
        if not 1 <= page_size <= MAX_PAGE_SIZE:
            raise ValueError(
                f"page_size must be between 1 and {MAX_PAGE_SIZE}, got {page_size}"
            )

    @staticmethod
    def _expect_dict(payload: Any, operation: str) -> dict[str, Any]:
        if isinstance(payload, dict):
            return payload
        raise StitchAPIError(f"{operation} returned non-object JSON payload")

    @staticmethod
    def _extract_items(payload: dict[str, Any]) -> list[dict[str, Any]]:
        items = payload.get("items")
        if isinstance(items, list):
            return [item for item in items if isinstance(item, dict)]
        return []

    @staticmethod
    def _item_count(payload: dict[str, Any]) -> int:
        items = payload.get("items")
        if isinstance(items, list):
            return len(items)
        return 0

    @staticmethod
    def _validate_oil_gas_field_payload(
        payload: OGFieldResource | Mapping[str, Any],
    ) -> OGFieldResource:
        if isinstance(payload, OGFieldResource):
            return payload
        return OGFieldResource.model_validate(payload)

    @staticmethod
    def _raise_for_status(response: httpx.Response, operation: str) -> None:
        if response.is_success:
            return
        raise StitchAPIError(
            f"{operation} failed with status {response.status_code}: {response.text}",
            status_code=response.status_code,
            response_text=response.text,
        )
