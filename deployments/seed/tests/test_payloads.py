from __future__ import annotations

import json
from collections import Counter, defaultdict

import pytest
from pydantic import TypeAdapter

from stitch.ogsi.model import FacilitySource
from stitch.seed.payloads import MEASUREMENT_FIELDS, iter_payloads


def _faker_payloads(count: int = 200) -> list[dict]:
    return list(
        iter_payloads(static_payload_dir=None, facility_count=count, random_seed=7)
    )


def test_iter_payloads_adds_source_record_to_faker_payloads() -> None:
    payloads = _faker_payloads(count=1)

    source = payloads[0]["source_data"][0]
    source_record = source["source_record"]

    assert source_record["record_id"] == "faker:1:1"
    assert source_record["run_id"]
    assert source_record["producer"].startswith("stitch-seed/")
    assert source_record["payload"]["kind"] == "seed_faker"
    assert source_record["payload"]["random_seed"] == 7
    assert source_record["payload"]["facility_index"] == 1

    original_source = dict(source)
    original_source.pop("source_record")
    assert source_record["payload"]["source"] == original_source


def test_faker_payloads_validate_against_the_model() -> None:
    adapter = TypeAdapter(FacilitySource)
    for payload in _faker_payloads():
        for source in payload["source_data"]:
            adapter.validate_python(source)


def test_faker_payloads_are_reproducible_for_a_seed() -> None:
    def strip_records(payloads: list[dict]) -> list[list[dict]]:
        return [
            [
                {k: v for k, v in source.items() if k != "source_record"}
                for source in payload["source_data"]
            ]
            for payload in payloads
        ]

    assert strip_records(_faker_payloads(50)) == strip_records(_faker_payloads(50))


def test_faker_payloads_include_both_restricted_sources() -> None:
    sources = Counter(
        source["source"]
        for payload in _faker_payloads()
        for source in payload["source_data"]
    )

    assert set(sources) == {"ghgrp", "lmop", "waste_atlas", "osm"}
    assert sources["waste_atlas"] / sources.total() > 0.15
    assert sources["lmop"] / sources.total() > 0.05


def test_us_only_sources_report_us_facilities() -> None:
    for payload in _faker_payloads():
        for source in payload["source_data"]:
            if source["source"] in {"ghgrp", "lmop"}:
                assert source["country"] == "USA"


def test_faker_payloads_include_every_measurement() -> None:
    reported = {
        field
        for payload in _faker_payloads()
        for source in payload["source_data"]
        for field in MEASUREMENT_FIELDS
        if source.get(field) is not None
    }

    assert reported == set(MEASUREMENT_FIELDS)


def test_faker_payloads_include_both_values_of_every_boolean() -> None:
    booleans = (
        "is_location_exact",
        "is_year_exact",
        "has_landfill_gas_collection",
        "has_cover",
    )
    seen: dict[str, set] = {field: set() for field in booleans}
    for payload in _faker_payloads():
        for source in payload["source_data"]:
            for field in booleans:
                if field in source:
                    seen[field].add(source[field])

    assert seen == {field: {True, False} for field in booleans}


def test_faker_payloads_include_every_posting_style() -> None:
    postings = Counter(
        payload["source_data"][0]["source_record"]["payload"]["posting"]
        for payload in _faker_payloads()
    )

    assert set(postings) == {"single", "exact", "fuzzy", "merged"}


def test_exact_clusters_share_name_and_country_so_link_all_finds_them() -> None:
    clusters: dict[int, list[dict]] = defaultdict(list)
    for payload in _faker_payloads():
        record = payload["source_data"][0]["source_record"]["payload"]
        if record["posting"] == "exact":
            clusters[record["facility_index"]].append(payload["source_data"][0])

    assert len(clusters) >= 5
    for sources in clusters.values():
        assert len(sources) >= 2
        assert len({source["name"].casefold() for source in sources}) == 1
        assert len({source["country"] for source in sources}) == 1


def test_fuzzy_clusters_use_different_names() -> None:
    clusters: dict[int, list[dict]] = defaultdict(list)
    for payload in _faker_payloads():
        record = payload["source_data"][0]["source_record"]["payload"]
        if record["posting"] == "fuzzy":
            clusters[record["facility_index"]].append(payload["source_data"][0])

    assert clusters
    for sources in clusters.values():
        assert len({source["name"].casefold() for source in sources}) > 1


def test_iter_payloads_adds_source_record_to_static_payloads(tmp_path) -> None:
    payload_file = tmp_path / "source.json"
    payload_file.write_text(
        json.dumps(
            {
                "id": 1,
                "source_data": [{"source": "osm", "name": "Alpha", "country": "USA"}],
                "constituents": [],
            }
        ),
        encoding="utf-8",
    )

    payloads = list(
        iter_payloads(
            static_payload_dir=str(tmp_path),
            facility_count=0,
            random_seed=7,
        )
    )

    assert len(payloads) == 1
    source = payloads[0]["source_data"][0]
    source_record = source["source_record"]

    assert source_record["record_id"] == "static:source.json:1:1"
    assert source_record["payload"] == {
        "kind": "seed_static",
        "source": {"source": "osm", "name": "Alpha", "country": "USA"},
        "path": str(payload_file),
        "item_index": 1,
        "source_index": 1,
    }


def test_iter_payloads_rejects_preexisting_source_record_in_static_payloads(
    tmp_path,
) -> None:
    payload_file = tmp_path / "source.json"
    payload_file.write_text(
        json.dumps(
            {
                "id": 1,
                "source_data": [
                    {
                        "source": "osm",
                        "name": "Alpha",
                        "country": "USA",
                        "source_record": {"producer": "already-there"},
                    }
                ],
                "constituents": [],
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="must not already include source_record"):
        list(
            iter_payloads(
                static_payload_dir=str(tmp_path),
                facility_count=0,
                random_seed=7,
            )
        )
