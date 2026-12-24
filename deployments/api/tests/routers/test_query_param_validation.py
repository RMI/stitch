"""Unit tests for query param validation on list endpoints."""

import pytest
from httpx import AsyncClient

from stitch.api.entities import OGFieldQueryParams


class TestOGFieldQueryParams:
    """Verify shared query-param model behavior."""

    def test_source_defaults_to_no_filter(self):
        params = OGFieldQueryParams()

        assert params.source is None
        assert params.source_match == "any"

    def test_explicit_source_list_is_preserved(self):
        params = OGFieldQueryParams(source=["gem", "wm"])

        assert params.source == ["gem", "wm"]


class TestResourceRouterParamValidation:
    """Verify FastAPI/Pydantic rejects invalid filter/sort params on GET /oil-gas-fields."""

    @pytest.mark.anyio
    async def test_invalid_field_status_returns_422(self, client: AsyncClient):
        """field_status must be a valid FieldStatus literal."""
        resp = await client.get("/oil-gas-fields", params={"field_status": "BadValue"})
        assert resp.status_code == 422

    @pytest.mark.anyio
    async def test_invalid_sort_by_returns_422(self, client: AsyncClient):
        """sort_by must be one of the SortableField values."""
        resp = await client.get("/oil-gas-fields", params={"sort_by": "owners"})
        assert resp.status_code == 422

    @pytest.mark.anyio
    async def test_invalid_sort_order_returns_422(self, client: AsyncClient):
        """sort_order must be 'asc' or 'desc'."""
        resp = await client.get("/oil-gas-fields", params={"sort_order": "sideways"})
        assert resp.status_code == 422

    @pytest.mark.anyio
    async def test_invalid_location_type_returns_422(self, client: AsyncClient):
        """location_type must be a valid LocationType literal."""
        resp = await client.get(
            "/oil-gas-fields", params={"location_type": "Underground"}
        )
        assert resp.status_code == 422

    @pytest.mark.anyio
    async def test_sort_by_source_returns_422(self, client: AsyncClient):
        """Resource list does not support source-table ordering."""
        resp = await client.get("/oil-gas-fields", params={"sort_by": "source"})
        assert resp.status_code == 422

    @pytest.mark.anyio
    async def test_invalid_source_match_returns_422(self, client: AsyncClient):
        """source_match must be 'any' or 'all'."""
        resp = await client.get(
            "/oil-gas-fields", params={"source": "gem", "source_match": "some"}
        )
        assert resp.status_code == 422

    @pytest.mark.anyio
    async def test_unknown_field_in_sources_path_returns_422(self, client: AsyncClient):
        """The {field} path segment on the per-field sources route is an OGFieldName."""
        resp = await client.get("/oil-gas-fields/1/fields/not_a_field/sources")
        assert resp.status_code == 422

    @pytest.mark.anyio
    async def test_unknown_field_in_priority_path_returns_422(
        self, client: AsyncClient
    ):
        """The {field} path segment on the priority route is an OGFieldName."""
        resp = await client.put(
            "/oil-gas-fields/1/fields/not_a_field/sources/priority",
            json={"ordered_source_pks": [1, 2]},
        )
        assert resp.status_code == 422


class TestSourceRouterParamValidation:
    """Verify FastAPI/Pydantic rejects invalid filter/sort params on GET /oil-gas-fields/sources."""

    @pytest.mark.anyio
    async def test_invalid_field_status_returns_422(self, client: AsyncClient):
        """field_status must be a valid FieldStatus literal."""
        resp = await client.get(
            "/oil-gas-fields/sources", params={"field_status": "BadValue"}
        )
        assert resp.status_code == 422

    @pytest.mark.anyio
    async def test_invalid_sort_by_returns_422(self, client: AsyncClient):
        """sort_by must be one of the SortableField values."""
        resp = await client.get("/oil-gas-fields/sources", params={"sort_by": "owners"})
        assert resp.status_code == 422

    @pytest.mark.anyio
    async def test_invalid_sort_order_returns_422(self, client: AsyncClient):
        """sort_order must be 'asc' or 'desc'."""
        resp = await client.get(
            "/oil-gas-fields/sources", params={"sort_order": "sideways"}
        )
        assert resp.status_code == 422

    @pytest.mark.anyio
    async def test_invalid_source_returns_422(self, client: AsyncClient):
        """source must be a valid OGSISrcKey literal."""
        resp = await client.get(
            "/oil-gas-fields/sources", params={"source": "not_a_source"}
        )
        assert resp.status_code == 422
