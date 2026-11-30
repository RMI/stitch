"""Route-level licensing: a caller never sees values from sources they can't read.

One resource holds a ``wm`` source and a ``gem`` source. ``wm`` outranks ``gem``
in the source priority, so with every source the resource shows the ``wm``
name; a caller licensed for the public sources only (no ``wm``) must see the
``gem`` name instead, through every read route.
"""

from httpx import AsyncClient
import pytest

from stitch.api.auth.permissions import RESOURCE_READ, SOURCE_READ_PREFIX
from stitch.api.db.read_model.permissions import PUBLIC_SOURCES

WM_NAME = "Wm Licensed Name"
GEM_NAME = "Gem Public Name"


@pytest.fixture
async def seeded(client: AsyncClient, og_field_resource_factory, source_maker):
    """Create the resource with every permission; return (resource id, wm source id)."""
    model = og_field_resource_factory.build(
        id=None,
        source_data=[
            source_maker(source="wm", managed=False, name=WM_NAME),
            source_maker(source="gem", managed=False, name=GEM_NAME),
        ],
        constituents=frozenset(),
        repointed_to=None,
        view=None,
        provenance={},
    )
    resp = await client.post("/oil-gas-fields/", json=model.model_dump(mode="json"))
    assert resp.status_code == 200, resp.text
    resource_id = resp.json()["id"]

    # With every source, wm wins: hiding it below is what changes the name.
    assert (await _get(client, f"/oil-gas-fields/{resource_id}"))["name"] == WM_NAME
    detail = await _get(client, f"/oil-gas-fields/{resource_id}/detail")
    [wm_id] = [s["id"] for s in detail["source_data"] if s["source"] == "wm"]
    return resource_id, wm_id


@pytest.fixture
def public_only(grant) -> None:
    """Authenticate as a caller who can read the public sources, but not wm."""
    grant(
        {RESOURCE_READ} | {f"{SOURCE_READ_PREFIX}{s}" for s in PUBLIC_SOURCES},
        sub="test|public-only",
    )


async def _get(client: AsyncClient, url: str, **params) -> dict:
    resp = await client.get(url, params=params)
    assert resp.status_code == 200, resp.text
    return resp.json()


@pytest.mark.anyio
async def test_resource_shows_licensed_value(client, seeded, public_only):
    resource_id, _ = seeded
    body = await _get(client, f"/oil-gas-fields/{resource_id}")
    assert body["name"] == GEM_NAME


@pytest.mark.anyio
async def test_detail_omits_unlicensed_source_data(client, seeded, public_only):
    resource_id, _ = seeded
    body = await _get(client, f"/oil-gas-fields/{resource_id}/detail")
    assert [s["source"] for s in body["source_data"]] == ["gem"]
    assert (body["data"]["name"], body["provenance"]["name"]) == (GEM_NAME, "gem")


@pytest.mark.anyio
async def test_list_shows_licensed_value(client, seeded, public_only):
    resource_id, _ = seeded
    body = await _get(client, "/oil-gas-fields/")
    [row] = [item for item in body["items"] if item["id"] == resource_id]
    assert (row["data"]["name"], row["provenance"]["name"]) == (GEM_NAME, "gem")


@pytest.mark.anyio
async def test_unlicensed_source_is_not_found(client, seeded, public_only):
    _, wm_id = seeded
    resp = await client.get(f"/oil-gas-field-sources/{wm_id}")
    assert resp.status_code == 404, resp.text
