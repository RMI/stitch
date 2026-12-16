from __future__ import annotations

from contextlib import AbstractAsyncContextManager
import json

import pytest
from fastapi.testclient import TestClient
from stitch.client import StitchAPIError

from stitch.llm import auth as auth_module
from stitch.llm.auth import (
    SERVICE_LLM_SUGGEST,
    TokenClaims,
    get_current_user,
    get_token_claims,
)
from stitch.llm.azure_responses import AzureResponsesResult
from stitch.llm.entities import User
from stitch.llm.errors import LLMConfigurationError
from stitch.llm import main as main_module
from stitch.llm.main import app
from stitch.llm.routers import oil_gas_fields as route_module
from stitch.llm.settings import Settings
from stitch.ogsi.model import OSMSource, FacilityDetailView, SourceRecord
from stitch.ogsi.model.og_field import WasteFacilityBase
from datetime import UTC, datetime


def make_detail_view(**data) -> FacilityDetailView:
    return FacilityDetailView(
        id=42,
        data=WasteFacilityBase(name="Alpha", country="USA", **data),
        provenance={},
        source_data=[
            OSMSource(
                source="osm",
                name="Alpha",
                country="USA",
                source_record=SourceRecord(
                    observed_at=datetime(2026, 1, 1, tzinfo=UTC),
                    producer="test",
                    payload={"kind": "fixture"},
                ),
                **data,
            ),
        ],
    )


class FakeStitchApiClient(AbstractAsyncContextManager["FakeStitchApiClient"]):
    def __init__(
        self,
        *,
        detail_view: FacilityDetailView | None = None,
        error: Exception | None = None,
    ) -> None:
        self.detail_view = detail_view
        self.error = error
        self.detail_calls: list[int] = []

    async def __aenter__(self) -> "FakeStitchApiClient":
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        return None

    async def get_facility_detail(self, resource_id: int) -> FacilityDetailView:
        self.detail_calls.append(resource_id)
        if self.error is not None:
            raise self.error
        assert self.detail_view is not None
        return self.detail_view


class FakeAzureResponsesClient(AbstractAsyncContextManager["FakeAzureResponsesClient"]):
    def __init__(
        self,
        *,
        output_text: str = "VALUE: Acme Waste Services\nRATIONALE: Public sources identify the operator.",
        model: str = "test-model",
        response_payload: dict | None = None,
        error: Exception | None = None,
    ) -> None:
        self.output_text = output_text
        self.model = model
        self.response_payload = response_payload
        self.error = error
        self.calls: list[dict] = []

    async def __aenter__(self) -> "FakeAzureResponsesClient":
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        return None

    async def generate_field_suggestion(self, *, field, input_messages):
        self.calls.append({"field": field, "input_messages": input_messages})
        if self.error is not None:
            raise self.error
        return AzureResponsesResult(
            output_text=self.output_text,
            model=self.model,
            request_payload={
                "model": self.model,
                "input": input_messages,
                "store": False,
                "tools": [{"type": "web_search"}],
            },
            response_payload=self.response_payload
            or {
                "id": "resp_test",
                "model": self.model,
                "output_text": self.output_text,
            },
        )


@pytest.fixture
def test_client(monkeypatch: pytest.MonkeyPatch):
    async def override_current_user() -> User:
        return User(
            id=1,
            sub="test|user",
            email="test@example.com",
            name="Test User",
        )

    def override_token_claims() -> TokenClaims:
        return TokenClaims(
            sub="test|user",
            permissions=frozenset({SERVICE_LLM_SUGGEST}),
        )

    test_settings = Settings(
        auth_disabled=True,
        azure_openai_base_url=None,
        azure_openai_api_key=None,
        azure_openai_model=None,
    )
    monkeypatch.setattr(auth_module, "get_settings", lambda: test_settings)
    monkeypatch.setattr(route_module, "get_settings", lambda: test_settings)
    monkeypatch.setattr(
        main_module, "validate_downstream_auth_config_at_startup", lambda: None
    )
    app.dependency_overrides[get_current_user] = override_current_user
    app.dependency_overrides[get_token_claims] = override_token_claims

    with TestClient(app) as client:
        yield client

    app.dependency_overrides.clear()


def test_get_suggestion_requires_service_permission(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def override_current_user() -> User:
        return User(
            id=1,
            sub="test|user",
            email="test@example.com",
            name="Test User",
        )

    def override_token_claims() -> TokenClaims:
        return TokenClaims(sub="test|user", permissions=frozenset())

    test_settings = Settings(
        auth_disabled=True,
        azure_openai_base_url=None,
        azure_openai_api_key=None,
        azure_openai_model=None,
    )
    monkeypatch.setattr(auth_module, "get_settings", lambda: test_settings)
    monkeypatch.setattr(route_module, "get_settings", lambda: test_settings)
    monkeypatch.setattr(
        main_module, "validate_downstream_auth_config_at_startup", lambda: None
    )
    app.dependency_overrides[get_current_user] = override_current_user
    app.dependency_overrides[get_token_claims] = override_token_claims

    with TestClient(app) as client:
        response = client.get("/api/v1/facilities/42?field=operator")

    app.dependency_overrides.clear()

    assert response.status_code == 403
    assert SERVICE_LLM_SUGGEST in response.json()["detail"]


def install_fakes(
    monkeypatch: pytest.MonkeyPatch,
    *,
    stitch_client: FakeStitchApiClient,
    azure_client: FakeAzureResponsesClient | None = None,
) -> FakeAzureResponsesClient:
    azure_client = azure_client or FakeAzureResponsesClient()
    monkeypatch.setattr(route_module, "StitchApiClient", lambda: stitch_client)
    monkeypatch.setattr(route_module, "AzureResponsesClient", lambda: azure_client)
    return azure_client


def enable_foundry_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = Settings(
        auth_disabled=False,
        azure_openai_base_url=None,
        azure_openai_api_key=None,
        azure_openai_model=None,
    )
    monkeypatch.setattr(route_module, "get_settings", lambda: settings)


def test_get_suggestion_returns_validated_value(
    test_client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    enable_foundry_mode(monkeypatch)
    stitch_client = FakeStitchApiClient(detail_view=make_detail_view(operator=None))
    azure_client = install_fakes(
        monkeypatch,
        stitch_client=stitch_client,
        azure_client=FakeAzureResponsesClient(
            output_text="VALUE:   Acme Waste Services  \nRATIONALE: Public sources identify the operator.",
            response_payload={
                "id": "resp_test",
                "model": "test-model",
                "output_text": "VALUE:   Acme Waste Services  \nRATIONALE: Public sources identify the operator.",
                "output": [
                    {
                        "content": [
                            {
                                "annotations": [
                                    {
                                        "type": "url_citation",
                                        "url": "https://example.com/article",
                                        "title": "Example Article",
                                    }
                                ]
                            }
                        ]
                    }
                ],
            },
        ),
    )

    response = test_client.get("/api/v1/facilities/42?field=operator")

    assert response.status_code == 200
    body = response.json()
    assert body["observed_at"].endswith("Z")
    prompt_payload = json.loads(azure_client.calls[0]["input_messages"][1]["content"])
    assert "source_record" not in prompt_payload["source_records"][0]
    assert body == {
        "resource_id": 42,
        "field": "operator",
        "value": "Acme Waste Services",
        "citations": [
            {"url": "https://example.com/article", "title": "Example Article"}
        ],
        "query_succeeded": True,
        "model": "test-model",
        "rationale": "Public sources identify the operator.",
        "observed_at": body["observed_at"],
        "foundry_request": {
            "model": "test-model",
            "input": azure_client.calls[0]["input_messages"],
            "store": False,
            "tools": [{"type": "web_search"}],
        },
        "foundry_response": {
            "id": "resp_test",
            "model": "test-model",
            "output_text": "VALUE:   Acme Waste Services  \nRATIONALE: Public sources identify the operator.",
            "output": [
                {
                    "content": [
                        {
                            "annotations": [
                                {
                                    "type": "url_citation",
                                    "url": "https://example.com/article",
                                    "title": "Example Article",
                                }
                            ]
                        }
                    ]
                }
            ],
        },
    }
    assert stitch_client.detail_calls == [42]
    assert azure_client.calls[0]["field"] == "operator"


def test_get_suggestion_runs_when_field_already_populated(
    test_client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    enable_foundry_mode(monkeypatch)
    stitch_client = FakeStitchApiClient(
        detail_view=make_detail_view(operator="Acme Waste Services")
    )
    azure_client = install_fakes(
        monkeypatch,
        stitch_client=stitch_client,
        azure_client=FakeAzureResponsesClient(
            output_text="VALUE: Delta Waste Services\nRATIONALE: Public sources identify the operator.",
            response_payload={
                "id": "resp_test",
                "model": "test-model",
                "output_text": "VALUE: Delta Waste Services\nRATIONALE: Public sources identify the operator.",
                "output": [
                    {
                        "content": [
                            {
                                "annotations": [
                                    {
                                        "type": "url_citation",
                                        "url": "https://example.com/article",
                                        "title": "Example Article",
                                    }
                                ]
                            }
                        ]
                    }
                ],
            },
        ),
    )

    response = test_client.get("/api/v1/facilities/42?field=operator")

    assert response.status_code == 200
    assert response.json()["value"] == "Delta Waste Services"
    assert azure_client.calls[0]["field"] == "operator"


def test_get_suggestion_maps_stitch_404(
    test_client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    stitch_client = FakeStitchApiClient(
        error=StitchAPIError("missing", status_code=404)
    )
    install_fakes(monkeypatch, stitch_client=stitch_client)

    response = test_client.get("/api/v1/facilities/42?field=operator")

    assert response.status_code == 404


def test_get_suggestion_maps_missing_azure_config(
    test_client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        auth_module,
        "get_settings",
        lambda: Settings(
            auth_disabled=False,
            azure_openai_base_url=None,
            azure_openai_api_key=None,
            azure_openai_model=None,
        ),
    )
    monkeypatch.setattr(
        route_module,
        "get_settings",
        lambda: Settings(
            auth_disabled=False,
            azure_openai_base_url=None,
            azure_openai_api_key=None,
            azure_openai_model=None,
        ),
    )
    stitch_client = FakeStitchApiClient(detail_view=make_detail_view(operator=None))
    install_fakes(
        monkeypatch,
        stitch_client=stitch_client,
        azure_client=FakeAzureResponsesClient(
            error=LLMConfigurationError("Azure OpenAI settings are not configured.")
        ),
    )

    response = test_client.get("/api/v1/facilities/42?field=operator")

    assert response.status_code == 503


def test_get_suggestion_returns_placeholder_when_auth_disabled_and_azure_missing(
    test_client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    stitch_client = FakeStitchApiClient(detail_view=make_detail_view(operator=None))
    azure_client = install_fakes(monkeypatch, stitch_client=stitch_client)

    response = test_client.get("/api/v1/facilities/42?field=operator")

    assert response.status_code == 200
    assert response.json()["value"] == ":warning: placeholder LLM value"
    assert response.json()["citations"] == []
    assert response.json()["model"] == "placeholder-llm"
    assert response.json()["observed_at"].endswith("Z")
    assert azure_client.calls == []


def test_get_suggestion_returns_null_for_non_string_placeholder_fallback(
    test_client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    stitch_client = FakeStitchApiClient(detail_view=make_detail_view(opening_year=None))
    azure_client = install_fakes(monkeypatch, stitch_client=stitch_client)

    response = test_client.get("/api/v1/facilities/42?field=opening_year")

    assert response.status_code == 200
    assert response.json()["value"] is None
    assert response.json()["citations"] == []
    assert response.json()["model"] == "placeholder-llm"
    assert response.json()["observed_at"].endswith("Z")
    assert azure_client.calls == []


def test_get_suggestion_maps_invalid_model_output(
    test_client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    enable_foundry_mode(monkeypatch)
    stitch_client = FakeStitchApiClient(
        detail_view=make_detail_view(facility_type=None)
    )
    install_fakes(
        monkeypatch,
        stitch_client=stitch_client,
        azure_client=FakeAzureResponsesClient(
            output_text="VALUE: Subsea\nRATIONALE: Public sources identify the facility type.",
            response_payload={
                "id": "resp_test",
                "model": "test-model",
                "output_text": "VALUE: Subsea\nRATIONALE: Public sources identify the facility type.",
                "output": [
                    {
                        "content": [
                            {
                                "annotations": [
                                    {
                                        "type": "url_citation",
                                        "url": "https://example.com/article",
                                        "title": "Example Article",
                                    }
                                ]
                            }
                        ]
                    }
                ],
            },
        ),
    )

    response = test_client.get("/api/v1/facilities/42?field=facility_type")

    assert response.status_code == 502


def test_get_suggestion_returns_null_when_no_public_citation_found(
    test_client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    enable_foundry_mode(monkeypatch)
    stitch_client = FakeStitchApiClient(detail_view=make_detail_view(operator=None))
    install_fakes(
        monkeypatch,
        stitch_client=stitch_client,
        azure_client=FakeAzureResponsesClient(
            output_text="VALUE: Acme Waste Services\nRATIONALE: I could not verify the operator with public citations."
        ),
    )

    response = test_client.get("/api/v1/facilities/42?field=operator")

    assert response.status_code == 200
    assert response.json()["value"] is None
    assert response.json()["citations"] == []
    assert response.json()["query_succeeded"] is True


def test_get_suggestion_returns_null_when_annotations_absent(
    test_client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    enable_foundry_mode(monkeypatch)
    output_text = (
        "VALUE: LA County Sanitation Districts\n"
        "RATIONALE: Public sources name the operator of Puente Hills Landfill."
    )
    stitch_client = FakeStitchApiClient(detail_view=make_detail_view(operator=None))
    install_fakes(
        monkeypatch,
        stitch_client=stitch_client,
        azure_client=FakeAzureResponsesClient(
            output_text=output_text,
            response_payload={
                "id": "resp_test",
                "model": "test-model",
                "output": [
                    {
                        "type": "message",
                        "content": [
                            {
                                "type": "output_text",
                                "annotations": [],
                                "text": output_text,
                            }
                        ],
                    }
                ],
            },
        ),
    )

    response = test_client.get("/api/v1/facilities/42?field=operator")

    assert response.status_code == 200
    assert response.json()["value"] is None
    assert response.json()["citations"] == []
    assert (
        response.json()["rationale"]
        == "Public sources name the operator of Puente Hills Landfill."
    )
    assert response.json()["query_succeeded"] is True
