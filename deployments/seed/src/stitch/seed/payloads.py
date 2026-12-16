"""Seed payloads: fake waste facilities, plus any static JSON payloads.

The generated data is obviously fake (Faker place and company names) but shaped
like the real sources WasteMAP ingests:

* ``ghgrp`` (EPA GHGRP) and ``lmop`` (EPA LMOP) report US landfills only.
  GHGRP is dense, LMOP fills gaps GHGRP leaves (notably ``owner``).
* ``waste_atlas`` and ``osm`` report facilities worldwide, sparsely, and often
  under the facility's local-language name.
* ``lmop`` and ``waste_atlas`` are licensed (restricted) sources, so hiding them
  either removes a facility outright or falls back to another source's value.

Some facilities are reported by several sources. Those are posted one of three
ways, to give each demo flow something to work with:

* ``exact``: one resource per source, same name (ignoring case) and country,
  so the link-all action finds them as merge candidates.
* ``fuzzy``: one resource per source with a slightly different name, left for
  manual merge review.
* ``merged``: one resource carrying every source, to show per-field
  provenance and source priority.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import UTC, datetime
from importlib.metadata import PackageNotFoundError, version
import json
import logging
import math
from pathlib import Path
import random
from typing import Any, Callable, Iterable, Iterator
from uuid import uuid4

from faker import Faker

logger = logging.getLogger("stitch.seed")

PRODUCER_NAME = "stitch-seed"

US_BOUNDS = (30.0, 47.0, -120.0, -75.0)


@dataclass(frozen=True)
class Country:
    code: str
    faker_locale: str
    weight: int
    # (min_lat, max_lat, min_lon, max_lon): a rough box inside the country.
    bounds: tuple[float, float, float, float]
    # Local-language name templates by facility type; English is the fallback.
    local_names: dict[str, str] | None = None


_PT_NAMES = {
    "Sanitary Landfill": "Aterro Sanitário de {place}",
    "Controlled Dumpsite": "Aterro Controlado de {place}",
    "Dumpsite": "Lixão de {place}",
}
_ES_NAMES = {
    "Sanitary Landfill": "Relleno Sanitario de {place}",
    "Controlled Dumpsite": "Relleno Controlado de {place}",
    "Dumpsite": "Tiradero de {place}",
}
_TR_NAMES = {
    "Sanitary Landfill": "{place} Düzenli Depolama Sahası",
    "Dumpsite": "{place} Çöplüğü",
}

# Countries WasteMAP covers outside the US, weighted toward the larger ones.
# XKX (Kosovo) is one of the non-ISO codes the spec allows.
GLOBAL_COUNTRIES = (
    Country("BRA", "pt_BR", 4, (-30.0, -3.0, -60.0, -36.0), _PT_NAMES),
    Country("MEX", "es_MX", 3, (17.0, 30.0, -110.0, -90.0), _ES_NAMES),
    Country("IND", "en_IN", 4, (10.0, 30.0, 72.0, 88.0)),
    Country("NGA", "en_NG", 3, (5.0, 13.0, 3.0, 14.0)),
    Country("KEN", "en_KE", 2, (-4.0, 4.0, 34.0, 41.0)),
    Country("PHL", "fil_PH", 2, (7.0, 18.0, 118.0, 126.0)),
    Country("TUR", "tr_TR", 2, (37.0, 41.0, 27.0, 44.0), _TR_NAMES),
    Country("XKX", "en_US", 1, (42.2, 43.2, 20.2, 21.6)),
)

# English name suffix per facility type.
TYPE_SUFFIX = {
    "Sanitary Landfill": "Sanitary Landfill",
    "Controlled Dumpsite": "Controlled Dumpsite",
    "Dumpsite": "Dumpsite",
    "Incineration Facility": "Waste-to-Energy Plant",
    "Transfer Station": "Transfer Station",
    "Recycling Center": "Recycling Center",
    "Not a Waste Facility": "Depot",
    "Non-Municipal Waste Landfill": "Industrial Landfill",
}

GLOBAL_TYPE_WEIGHTS = {
    "Dumpsite": 30,
    "Controlled Dumpsite": 20,
    "Sanitary Landfill": 30,
    "Transfer Station": 7,
    "Recycling Center": 5,
    "Incineration Facility": 5,
    "Not a Waste Facility": 3,
}

LANDFILL_TYPES = {
    "Sanitary Landfill",
    "Controlled Dumpsite",
    "Dumpsite",
    "Non-Municipal Waste Landfill",
}

# How a multi-source facility is posted (see the module docstring).
POSTING_WEIGHTS = {"exact": 20, "fuzzy": 15, "merged": 65}

# Probability that a source reports each optional attribute. ``name`` and
# ``country`` are always reported (the model requires them).
COVERAGE: dict[str, dict[str, float]] = {
    "ghgrp": {
        "coords": 1.0,
        "operator": 0.95,
        "owner": 0.4,
        "facility_type": 1.0,
        "facility_status": 1.0,
        "waste_depth": 0.8,
        "year": 1.0,
        "opening_year": 0.9,
        "closing_year": 0.9,
        "area_square_meters": 0.0,
        "annual_incoming_waste_metric_tonnes": 0.6,
        "waste_in_place_metric_tonnes": 0.7,
        "ch4_emissions_metric_tonnes": 1.0,
        "gccs_collection_efficiency": 0.9,
        "is_location_exact": 1.0,
        "is_year_exact": 1.0,
        "has_landfill_gas_collection": 1.0,
        "has_cover": 0.5,
    },
    "lmop": {
        "coords": 0.9,
        "operator": 0.8,
        "owner": 0.9,
        "facility_type": 1.0,
        "facility_status": 0.9,
        "waste_depth": 0.0,
        "year": 1.0,
        "opening_year": 0.9,
        "closing_year": 0.9,
        "area_square_meters": 0.3,
        "annual_incoming_waste_metric_tonnes": 0.5,
        "waste_in_place_metric_tonnes": 0.8,
        "ch4_emissions_metric_tonnes": 0.0,
        "gccs_collection_efficiency": 0.6,
        "is_location_exact": 0.8,
        "is_year_exact": 1.0,
        "has_landfill_gas_collection": 1.0,
        "has_cover": 0.0,
    },
    "waste_atlas": {
        "coords": 1.0,
        "operator": 0.4,
        "owner": 0.3,
        "facility_type": 1.0,
        "facility_status": 0.8,
        "waste_depth": 0.5,
        "year": 1.0,
        "opening_year": 0.6,
        "closing_year": 0.5,
        "area_square_meters": 0.7,
        "annual_incoming_waste_metric_tonnes": 0.6,
        "waste_in_place_metric_tonnes": 0.4,
        "ch4_emissions_metric_tonnes": 0.0,
        "gccs_collection_efficiency": 0.0,
        "is_location_exact": 0.7,
        "is_year_exact": 0.7,
        "has_landfill_gas_collection": 0.3,
        "has_cover": 0.6,
    },
    "osm": {
        "coords": 1.0,
        "operator": 0.3,
        "owner": 0.0,
        "facility_type": 0.9,
        "facility_status": 0.3,
        "waste_depth": 0.0,
        "year": 0.0,
        "opening_year": 0.1,
        "closing_year": 0.0,
        "area_square_meters": 0.8,
        "annual_incoming_waste_metric_tonnes": 0.0,
        "waste_in_place_metric_tonnes": 0.0,
        "ch4_emissions_metric_tonnes": 0.0,
        "gccs_collection_efficiency": 0.0,
        "is_location_exact": 0.5,
        "is_year_exact": 0.0,
        "has_landfill_gas_collection": 0.0,
        "has_cover": 0.0,
    },
}

MEASUREMENT_FIELDS = (
    "area_square_meters",
    "annual_incoming_waste_metric_tonnes",
    "waste_in_place_metric_tonnes",
    "ch4_emissions_metric_tonnes",
    "gccs_collection_efficiency",
)

# Chance a landfill of each type has a gas collection system.
GAS_COLLECTION_PROBABILITY = {
    "Sanitary Landfill": 0.6,
    "Non-Municipal Waste Landfill": 0.4,
    "Controlled Dumpsite": 0.1,
    "Dumpsite": 0.02,
}

# Chance a landfill of each type covers its waste.
COVER_PROBABILITY = {
    "Sanitary Landfill": 0.9,
    "Non-Municipal Waste Landfill": 0.8,
    "Controlled Dumpsite": 0.6,
    "Dumpsite": 0.1,
}

# How likely each source's coordinates and data year are exact rather than
# approximated (a geocoded town centre, a year range collapsed to one year).
EXACT_LOCATION_PROBABILITY = {"ghgrp": 1.0, "lmop": 0.9, "waste_atlas": 0.6, "osm": 1.0}
EXACT_YEAR_PROBABILITY = {"ghgrp": 1.0, "lmop": 1.0, "waste_atlas": 0.3, "osm": 1.0}

# Data ("reporting") year each source's values apply to.
DATA_YEARS = {
    "ghgrp": (2023, 2023),
    "lmop": (2024, 2024),
    "waste_atlas": (2013, 2016),
    "osm": (2025, 2025),
}


@dataclass(frozen=True)
class Facility:
    """One real-world (fake) facility, before any source reports on it."""

    name: str
    local_name: str | None
    country: str
    latitude: float
    longitude: float
    facility_type: str
    facility_status: str
    waste_depth: str | None
    opening_year: int
    closing_year: int | None
    # MEASUREMENT_FIELDS -> value, None where it doesn't apply to the type.
    measurements: dict[str, float | None]
    has_cover: bool | None
    operator: str
    owner: str


def _producer() -> str:
    try:
        return f"{PRODUCER_NAME}/{version(PRODUCER_NAME)}"
    except PackageNotFoundError:
        return f"{PRODUCER_NAME}/unknown"


def _company(fake: Faker) -> str:
    # Faker likes commas in company names; drop them to keep values simple.
    return fake.company().replace(",", "")


def _coords(
    rng: random.Random, bounds: tuple[float, float, float, float]
) -> tuple[float, float]:
    min_lat, max_lat, min_lon, max_lon = bounds
    return (
        round(rng.uniform(min_lat, max_lat), 5),
        round(rng.uniform(min_lon, max_lon), 5),
    )


def _jitter(rng: random.Random, value: float) -> float:
    """Move a coordinate by up to ~500 m, as two sources rarely agree exactly."""
    return round(value + rng.uniform(-0.0045, 0.0045), 5)


def _waste_depth(rng: random.Random, facility_type: str) -> str | None:
    if facility_type not in LANDFILL_TYPES:
        return None
    deep_probability = 0.15 if "Dumpsite" in facility_type else 0.85
    return ">5m" if rng.random() < deep_probability else "<=5m"


def _log_uniform(rng: random.Random, low: float, high: float) -> float:
    """Sizes span orders of magnitude, so most facilities are small."""
    return math.exp(rng.uniform(math.log(low), math.log(high)))


def _measurements(
    rng: random.Random,
    facility_type: str,
    status: str,
    opening_year: int,
    closing_year: int | None,
) -> dict[str, float | None]:
    """Real-world-scale sizes, tonnages and emissions for one facility."""
    if facility_type == "Not a Waste Facility":
        return dict.fromkeys(MEASUREMENT_FIELDS)
    if facility_type not in LANDFILL_TYPES:
        # Transfer stations, recycling centers and incinerators pass waste
        # through: a small site, a yearly throughput, nothing left in place.
        return {
            "area_square_meters": _log_uniform(rng, 5_000, 50_000),
            "annual_incoming_waste_metric_tonnes": _log_uniform(rng, 20_000, 500_000),
            "waste_in_place_metric_tonnes": None,
            "ch4_emissions_metric_tonnes": None,
            "gccs_collection_efficiency": None,
        }
    annual = _log_uniform(rng, 10_000, 1_500_000)
    years_open = (closing_year or 2024) - opening_year + 1
    waste_in_place = min(annual * years_open * rng.uniform(0.5, 0.9), 40_000_000)
    efficiency = (
        rng.uniform(0.4, 0.9)
        if rng.random() < GAS_COLLECTION_PROBABILITY[facility_type]
        else None
    )
    # Roughly 1-6 kg of CH4 a year per tonne in place, less what is collected.
    generated = waste_in_place * rng.uniform(0.001, 0.006)
    ch4 = min(max(generated * (1 - (efficiency or 0)), 50), 60_000)
    return {
        "area_square_meters": _log_uniform(rng, 50_000, 3_000_000),
        "annual_incoming_waste_metric_tonnes": 0.0 if status == "Inactive" else annual,
        "waste_in_place_metric_tonnes": waste_in_place,
        "ch4_emissions_metric_tonnes": ch4,
        "gccs_collection_efficiency": efficiency,
    }


def _lifecycle(rng: random.Random) -> tuple[str, int, int | None]:
    opening_year = rng.randint(1955, 2018)
    if rng.random() < 0.2:
        closing_year = rng.randint(max(opening_year + 5, 1990), 2024)
        return "Inactive", opening_year, closing_year
    return "Active", opening_year, None


def _us_facility(fakers: dict[str, Faker], rng: random.Random) -> Facility:
    fake = fakers["en_US"]
    facility_type = (
        "Sanitary Landfill" if rng.random() < 0.85 else "Non-Municipal Waste Landfill"
    )
    if facility_type == "Sanitary Landfill":
        name = rng.choice(
            [
                f"{fake.city()} Landfill",
                f"{fake.city()} Regional Landfill",
                f"{fake.last_name()} County Sanitary Landfill",
            ]
        )
    else:
        name = f"{fake.last_name()} Industrial Landfill"
    status, opening_year, closing_year = _lifecycle(rng)
    latitude, longitude = _coords(rng, US_BOUNDS)
    operator = (
        f"{fake.last_name()} Waste Services"
        if rng.random() < 0.6
        else f"City of {fake.city()}"
    )
    owner = operator if rng.random() < 0.5 else f"{fake.last_name()} County"
    return Facility(
        name=name,
        local_name=None,
        country="USA",
        latitude=latitude,
        longitude=longitude,
        facility_type=facility_type,
        facility_status=status,
        waste_depth=_waste_depth(rng, facility_type),
        opening_year=opening_year,
        closing_year=closing_year,
        measurements=_measurements(
            rng, facility_type, status, opening_year, closing_year
        ),
        has_cover=(
            rng.random() < COVER_PROBABILITY[facility_type]
            if facility_type in LANDFILL_TYPES
            else None
        ),
        operator=operator,
        owner=owner,
    )


def _global_facility(fakers: dict[str, Faker], rng: random.Random) -> Facility:
    country = rng.choices(
        GLOBAL_COUNTRIES, weights=[c.weight for c in GLOBAL_COUNTRIES]
    )[0]
    fake = fakers[country.faker_locale]
    # en_IN's city() returns real city names; a surname keeps it obviously fake.
    place = (
        f"{fake.last_name()} Nagar" if country.code == "IND" else fake.city().strip()
    )
    facility_type = rng.choices(
        list(GLOBAL_TYPE_WEIGHTS), weights=list(GLOBAL_TYPE_WEIGHTS.values())
    )[0]
    name = f"{place} {TYPE_SUFFIX[facility_type]}"
    local_template = (country.local_names or {}).get(facility_type)
    local_name = local_template.format(place=place) if local_template else None
    status, opening_year, closing_year = _lifecycle(rng)
    latitude, longitude = _coords(rng, country.bounds)
    operator = (
        f"Municipality of {place}"
        if rng.random() < 0.7
        else f"{_company(fakers['en_US'])} Environmental"
    )
    return Facility(
        name=name,
        local_name=local_name,
        country=country.code,
        latitude=latitude,
        longitude=longitude,
        facility_type=facility_type,
        facility_status=status,
        waste_depth=_waste_depth(rng, facility_type),
        opening_year=opening_year,
        closing_year=closing_year,
        measurements=_measurements(
            rng, facility_type, status, opening_year, closing_year
        ),
        has_cover=(
            rng.random() < COVER_PROBABILITY[facility_type]
            if facility_type in LANDFILL_TYPES
            else None
        ),
        operator=operator,
        owner=f"Municipality of {place}",
    )


def _reporting_sources(facility: Facility, rng: random.Random) -> list[str]:
    """Which sources report this facility, in priority order."""
    if facility.country == "USA":
        sources = []
        if rng.random() < 0.9:
            sources.append("ghgrp")
        if facility.facility_type == "Sanitary Landfill" and rng.random() < 0.45:
            sources.append("lmop")
        if rng.random() < 0.3:
            sources.append("osm")
        return sources or ["ghgrp"]
    sources = []
    if rng.random() < 0.6:
        sources.append("waste_atlas")
    if rng.random() < 0.65:
        sources.append("osm")
    return sources or ["waste_atlas"]


def _fuzzy_variant(name: str, rng: random.Random) -> str:
    """A name a different source might plausibly use for the same facility."""
    rewrites = [
        (" Sanitary Landfill", " SLF"),
        (" Regional Landfill", " Landfill"),
        (" County ", " Co. "),
        (" Landfill", " LF"),
        (" Dumpsite", " Dump"),
        (" Waste-to-Energy Plant", " WtE"),
        (" Transfer Station", " TS"),
    ]
    applicable = [(old, new) for old, new in rewrites if old in name]
    if applicable:
        old, new = rng.choice(applicable)
        return name.replace(old, new, 1)
    return f"{name} (Municipal)"


def _report(
    facility: Facility,
    source: str,
    *,
    name: str,
    rng: random.Random,
) -> dict[str, Any]:
    """What ``source`` says about ``facility``: a subset, with small disagreements."""
    coverage = COVERAGE[source]

    def covered(attribute: str) -> bool:
        return rng.random() < coverage[attribute]

    record: dict[str, Any] = {"source": source, "name": name}
    if source == "waste_atlas" and name == facility.local_name:
        record["name_translated"] = facility.name
    record["country"] = facility.country
    if covered("coords"):
        record["latitude"] = _jitter(rng, facility.latitude)
        record["longitude"] = _jitter(rng, facility.longitude)
        if covered("is_location_exact"):
            record["is_location_exact"] = (
                rng.random() < EXACT_LOCATION_PROBABILITY[source]
            )
    if covered("operator"):
        record["operator"] = (
            facility.operator.upper() if source == "ghgrp" else facility.operator
        )
    if covered("owner"):
        record["owner"] = facility.owner
    if covered("facility_type"):
        # OSM tags are coarse: everything landfill-like is a "landfill".
        record["facility_type"] = (
            "Sanitary Landfill"
            if source == "osm" and facility.facility_type in LANDFILL_TYPES
            else facility.facility_type
        )
    if covered("facility_status"):
        record["facility_status"] = facility.facility_status
    if facility.waste_depth is not None and covered("waste_depth"):
        record["waste_depth"] = facility.waste_depth
    if covered("year"):
        record["year"] = rng.randint(*DATA_YEARS[source])
        if covered("is_year_exact"):
            record["is_year_exact"] = rng.random() < EXACT_YEAR_PROBABILITY[source]
    if covered("opening_year"):
        # Sources disagree on opening year now and then.
        drift = rng.choice([0, 0, 0, -1, 1])
        record["opening_year"] = facility.opening_year + drift
    if facility.closing_year is not None and covered("closing_year"):
        record["closing_year"] = facility.closing_year
    if facility.facility_type in LANDFILL_TYPES and covered(
        "has_landfill_gas_collection"
    ):
        efficiency = facility.measurements["gccs_collection_efficiency"]
        record["has_landfill_gas_collection"] = efficiency is not None
    if facility.has_cover is not None and covered("has_cover"):
        record["has_cover"] = facility.has_cover
    for field, value in facility.measurements.items():
        if value is not None and covered(field):
            # Sources estimate these independently, so they rarely agree.
            estimate = value * rng.uniform(0.85, 1.15)
            if field == "gccs_collection_efficiency":
                record[field] = round(min(estimate, 1.0), 2)
            elif field == "ch4_emissions_metric_tonnes":
                record[field] = round(estimate, 1)
            else:
                record[field] = round(estimate)
    return record


def _source_names(
    facility: Facility, sources: list[str], posting: str, rng: random.Random
) -> list[str]:
    """The name each source reports, depending on how the facility is posted."""
    base = facility.local_name or facility.name
    if posting == "exact":
        # Same name up to case: GHGRP publishes names in upper case.
        return [base.upper() if source == "ghgrp" else base for source in sources]
    names = []
    for index, source in enumerate(sources):
        if source == "ghgrp":
            names.append(facility.name.upper())
        elif posting == "fuzzy" and index > 0:
            # A local-language name vs its English form is the common fuzzy case.
            names.append(
                facility.name
                if facility.local_name is not None
                else _fuzzy_variant(facility.name, rng)
            )
        else:
            names.append(base)
    return names


def build_facility_payloads(
    count: int,
    *,
    rng: random.Random,
    fakers: dict[str, Faker],
) -> Iterator[tuple[str, list[dict[str, Any]]]]:
    """Yield ``(posting, payloads)`` for ``count`` fake facilities.

    Each payload is a Resource-Input POST body without source records attached.
    """
    for _ in range(count):
        facility = (
            _us_facility(fakers, rng)
            if rng.random() < 0.4
            else _global_facility(fakers, rng)
        )
        sources = _reporting_sources(facility, rng)
        posting = (
            rng.choices(list(POSTING_WEIGHTS), weights=list(POSTING_WEIGHTS.values()))[
                0
            ]
            if len(sources) > 1
            else "single"
        )
        names = _source_names(facility, sources, posting, rng)
        records = [
            _report(facility, source, name=name, rng=rng)
            for source, name in zip(sources, names)
        ]
        if posting in {"exact", "fuzzy"}:
            payloads = [_resource([record]) for record in records]
        else:
            payloads = [_resource(records)]
        yield posting, payloads


def _resource(source_data: list[dict[str, Any]]) -> dict[str, Any]:
    # POST body is Resource-Input (OpenAPI), which requires id.
    return {"id": 0, "source_data": source_data, "constituents": []}


def _attach_source_record(
    *,
    payload: dict[str, Any],
    run_id: str,
    record_prefix: str,
    source_payload_factory: Callable[[dict[str, Any], int], dict[str, Any]],
) -> dict[str, Any]:
    source_data = payload.get("source_data")
    if not isinstance(source_data, list):
        return payload

    for source_index, source in enumerate(source_data, start=1):
        if not isinstance(source, dict):
            continue
        if "source_record" in source:
            raise ValueError(
                "Seed payload sources must not already include source_record"
            )
        original_source = dict(source)
        source["source_record"] = {
            "record_id": f"{record_prefix}:{source_index}",
            "run_id": run_id,
            "observed_at": datetime.now(UTC).isoformat(),
            "producer": _producer(),
            "payload": source_payload_factory(original_source, source_index),
        }
    return payload


def _iter_faker_payloads(
    *,
    facility_count: int,
    rng: random.Random,
    fakers: dict[str, Faker],
    random_seed: int | None,
    run_id: str,
) -> Iterator[dict[str, Any]]:
    logger.info("Generating %d fake waste facilities", facility_count)
    postings: Counter[str] = Counter()
    index = 0
    for facility_index, (posting, payloads) in enumerate(
        build_facility_payloads(facility_count, rng=rng, fakers=fakers), start=1
    ):
        postings[posting] += 1
        for payload in payloads:
            index += 1
            yield _attach_source_record(
                payload=payload,
                run_id=run_id,
                record_prefix=f"faker:{index}",
                source_payload_factory=lambda original_source, _source_index, *, _facility_index=facility_index, _posting=posting: {
                    "kind": "seed_faker",
                    "source": original_source,
                    "random_seed": random_seed,
                    "facility_index": _facility_index,
                    "posting": _posting,
                },
            )
    logger.info(
        "Generated %d resources for %d facilities (postings: %s)",
        index,
        facility_count,
        dict(postings),
    )


def _iter_static_payloads(
    static_payload_dir: str, run_id: str
) -> Iterator[dict[str, Any]]:
    """
    Load JSON payloads from a directory.
    Each file may be either:
      - a single payload object, or
      - a list of payload objects.
    Files are consumed in sorted(path) order for reproducibility.
    """
    logger.info("Seeding Static Payloads")
    base = Path(static_payload_dir)
    if not base.exists():
        logger.warning("STATIC_PAYLOAD_DIR does not exist: %s", static_payload_dir)
        return
    if not base.is_dir():
        logger.warning("STATIC_PAYLOAD_DIR is not a directory: %s", static_payload_dir)
        return

    paths = sorted(p for p in base.glob("*.json") if p.is_file())
    if not paths:
        logger.info("No static payload files found in %s", static_payload_dir)
        return

    logger.info(
        "Loading %d static payload file(s) from %s", len(paths), static_payload_dir
    )
    for path in paths:
        logger.debug("Attempting to seed from file: %s", path)
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            logger.exception("Failed reading static payload file: %s", path)
            continue

        if isinstance(raw, list):
            for item_index, item in enumerate(raw, start=1):
                if isinstance(item, dict):
                    yield _attach_source_record(
                        payload=item,
                        run_id=run_id,
                        record_prefix=f"static:{path.name}:{item_index}",
                        source_payload_factory=lambda original_source, source_index, *, _path=path, _item_index=item_index: {
                            "kind": "seed_static",
                            "source": original_source,
                            "path": str(_path),
                            "item_index": _item_index,
                            "source_index": source_index,
                        },
                    )
                else:
                    logger.warning(
                        "Skipping non-object item in %s: %r", path, type(item).__name__
                    )
        elif isinstance(raw, dict):
            yield _attach_source_record(
                payload=raw,
                run_id=run_id,
                record_prefix=f"static:{path.name}:1",
                source_payload_factory=lambda original_source, source_index, *, _path=path: {
                    "kind": "seed_static",
                    "source": original_source,
                    "path": str(_path),
                    "item_index": 1,
                    "source_index": source_index,
                },
            )
        else:
            logger.warning(
                "Skipping %s: expected object or list, got %r", path, type(raw).__name__
            )


def _fakers(random_seed: int | None) -> dict[str, Faker]:
    locales = sorted({"en_US", *(c.faker_locale for c in GLOBAL_COUNTRIES)})
    fakers = {locale: Faker(locale) for locale in locales}
    for offset, locale in enumerate(locales):
        if random_seed is not None:
            fakers[locale].seed_instance(random_seed + offset)
    return fakers


def iter_payloads(
    static_payload_dir: str | None,
    facility_count: int | None,
    random_seed: int | None,
) -> Iterable[dict[str, Any]]:
    rng = random.Random(random_seed)
    run_id = str(uuid4())

    if static_payload_dir is not None:
        yield from _iter_static_payloads(static_payload_dir, run_id)

    if facility_count is not None and facility_count > 0:
        yield from _iter_faker_payloads(
            facility_count=facility_count,
            rng=rng,
            fakers=_fakers(random_seed),
            random_seed=random_seed,
            run_id=run_id,
        )
