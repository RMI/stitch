import pytest

from stitch.api.main import app


def test_openapi_paths_use_v2_prefix():
    paths = app.openapi()["paths"]
    assert paths
    assert all(path.startswith("/api/v2/") for path in paths)


def test_openapi_declares_bearer_auth_on_protected_routes():
    schema = app.openapi()
    bearer = schema["components"]["securitySchemes"]["HTTPBearer"]
    assert bearer["type"] == "http"
    assert bearer["scheme"] == "bearer"
    for path, methods in schema["paths"].items():
        for operation in methods.values():
            if path in {"/api/v2/health", "/api/v2/health/details"}:
                assert "security" not in operation
            else:
                assert operation["security"] == [{"HTTPBearer": []}]


@pytest.mark.anyio
async def test_documentation_is_accessible(client):
    for path in ("/openapi.json", "/docs", "/redoc"):
        assert (await client.get(path)).status_code == 200
