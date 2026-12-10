import pytest

from stitch.api.v2 import create_v2_app


# Check that the open api schema generates sucessfully (fails if Self is used).
def test_openapi_schema_generates():
    schema = create_v2_app().openapi()  # should not raise
    assert schema["openapi"].startswith("3.")
    assert "paths" in schema and schema["paths"]  # sanity check: not empty


def _resolve_component_schema(schema: dict, schema_ref: dict) -> dict:
    ref = schema_ref["$ref"]
    _, _, component_path = ref.partition("#/")
    resolved = schema
    for part in component_path.split("/"):
        resolved = resolved[part]
    return resolved


def test_openapi_exposes_client_library_contract():
    schema = create_v2_app().openapi()
    paths = schema["paths"]

    assert "get" in paths["/health"]

    list_operation = paths["/oil-gas-fields"]["get"]
    create_operation = paths["/oil-gas-fields"]["post"]
    assert "parameters" in list_operation
    assert create_operation["requestBody"]["content"]["application/json"]["schema"]

    assert "/oil-gas-fields/sources" in paths
    assert "/oil-gas-fields/sources/{id}" in paths

    merge_operation = paths["/oil-gas-fields/merges"]["post"]
    assert merge_operation["requestBody"]["content"]["application/json"]["schema"]

    source_create_operation = paths["/oil-gas-fields/{id}/sources"]["post"]
    source_create_schema = source_create_operation["requestBody"]["content"][
        "application/json"
    ]["schema"]
    source_create_component = _resolve_component_schema(
        schema, source_create_schema["oneOf"][0]
    )
    assert "source_record" in source_create_component["required"]

    list_schema = list_operation["responses"]["200"]["content"]["application/json"][
        "schema"
    ]
    list_component = _resolve_component_schema(schema, list_schema)
    assert list_component["type"] == "object"
    assert "items" in list_component["properties"]

    # STIT-418: the resource read view exposes the redirect flag so a client can
    # tell the returned resource is not the one it requested.
    detail_schema = paths["/oil-gas-fields/{id}"]["get"]["responses"]["200"]["content"][
        "application/json"
    ]["schema"]
    detail_component = _resolve_component_schema(schema, detail_schema)
    assert detail_component["type"] == "object"
    assert {"id", "data", "requested_resource_id"}.issubset(
        detail_component["properties"]
    )


def test_openapi_declares_bearer_auth_on_protected_routes():
    schema = create_v2_app().openapi()
    paths = schema["paths"]

    assert schema["components"]["securitySchemes"] == {
        "HTTPBearer": {"type": "http", "scheme": "bearer"}
    }
    assert paths["/oil-gas-fields"]["get"]["security"] == [{"HTTPBearer": []}]
    assert "security" not in paths["/health"]["get"]


@pytest.mark.anyio
async def test_v2_serves_its_own_openapi_document():
    from httpx import ASGITransport, AsyncClient

    from stitch.api.main import app

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        response = await ac.get("/api/v2/openapi.json")

    assert response.status_code == 200
    assert "/oil-gas-fields" in response.json()["paths"]
