"""Unit tests for query param validation on list endpoints."""

import pytest
from httpx import AsyncClient

from stitch.api.entities import FacilityQueryParams, FACILITY_SOURCE_DEFAULT


class TestFacilityQueryParams:
    """Verify shared query-param model behavior."""

    def test_source_defaults_to_all_facility_sources(self):
        params = FacilityQueryParams()

        assert params.source == list(FACILITY_SOURCE_DEFAULT)

    def test_explicit_source_list_is_preserved(self):
        params = FacilityQueryParams(source=["osm", "lmop"])

        assert params.source == ["osm", "lmop"]


class TestResourceRouterParamValidation:
    """Verify FastAPI/Pydantic rejects invalid filter/sort params on GET /facilities/."""

    @pytest.mark.anyio
    async def test_invalid_field_status_returns_422(self, client: AsyncClient):
        """facility_status must be a valid FieldStatus literal."""
        resp = await client.get("/facilities/", params={"facility_status": "BadValue"})
        assert resp.status_code == 422

    @pytest.mark.anyio
    async def test_invalid_sort_by_returns_422(self, client: AsyncClient):
        """sort_by must be one of the SortableField values."""
        resp = await client.get("/facilities/", params={"sort_by": "owners"})
        assert resp.status_code == 422

    @pytest.mark.anyio
    async def test_invalid_sort_order_returns_422(self, client: AsyncClient):
        """sort_order must be 'asc' or 'desc'."""
        resp = await client.get("/facilities/", params={"sort_order": "sideways"})
        assert resp.status_code == 422

    @pytest.mark.anyio
    async def test_invalid_location_type_returns_422(self, client: AsyncClient):
        """waste_depth must be a valid LocationType literal."""
        resp = await client.get("/facilities/", params={"waste_depth": "Underground"})
        assert resp.status_code == 422

    @pytest.mark.anyio
    async def test_sort_by_source_returns_422(self, client: AsyncClient):
        """Resource list does not support source-table ordering."""
        resp = await client.get("/facilities/", params={"sort_by": "source"})
        assert resp.status_code == 422

    @pytest.mark.anyio
    async def test_unknown_field_in_sources_path_returns_422(self, client: AsyncClient):
        """The {field} path segment on the per-field sources route is an FacilityAttributeName."""
        resp = await client.get("/facilities/1/fields/not_a_field/sources")
        assert resp.status_code == 422

    @pytest.mark.anyio
    async def test_unknown_field_in_priority_path_returns_422(
        self, client: AsyncClient
    ):
        """The {field} path segment on the priority route is an FacilityAttributeName."""
        resp = await client.put(
            "/facilities/1/fields/not_a_field/sources/priority",
            json={"ordered_source_pks": [1, 2]},
        )
        assert resp.status_code == 422


class TestSourceRouterParamValidation:
    """Verify FastAPI/Pydantic rejects invalid filter/sort params on GET /facility-sources/."""

    @pytest.mark.anyio
    async def test_invalid_field_status_returns_422(self, client: AsyncClient):
        """facility_status must be a valid FieldStatus literal."""
        resp = await client.get(
            "/facility-sources/", params={"facility_status": "BadValue"}
        )
        assert resp.status_code == 422

    @pytest.mark.anyio
    async def test_invalid_sort_by_returns_422(self, client: AsyncClient):
        """sort_by must be one of the SortableField values."""
        resp = await client.get("/facility-sources/", params={"sort_by": "owners"})
        assert resp.status_code == 422

    @pytest.mark.anyio
    async def test_invalid_sort_order_returns_422(self, client: AsyncClient):
        """sort_order must be 'asc' or 'desc'."""
        resp = await client.get("/facility-sources/", params={"sort_order": "sideways"})
        assert resp.status_code == 422

    @pytest.mark.anyio
    async def test_invalid_source_returns_422(self, client: AsyncClient):
        """source must be a valid FacilitySrcKey literal."""
        resp = await client.get("/facility-sources/", params={"source": "not_a_source"})
        assert resp.status_code == 422
