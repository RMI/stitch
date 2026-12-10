"""v2 oil & gas field routes (real SQLite).

v2 calls the same db actions as v1, so most checks compare a v2 response with
its v1 equivalent rather than re-testing the behavior behind it.
"""

from datetime import UTC, datetime
from unittest.mock import patch

from httpx import AsyncClient
import pytest

from tests.factories import ResourceCreateFactory
from stitch.api.db import link_actions
from stitch.api.main import app

# ``client`` is based at /api/v1; an absolute URL reaches the v2 app.
V2 = "http://test/api/v2/oil-gas-fields"


async def _create_resource(
    client: AsyncClient, fact: ResourceCreateFactory, name: str
) -> int:
    resp = await client.post(V2, json=fact(name=name).model_dump(mode="json"))
    assert resp.status_code == 200, resp.text
    return resp.json()["id"]


class TestHealthAndAuth:
    @pytest.mark.anyio
    async def test_auth_me_matches_v1(self, client: AsyncClient):
        v1 = await client.get("/auth/me")
        v2 = await client.get("http://test/api/v2/auth/me")

        assert v2.status_code == 200, v2.text
        assert v2.json() == v1.json()

    @pytest.mark.anyio
    async def test_health_details_sees_the_app_start_time(
        self, client: AsyncClient, monkeypatch: pytest.MonkeyPatch
    ):
        started_at = datetime(2026, 1, 1, tzinfo=UTC)
        monkeypatch.setattr(app.state, "started_at", started_at, raising=False)

        resp = await client.get("http://test/api/v2/health/details")

        # Status is 503 here (the endpoint pings a real database the tests
        # don't have); only the shared start time matters.
        assert resp.json()["runtime"]["started_at"] == started_at.isoformat()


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


class TestSources:
    @pytest.mark.anyio
    async def test_list_and_get_match_v1(
        self, client: AsyncClient, og_create_res_fact: ResourceCreateFactory
    ):
        await _create_resource(client, og_create_res_fact, "Ghawar")

        v1 = await client.get("/oil-gas-field-sources/")
        v2 = await client.get(f"{V2}/sources")
        assert v2.status_code == 200, v2.text
        assert v2.json() == v1.json()

        source_id = v2.json()["items"][0]["id"]
        v1 = await client.get(f"/oil-gas-field-sources/{source_id}/detail")
        v2 = await client.get(f"{V2}/sources/{source_id}")
        assert v2.status_code == 200, v2.text
        assert v2.json() == v1.json()


class TestMerges:
    @pytest.mark.anyio
    async def test_create_skips_groups_already_queued(
        self, client: AsyncClient, og_create_res_fact: ResourceCreateFactory
    ):
        a, b, c = [
            await _create_resource(client, og_create_res_fact, name)
            for name in ("Ghawar", "Burgan", "Safaniya")
        ]
        first = await client.post(f"{V2}/merges", json=[{"resource_ids": [a, b]}])
        assert first.status_code == 200, first.text

        second = await client.post(
            f"{V2}/merges",
            json=[{"resource_ids": [b, a]}, {"resource_ids": [a, c]}],
        )

        assert second.status_code == 200, second.text
        assert second.json()["skipped"] == [[b, a]]
        assert [m["resource_ids"] for m in second.json()["created"]] == [[a, c]]

    @pytest.mark.anyio
    async def test_create_rejects_unknown_resources(self, client: AsyncClient):
        resp = await client.post(f"{V2}/merges", json=[{"resource_ids": [998, 999]}])

        assert resp.status_code == 404

    @pytest.mark.anyio
    async def test_list_and_get_match_v1(
        self, client: AsyncClient, og_create_res_fact: ResourceCreateFactory
    ):
        a = await _create_resource(client, og_create_res_fact, "Ghawar")
        b = await _create_resource(client, og_create_res_fact, "Burgan")
        created = await client.post(f"{V2}/merges", json=[{"resource_ids": [a, b]}])
        merge_id = created.json()["created"][0]["id"]

        v1 = await client.get("/oil-gas-fields/merge-candidates")
        v2 = await client.get(f"{V2}/merges")
        assert v2.status_code == 200, v2.text
        assert v2.json() == v1.json()

        v1 = await client.get(f"/oil-gas-fields/merge-candidates/{merge_id}")
        v2 = await client.get(f"{V2}/merges/{merge_id}")
        assert v2.status_code == 200, v2.text
        assert v2.json() == v1.json()

    @pytest.mark.anyio
    @pytest.mark.parametrize("status", ["APPROVED", "DENIED"])
    async def test_review_sets_status_once(
        self,
        client: AsyncClient,
        og_create_res_fact: ResourceCreateFactory,
        status: str,
    ):
        a = await _create_resource(client, og_create_res_fact, "Ghawar")
        b = await _create_resource(client, og_create_res_fact, "Burgan")
        created = await client.post(f"{V2}/merges", json=[{"resource_ids": [a, b]}])
        merge_url = f"{V2}/merges/{created.json()['created'][0]['id']}"

        reviewed = await client.patch(
            merge_url, json={"status": status, "review_notes": "checked"}
        )
        assert reviewed.status_code == 200, reviewed.text
        assert reviewed.json()["status"] == status
        assert reviewed.json()["review_notes"] == "checked"
        assert (reviewed.json()["merged_resource_id"] is not None) == (
            status == "APPROVED"
        )

        again = await client.patch(merge_url, json={"status": status})
        assert again.status_code == 400

    @pytest.mark.anyio
    @pytest.mark.parametrize(
        "body", [{"status": "PENDING"}, {"status": "APPROVED", "resource_ids": [1]}]
    )
    async def test_review_rejects_other_changes(self, client: AsyncClient, body):
        resp = await client.patch(f"{V2}/merges/1", json=body)

        assert resp.status_code == 422

    @pytest.mark.anyio
    async def test_suggest_leaves_out_queued_groups(
        self, client: AsyncClient, og_create_res_fact: ResourceCreateFactory
    ):
        a, b, c, d = [
            await _create_resource(client, og_create_res_fact, f"Field {n}")
            for n in range(4)
        ]
        await client.post(f"{V2}/merges", json=[{"resource_ids": [a, b]}])

        with patch.object(link_actions, "match", autospec=True) as match:
            match.return_value = [(a, b), (c, d)]
            resp = await client.get(f"{V2}/merges/suggest")

        assert resp.status_code == 200, resp.text
        assert resp.json() == {"groups": [[c, d]], "already_queued": 1}
