"""v2 waste facility routes (real SQLite).

v2 calls the same db actions as v1, so most checks compare a v2 response with
its v1 equivalent rather than re-testing the behavior behind it.
"""

from httpx import AsyncClient
import pytest

from tests.factories import ResourceCreateFactory

# ``client`` is based at /api/v1; an absolute URL reaches the v2 app.
V2 = "http://test/api/v2/facilities"


async def _create_resource(
    client: AsyncClient, fact: ResourceCreateFactory, name: str
) -> int:
    resp = await client.post(V2, json=fact(name=name).model_dump(mode="json"))
    assert resp.status_code == 200, resp.text
    return resp.json()["id"]


class TestResources:
    @pytest.mark.anyio
    async def test_list_matches_v1(
        self, client: AsyncClient, og_create_res_fact: ResourceCreateFactory
    ):
        await _create_resource(client, og_create_res_fact, "Puente Hills Landfill")
        await _create_resource(client, og_create_res_fact, "Bantar Gebang")

        v1 = await client.get("/facilities/")
        v2 = await client.get(V2)

        assert v2.status_code == 200, v2.text
        assert v2.json() == v1.json()
        assert v2.json()["total_count"] == 2

    @pytest.mark.anyio
    async def test_filter_options_match_v1(
        self, client: AsyncClient, og_create_res_fact: ResourceCreateFactory
    ):
        await _create_resource(client, og_create_res_fact, "Puente Hills Landfill")

        v1 = await client.get("/facilities/filter-options")
        v2 = await client.get(f"{V2}/filter-options")

        assert v2.status_code == 200, v2.text
        assert v2.json() == v1.json()

    @pytest.mark.anyio
    async def test_get_returns_v1_detail_view(
        self, client: AsyncClient, og_create_res_fact: ResourceCreateFactory
    ):
        resource_id = await _create_resource(
            client, og_create_res_fact, "Puente Hills Landfill"
        )

        v1 = await client.get(f"/facilities/{resource_id}/detail")
        v2 = await client.get(f"{V2}/{resource_id}")

        assert v2.status_code == 200, v2.text
        assert v2.json() == v1.json()

    @pytest.mark.anyio
    async def test_get_unknown_id_returns_404(self, client: AsyncClient):
        resp = await client.get(f"{V2}/999")

        assert resp.status_code == 404
