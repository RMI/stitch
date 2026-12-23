"""v2 oil & gas field routes (real SQLite)."""

from datetime import UTC, datetime
from unittest.mock import patch

from httpx import AsyncClient
import pytest

from tests.factories import ResourceCreateFactory
from stitch.api.auth.permissions import RESOURCE_READ, SERVICE_LLM_SUGGEST
from stitch.api.db import link_actions
from stitch.api.main import app
from stitch.api.v2 import oil_gas_fields
from stitch.core.llm import AzureResponsesError, FieldSuggestion, LLMConfigurationError

FIELDS = "/oil-gas-fields"


async def _create_resource(
    client: AsyncClient, fact: ResourceCreateFactory, name: str
) -> int:
    resp = await client.post(FIELDS, json=fact(name=name).model_dump(mode="json"))
    assert resp.status_code == 200, resp.text
    return resp.json()["id"]


class TestHealthAndAuth:
    @pytest.mark.anyio
    async def test_auth_me(self, client: AsyncClient):
        response = await client.get("/auth/me")
        assert response.status_code == 200
        assert response.json()["claims"]["sub"] == "test|user-1"

    @pytest.mark.anyio
    async def test_health_details_sees_the_app_start_time(
        self, client: AsyncClient, monkeypatch: pytest.MonkeyPatch
    ):
        started_at = datetime(2026, 1, 1, tzinfo=UTC)
        monkeypatch.setattr(app.state, "started_at", started_at, raising=False)

        resp = await client.get("/health/details")

        # Status is 503 here (the endpoint pings a real database the tests
        # don't have); only the start time matters.
        assert resp.json()["runtime"]["started_at"] == started_at.isoformat()


class TestResources:
    @pytest.mark.anyio
    async def test_list_counts_resources(
        self, client: AsyncClient, og_create_res_fact: ResourceCreateFactory
    ):
        await _create_resource(client, og_create_res_fact, "Ghawar")
        await _create_resource(client, og_create_res_fact, "Burgan")

        response = await client.get(FIELDS)

        assert response.status_code == 200, response.text
        assert response.json()["total_count"] == 2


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
            f"{FIELDS}/{resource_id}/sources", json=_source_body("Ghawar North")
        )
        assert attached.status_code == 200, attached.text

        sources = await client.get(f"{FIELDS}/{resource_id}/sources")
        assert sources.status_code == 200, sources.text
        assert attached.json()["id"] in {s["id"] for s in sources.json()}

        field_url = f"{resource_id}/fields/name/sources"
        response = await client.get(f"{FIELDS}/{field_url}")
        assert response.status_code == 200, response.text

        reversed_pks = [value["source_id"] for value in reversed(response.json())]
        reordered = await client.put(
            f"{FIELDS}/{field_url}/priority", json={"ordered_source_pks": reversed_pks}
        )
        assert reordered.status_code == 200, reordered.text
        assert [value["source_id"] for value in reordered.json()] == reversed_pks

    @pytest.mark.anyio
    async def test_attach_to_unknown_resource_returns_404(self, client: AsyncClient):
        resp = await client.post(f"{FIELDS}/999/sources", json=_source_body("Nowhere"))

        assert resp.status_code == 404


class TestSources:
    @pytest.mark.anyio
    async def test_source_detail_matches_listing(
        self, client: AsyncClient, og_create_res_fact: ResourceCreateFactory
    ):
        await _create_resource(client, og_create_res_fact, "Ghawar")

        response = await client.get(f"{FIELDS}/sources")
        assert response.status_code == 200, response.text

        assert response.json()["total_count"] >= 1
        item = response.json()["items"][0]
        source_id = item["id"]
        response = await client.get(f"{FIELDS}/sources/{source_id}")
        assert response.status_code == 200, response.text
        assert response.json()["id"] == source_id
        assert response.json()["name"] == item["name"]


class TestFieldSuggestions:
    @pytest.mark.anyio
    async def test_suggest_uses_only_licensed_sources(
        self, client: AsyncClient, og_create_res_fact: ResourceCreateFactory, grant
    ):
        resource = og_create_res_fact(sources=[("gem", False), ("wm", False)])
        gem, wm = resource.source_data
        gem.basin = gem.region = None
        wm.basin = "Restricted basin"
        created = await client.post(FIELDS, json=resource.model_dump(mode="json"))
        assert created.status_code == 200, created.text
        resource_id = created.json()["id"]
        grant({RESOURCE_READ, SERVICE_LLM_SUGGEST, "source:read:gem"})

        fields = ["basin", "region"]
        suggestions = [
            FieldSuggestion(
                resource_id=resource_id,
                field=field,
                value=value,
                citations=[],
                model="test",
                rationale="Test suggestion",
                observed_at=datetime(2026, 1, 1, tzinfo=UTC),
                foundry_response={},
            )
            for field, value in zip(fields, ["Permian", "West Texas"], strict=True)
        ]
        with patch.object(
            oil_gas_fields, "suggest_missing_field_values", return_value=suggestions
        ) as suggest:
            resp = await client.post(
                f"{FIELDS}/{resource_id}/suggest", json={"fields": fields}
            )

        assert resp.status_code == 200, resp.text
        assert resp.json() == [s.model_dump(mode="json") for s in suggestions]
        assert suggest.await_args.kwargs["fields"] == fields
        detail = suggest.await_args.kwargs["detail_view"]
        assert [s.source for s in detail.source_data] == ["gem"]
        assert detail.data.basin is None

    @pytest.mark.anyio
    @pytest.mark.parametrize(
        "error, status",
        [
            (LLMConfigurationError("Not configured"), 503),
            (AzureResponsesError("Failed"), 502),
        ],
    )
    async def test_suggest_maps_errors(
        self, client: AsyncClient, og_create_res_fact, error, status
    ):
        resource_id = await _create_resource(client, og_create_res_fact, "Ghawar")
        with patch.object(
            oil_gas_fields, "suggest_missing_field_values", side_effect=error
        ):
            resp = await client.post(
                f"{FIELDS}/{resource_id}/suggest", json={"fields": ["basin"]}
            )

        assert resp.status_code == status


class TestMerges:
    @pytest.mark.anyio
    async def test_create_skips_groups_already_queued(
        self, client: AsyncClient, og_create_res_fact: ResourceCreateFactory
    ):
        a, b, c = [
            await _create_resource(client, og_create_res_fact, name)
            for name in ("Ghawar", "Burgan", "Safaniya")
        ]
        first = await client.post(f"{FIELDS}/merges", json=[{"resource_ids": [a, b]}])
        assert first.status_code == 200, first.text

        second = await client.post(
            f"{FIELDS}/merges",
            json=[
                {"resource_ids": [b, a]},
                {"resource_ids": [a, c]},
                {"resource_ids": [c, a]},
            ],
        )

        assert second.status_code == 200, second.text
        assert second.json()["skipped"] == [[b, a], [c, a]]
        assert [m["resource_ids"] for m in second.json()["created"]] == [[a, c]]

    @pytest.mark.anyio
    async def test_invalid_group_rolls_back_batch(
        self, client: AsyncClient, og_create_res_fact
    ):
        ids = [
            await _create_resource(client, og_create_res_fact, name)
            for name in ("A", "B")
        ]
        resp = await client.post(
            f"{FIELDS}/merges",
            json=[{"resource_ids": ids}, {"resource_ids": [998, 999]}],
        )

        assert resp.status_code == 404
        assert (await client.get(f"{FIELDS}/merges")).json()["items"] == []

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
        created = await client.post(f"{FIELDS}/merges", json=[{"resource_ids": [a, b]}])
        merge_url = f"{FIELDS}/merges/{created.json()['created'][0]['id']}"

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
        resp = await client.patch(f"{FIELDS}/merges/1", json=body)

        assert resp.status_code == 422

    @pytest.mark.anyio
    async def test_suggest_leaves_out_queued_groups(
        self, client: AsyncClient, og_create_res_fact: ResourceCreateFactory
    ):
        a, b, c, d = [
            await _create_resource(client, og_create_res_fact, f"Field {n}")
            for n in range(4)
        ]
        await client.post(f"{FIELDS}/merges", json=[{"resource_ids": [a, b]}])

        with patch.object(link_actions, "match", autospec=True) as match:
            match.return_value = [(a, b), (c, d)]
            resp = await client.get(f"{FIELDS}/merges/suggest")

        assert resp.status_code == 200, resp.text
        assert resp.json() == {"groups": [[c, d]], "already_queued": 1}
        listed = await client.get(f"{FIELDS}/merges")
        assert listed.json()["total_count"] == 1
        batch = [{"resource_ids": group} for group in resp.json()["groups"]]
        queued = await client.post(f"{FIELDS}/merges", json=batch)
        assert [item["resource_ids"] for item in queued.json()["created"]] == [[c, d]]
        assert (await client.get(f"{FIELDS}/merges")).json()["total_count"] == 2
