"""Every v2 route is wired to exactly the permissions it should require."""

from stitch.api.auth.permissions import (
    MERGE_CANDIDATE_CREATE as MC_CREATE,
    MERGE_CANDIDATE_READ as MC_READ,
    MERGE_CANDIDATE_REVIEW as MC_REVIEW,
    RESOURCE_READ,
    RESOURCE_WRITE,
    SERVICE_LLM_SUGGEST,
    SOURCE_READ_ANY,
    SOURCE_READ_PERMISSIONS,
    SOURCE_WRITE,
)
from stitch.api.v2 import oil_gas_fields

from .test_route_permissions import _required_permissions

EXPECTED: dict[tuple[str, str], frozenset[str]] = {
    ("GET", "/oil-gas-fields"): {RESOURCE_READ},
    ("POST", "/oil-gas-fields"): {RESOURCE_WRITE},
    ("GET", "/oil-gas-fields/filter-options"): frozenset(),
    ("GET", "/oil-gas-fields/sources"): {SOURCE_READ_ANY},
    ("GET", "/oil-gas-fields/sources/{id}"): {SOURCE_READ_ANY},
    ("GET", "/oil-gas-fields/merges"): {MC_READ},
    ("POST", "/oil-gas-fields/merges"): {MC_CREATE},
    ("GET", "/oil-gas-fields/merges/suggest"): {MC_CREATE},
    ("GET", "/oil-gas-fields/merges/{id}"): {MC_READ},
    ("PATCH", "/oil-gas-fields/merges/{id}"): {MC_REVIEW},
    ("GET", "/oil-gas-fields/{id}"): {RESOURCE_READ},
    ("GET", "/oil-gas-fields/{id}/sources"): {RESOURCE_READ},
    ("POST", "/oil-gas-fields/{id}/sources"): {RESOURCE_WRITE, SOURCE_WRITE},
    ("POST", "/oil-gas-fields/{id}/suggest"): {RESOURCE_READ, SERVICE_LLM_SUGGEST},
    ("GET", "/oil-gas-fields/{id}/fields/{field}/sources"): {RESOURCE_READ},
    ("PUT", "/oil-gas-fields/{id}/fields/{field}/sources/priority"): {
        RESOURCE_WRITE,
        *SOURCE_READ_PERMISSIONS,
    },
}


def test_every_v2_route_requires_its_expected_permissions():
    # Health and /auth/me reuse v1's routers, so test_route_permissions covers
    # them; this test checks the routes written for v2.
    actual = {
        (method, route.path_format): _required_permissions(route.dependant)
        for route in oil_gas_fields.router.routes
        for method in route.methods
    }
    assert actual == {key: frozenset(v) for key, v in EXPECTED.items()}
