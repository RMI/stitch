"""v2 oil & gas field routes (real SQLite).

v2 calls the same db actions as v1, so most checks compare a v2 response with
its v1 equivalent rather than re-testing the behavior behind it.
"""

from httpx import AsyncClient
import pytest

from tests.factories import ResourceCreateFactory

# ``client`` is based at /api/v1; an absolute URL reaches the v2 app.
V2 = "http://test/api/v2/oil-gas-fields"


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
        await _create_resource(client, og_create_res_fact, "Ghawar")
        await _create_resource(client, og_create_res_fact, "Burgan")

        v1 = await client.get("/oil-gas-fields/")
        v2 = await client.get(V2)

        assert v2.status_code == 200, v2.text
        assert v2.json() == v1.json()
        assert v2.json()["total_count"] == 2

    @pytest.mark.anyio
    async def test_filter_options_match_v1(
        self, client: AsyncClient, og_create_res_fact: ResourceCreateFactory
    ):
        await _create_resource(client, og_create_res_fact, "Ghawar")

        v1 = await client.get("/oil-gas-fields/filter-options")
        v2 = await client.get(f"{V2}/filter-options")

        assert v2.status_code == 200, v2.text
        assert v2.json() == v1.json()

    @pytest.mark.anyio
    async def test_get_returns_v1_detail_view(
        self, client: AsyncClient, og_create_res_fact: ResourceCreateFactory
    ):
        resource_id = await _create_resource(client, og_create_res_fact, "Ghawar")

        v1 = await client.get(f"/oil-gas-fields/{resource_id}/detail")
        v2 = await client.get(f"{V2}/{resource_id}")

        assert v2.status_code == 200, v2.text
        assert v2.json() == v1.json()

    @pytest.mark.anyio
    async def test_get_unknown_id_returns_404(self, client: AsyncClient):
        resp = await client.get(f"{V2}/999")

        assert resp.status_code == 404


def _source_body(name: str) -> dict:
    return {
        "source": "rmi",
        "name": name,
        "country": "SAU",
        "source_record": {
            "observed_at": "2026-01-01T00:00:00Z",
            "producer": "test",
            "payload": {},
        },
    }


class TestResourceSources:
    @pytest.mark.anyio
    async def test_attach_list_and_reprioritize(
        self, client: AsyncClient, og_create_res_fact: ResourceCreateFactory
    ):
        resource_id = await _create_resource(client, og_create_res_fact, "Ghawar")
        attached = await client.post(
            f"{V2}/{resource_id}/sources", json=_source_body("Ghawar North")
        )
        assert attached.status_code == 200, attached.text

        sources = await client.get(f"{V2}/{resource_id}/sources")
        assert sources.status_code == 200, sources.text
        assert attached.json()["id"] in {s["id"] for s in sources.json()}

        field_url = f"{resource_id}/fields/name/sources"
        v1 = await client.get(f"/oil-gas-fields/{field_url}")
        v2 = await client.get(f"{V2}/{field_url}")
        assert v2.status_code == 200, v2.text
        assert v2.json() == v1.json()

        reversed_pks = [value["source_id"] for value in reversed(v2.json())]
        reordered = await client.put(
            f"{V2}/{field_url}/priority", json={"ordered_source_pks": reversed_pks}
        )
        assert reordered.status_code == 200, reordered.text
        assert [value["source_id"] for value in reordered.json()] == reversed_pks

    @pytest.mark.anyio
    async def test_attach_to_unknown_resource_returns_404(self, client: AsyncClient):
        resp = await client.post(f"{V2}/999/sources", json=_source_body("Nowhere"))

        assert resp.status_code == 404
