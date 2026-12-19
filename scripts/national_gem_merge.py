"""Match national oil & gas field datasets to GEM fields, and merge them.

Supported datasets: Alberta (alb), British Columbia (bc) and Norway (nor).

The script reads everything through the Stitch API and writes a CSV listing
every record of the chosen datasets and what happens to it. Then:

  (no flag)  Dry run. Writes the CSV and changes nothing in Stitch.
  --queue    Also queues every "merge" pair for review in the app.
  --merge    Merges every "merge" pair without review, and queues every
             "review" pair for a person to decide.

Every mode is safe to re-run: nothing is queued twice, and a pair denied in
the app, alone or in a group, is never merged.

Run instructions
----------------
1. Choose the API. --api-url defaults to the local stack, where login is
   usually off. For a deployed environment, pass its address ending in
   /api/v1 and put an access token in STITCH_API_TOKEN. Merges and queued
   candidates are recorded under the token's account.
2. Check the token's permissions:

     curl -s -H "Authorization: Bearer $STITCH_API_TOKEN" <api-url>/auth/me

   They must include resource:read, merge-candidate:read,
   merge-candidate:create, merge-candidate:review (for --merge), and
   source:read:<dataset> for EVERY dataset (alb, bc, ccr, gem, llm, nor, rmi,
   wm). The API hides datasets a token isn't licensed for, so without e.g.
   source:read:wm a merge could put two WoodMac records in one resource.
3. Dry run, then read the summary and the CSV, especially the "review" rows
   and the "merge" rows with the largest distances:

     python scripts/national_gem_merge.py --sources alb bc --api-url <api-url>

4. Optionally (recommended the first time), add --queue, then approve or
   deny the candidates on the app's merge review page.
5. Add --merge. This also approves pending candidates nobody has reviewed
   yet, so finish reviewing first. Failed pairs are listed and the script
   exits with status 1.
6. Repeat for each dataset, one run at a time: --sources alb bc, then
   --sources nor. Each run re-reads the data, so it sees earlier merges.

If the script can't read every record it needs, it stops before changing
anything. No rebuild is needed afterwards: every change goes through the
API. The CSV goes to <sources>_gem_matches.csv (or --out), one row per
record. It is a working file: don't commit it.

Rules
-----
Names are normalized per dataset:

  alb, bc, nor   lowercase, trim, collapse inner whitespace.
  gem            the same, then drop the trailing "(Province, Country)" and
                 the trailing "Oil and Gas Field" / "Oil Field" / "Gas Field".
                 GEM records that are not fields (operator "Assets",
                 Saskatchewan "Pools") are never matched.

A record is paired with a GEM field when:

  1. exactly one GEM field in the same area has the same normalized name
     (the same province for alb and bc; anywhere in Norway for nor),
  2. both records have coordinates and are at most --max-miles apart, and
  3. no other GEM field in that area is closer to the record.

Pairs that meet all three are "merge" pairs. Pairs that fail 2 or 3 are
"review" pairs, as are pairs whose GEM field is claimed by more than one
record, pairs already in a pending candidate with other resources, and pairs
whose merge would put two records from one dataset in one resource.
Everything else is skipped, with the reason in the CSV.
"""

from __future__ import annotations

import argparse
import csv
import itertools
import json
import math
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

DEFAULT_API_URL = "http://localhost:8000/api/v1"
DEFAULT_MAX_MILES = 5.0
PAGE_SIZE = 200  # the API's maximum
EARTH_RADIUS_MILES = 3958.8


@dataclass(frozen=True)
class Dataset:
    country: str  # as the API stores it, e.g. "CAN"
    province: str | None  # GEM fields must be in this province; None: anywhere
    area: str  # where its GEM fields are looked for, for messages


NATIONAL_DATASETS = {
    "alb": Dataset("CAN", "Alberta", "Alberta"),
    "bc": Dataset("CAN", "British Columbia", "British Columbia"),
    "nor": Dataset("NOR", None, "Norway"),
}

MERGE, REVIEW, SKIP = "merge", "review", "skip"  # what happens to a record

_GEM_LOCATION_SUFFIX = re.compile(r"\s*\([^()]*\)$")
_GEM_FIELD_SUFFIX = re.compile(r"\s+(?:oil and gas|oil|gas) field$")
_WHITESPACE = re.compile(r"\s+")


# --- name normalization -----------------------------------------------------


def normalize_national_name(name: str) -> str:
    return _WHITESPACE.sub(" ", name).strip().lower()


def normalize_gem_field_name(name: str) -> str | None:
    """The GEM name without its location and field type, or ``None`` when the
    record is not a field (e.g. "... Oil and Gas Asset (Alberta, Canada)")."""
    base = normalize_national_name(name)
    base = _GEM_LOCATION_SUFFIX.sub("", base).strip()
    stripped = _GEM_FIELD_SUFFIX.sub("", base).strip()
    return None if stripped == base or not stripped else stripped


# --- reading from the API ---------------------------------------------------


@dataclass(frozen=True)
class SourceRecord:
    source_id: int
    source: str
    resource_id: int
    name: str
    country: str | None
    state_province: str | None
    latitude: float | None
    longitude: float | None


class StitchApi:
    def __init__(self, base_url: str, token: str | None) -> None:
        self.base_url = base_url.rstrip("/")
        self.headers = {"Accept": "application/json"}
        if token:
            self.headers["Authorization"] = f"Bearer {token}"

    def get(self, path: str, params: dict | None = None) -> dict:
        url = f"{self.base_url}{path}"
        if params:
            url += "?" + urllib.parse.urlencode(params, doseq=True)
        return self._send(urllib.request.Request(url, headers=self.headers))

    def post(self, path: str, payload: dict) -> dict:
        headers = {**self.headers, "Content-Type": "application/json"}
        data = json.dumps(payload).encode()
        url = f"{self.base_url}{path}"
        return self._send(urllib.request.Request(url, data, headers, method="POST"))

    def _send(self, request: urllib.request.Request) -> dict:
        """Send ``request``. Any failure, HTTP or network, is a RuntimeError."""
        what = f"{request.get_method()} {request.full_url}"
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return json.load(response)
        except urllib.error.HTTPError as exc:
            body = exc.read().decode(errors="replace")[:500]
            raise RuntimeError(f"{what} failed: {exc.code} {body}") from exc
        except OSError as exc:  # unreachable host, timeout, dropped connection
            raise RuntimeError(f"{what} failed: {exc}") from exc

    def get_all_pages(self, path: str, params: dict) -> list[dict]:
        items: list[dict] = []
        page = 1
        while True:
            data = self.get(path, {**params, "page": page, "page_size": PAGE_SIZE})
            items.extend(data["items"])
            if page >= data["total_pages"]:
                return items
            page += 1


def load_source_records(api: StitchApi, countries: set[str]) -> list[SourceRecord]:
    """Every active source record, of any dataset, on a resource in
    ``countries``. All datasets are kept so a merge can be checked for two
    records from the same dataset ending up in one resource."""
    resource_ids: set[int] = set()
    for country in sorted(countries):
        resources = api.get_all_pages("/oil-gas-fields/", {"country": country})
        resource_ids.update(r["id"] for r in resources)
    print(f"Reading sources of {len(resource_ids)} resources...")

    def detail(resource_id: int) -> dict:
        return api.get(f"/oil-gas-fields/{resource_id}/detail")

    with ThreadPoolExecutor(max_workers=8) as pool:
        details = list(pool.map(detail, sorted(resource_ids)))

    records: list[SourceRecord] = []
    for resource in details:
        for src in resource["source_data"]:
            records.append(
                SourceRecord(
                    source_id=src["id"],
                    source=src["source"],
                    resource_id=resource["id"],
                    name=src.get("name") or "",
                    country=src.get("country"),
                    state_province=src.get("state_province"),
                    latitude=src.get("latitude"),
                    longitude=src.get("longitude"),
                )
            )
    return records


def check_coverage(api: StitchApi, records: list[SourceRecord], sources: list[str]):
    """Fail unless every record of ``sources``, and every GEM record in their
    countries, was read. Resources are found by their listed country, which a
    higher-priority dataset can override, so a record can be missed; a missed
    GEM field could make another's name look unique."""
    countries = {(s, NATIONAL_DATASETS[s].country) for s in sources}
    for source, country in countries | {("gem", c) for _, c in countries}:
        params = {"source": source, "country": country, "page_size": 1}
        total = api.get("/oil-gas-field-sources/", params)["total_count"]
        found = sum(r.source == source and r.country == country for r in records)
        if found != total:
            raise RuntimeError(
                f"read {found} of {total} {source} records in {country}: the rest "
                "are on resources listed under another country"
            )


@dataclass(frozen=True)
class Candidate:
    id: int
    status: str
    resource_ids: tuple[int, ...]


def load_merge_candidates(api: StitchApi) -> dict[frozenset[int], Candidate]:
    """The candidate that governs each pair of current resources.

    Every candidate holding both resources counts, not only one of exactly
    that pair: like the API's own linker, a denied group denies every pair in
    it. A later merge repoints resources but leaves a denied candidate's ids
    as they were (only pending ones are rerouted), so denied ids are resolved
    to the resources they now belong to. A denial wins over a pending
    candidate, and a pending pair over a larger pending group.
    """
    items = api.get_all_pages(CANDIDATES_PATH, {})
    candidates = [
        Candidate(c["id"], c["status"], tuple(c["resource_ids"])) for c in items
    ]
    denied = {i for c in candidates if c.status == "DENIED" for i in c.resource_ids}
    current = {i: api.get(f"/oil-gas-fields/{i}/detail")["id"] for i in denied}
    governing: dict[frozenset[int], Candidate] = {}
    for c in sorted(candidates, key=lambda c: (c.status, len(c.resource_ids))):
        if c.status == "DENIED":
            ids = {current[i] for i in c.resource_ids}
        elif c.status == "PENDING":
            ids = set(c.resource_ids)
        else:
            continue  # approved: its resources are merged already
        for pair in itertools.combinations(sorted(ids), 2):
            governing.setdefault(frozenset(pair), c)
    return governing


# --- matching ---------------------------------------------------------------


def miles_between(a: SourceRecord, b: SourceRecord) -> float | None:
    if None in (a.latitude, a.longitude, b.latitude, b.longitude):
        return None
    lat1, lon1, lat2, lon2 = map(
        math.radians, (a.latitude, a.longitude, b.latitude, b.longitude)
    )
    h = (
        math.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    )
    return 2 * EARTH_RADIUS_MILES * math.asin(math.sqrt(h))


@dataclass
class Row:
    decision: str
    reason: str
    national: SourceRecord
    gem: SourceRecord | None = None
    distance_miles: float | None = None
    nearest_other_gem: SourceRecord | None = None
    nearest_other_gem_miles: float | None = None
    existing_candidate: Candidate | None = None


def gem_fields_in(
    dataset: Dataset, gem_fields: list[tuple[SourceRecord, str]]
) -> list[tuple[SourceRecord, str]]:
    """The GEM fields in ``dataset``'s area, with their normalized names."""
    return [
        (gem, name)
        for gem, name in gem_fields
        if gem.country == dataset.country
        and (dataset.province is None or gem.state_province == dataset.province)
    ]


def match(
    records: list[SourceRecord],
    sources: list[str],
    candidates: dict[frozenset[int], Candidate],
    max_miles: float,
) -> list[Row]:
    national = [r for r in records if r.source in sources and r.name]
    gem_fields = [
        (record, normalized)
        for record in records
        if record.source == "gem"
        and (normalized := normalize_gem_field_name(record.name)) is not None
    ]
    gem_fields_by_source = {
        source: gem_fields_in(NATIONAL_DATASETS[source], gem_fields)
        for source in sources
    }
    datasets_by_resource: dict[int, Counter[str]] = {}
    for record in records:
        datasets_by_resource.setdefault(record.resource_id, Counter())[
            record.source
        ] += 1

    rows: list[Row] = []
    for record in national:
        area = NATIONAL_DATASETS[record.source].area
        in_area = gem_fields_by_source[record.source]
        name = normalize_national_name(record.name)
        hits = [gem for gem, gem_name in in_area if gem_name == name]
        if not hits:
            rows.append(Row(SKIP, f"no GEM field named this in {area}", record))
            continue
        if len(hits) > 1:
            rows.append(Row(SKIP, f"{len(hits)} GEM fields share this name", record))
            continue
        gem = hits[0]
        row = Row(REVIEW, "", record, gem, miles_between(record, gem))
        others = [
            (d, other)
            for other, _ in in_area
            if other.source_id != gem.source_id
            and (d := miles_between(record, other)) is not None
        ]
        if others:
            row.nearest_other_gem_miles, row.nearest_other_gem = min(
                others, key=lambda pair: pair[0]
            )
        rows.append(row)

    # Decide each name match, most conclusive reasons first.
    claims = Counter(row.gem.source_id for row in rows if row.gem is not None)
    for row in rows:
        if row.gem is None:
            continue
        pair = frozenset({row.national.resource_id, row.gem.resource_id})
        row.existing_candidate = candidates.get(pair)
        candidate = row.existing_candidate
        if row.national.resource_id == row.gem.resource_id:
            row.decision, row.reason = SKIP, "already merged"
        elif candidate and candidate.status == "DENIED":
            row.decision, row.reason = (
                SKIP,
                f"merge candidate #{candidate.id} was denied",
            )
        elif candidate and len(candidate.resource_ids) > 2:
            row.reason = "in a pending merge candidate with other resources"
        elif duplicated := _duplicated_datasets(
            datasets_by_resource[row.national.resource_id]
            + datasets_by_resource[row.gem.resource_id]
        ):
            row.reason = f"merging would put two {duplicated} records in one resource"
        elif claims[row.gem.source_id] > 1:
            row.reason = "GEM field matches more than one record"
        elif row.distance_miles is None:
            row.reason = "missing coordinates"
        elif row.distance_miles > max_miles:
            row.reason = f"more than {max_miles:g} miles apart"
        elif (
            row.nearest_other_gem_miles is not None
            and row.nearest_other_gem_miles < row.distance_miles
        ):
            row.reason = "another GEM field is closer"
        else:
            row.decision, row.reason = MERGE, f"within {max_miles:g} miles"
    return rows


def _duplicated_datasets(combined: Counter[str]) -> str:
    """The datasets with more than one record in ``combined``, e.g. "gem"."""
    return ", ".join(sorted(source for source, n in combined.items() if n > 1))


# --- queuing and merging -----------------------------------------------------

CANDIDATES_PATH = "/oil-gas-fields/merge-candidates"


def _pair(row: Row) -> list[int]:
    """The pair's resource ids, national first: the review queue names a
    candidate after its first resource, and the merged resource takes the
    national name too (alb, bc and nor rank above gem in the default source
    order)."""
    assert row.gem is not None
    return [row.national.resource_id, row.gem.resource_id]


def _queue(api: StitchApi, row: Row) -> int:
    """The pair's pending candidate id, queuing the pair if it has none."""
    if row.existing_candidate is not None:
        return row.existing_candidate.id
    return api.post(CANDIDATES_PATH, {"resource_ids": _pair(row)})["id"]


def _merge(api: StitchApi, row: Row) -> None:
    candidate_id = _queue(api, row)
    note = (
        "Merged without review by scripts/national_gem_merge.py: same name, "
        f"{row.distance_miles:.2f} miles apart, no other GEM field closer."
    )
    api.post(f"{CANDIDATES_PATH}/{candidate_id}/approve", {"review_notes": note})


def apply(api: StitchApi, rows: list[Row], merge: bool) -> int:
    """Queue (or, with ``merge``, merge) the pairs. Returns how many failed.

    Without ``merge``: queue every "merge" pair that isn't queued yet.
    With ``merge``: queue every "review" pair that isn't queued yet, then
    merge every "merge" pair. A failed pair is reported and the rest carry on.
    """
    # With merge, review pairs are queued first: a merge repoints its
    # resources, and the API reroutes pending candidates onto the result but
    # can't queue new ones for resources that are already merged away.
    to_queue = REVIEW if merge else MERGE
    jobs = [
        (row, "queue", _queue)
        for row in rows
        if row.decision == to_queue and row.existing_candidate is None
    ]
    if merge:
        jobs += [(row, "merge", _merge) for row in rows if row.decision == MERGE]

    done: Counter[str] = Counter()
    failures: list[str] = []
    for row, action, run in jobs:
        try:
            run(api, row)
            done[action] += 1
        except RuntimeError as exc:
            failures.append(f"{action} {row.national.name} {_pair(row)}: {exc}")
    merged, queued = done["merge"], done["queue"]
    print(f"Merged {merged} pairs and queued {queued} for review.")
    for failure in failures:
        print(f"  FAILED: {failure}", file=sys.stderr)
    return len(failures)


# --- output -----------------------------------------------------------------

DECISION_ORDER = {MERGE: 0, REVIEW: 1, SKIP: 2}


def _miles(value: float | None) -> str:
    return "" if value is None else f"{value:.2f}"


def _csv_row(r: Row) -> dict[str, object]:
    candidate, gem, near = r.existing_candidate, r.gem, r.nearest_other_gem
    return {
        "decision": r.decision,
        "reason": r.reason,
        "existing_candidate": f"{candidate.status} #{candidate.id}"
        if candidate
        else "",
        "distance_miles": _miles(r.distance_miles),
        "nearest_other_gem_miles": _miles(r.nearest_other_gem_miles),
        "nearest_other_gem_name": near.name if near else "",
        "source": r.national.source,
        "name": r.national.name,
        "normalized_name": normalize_national_name(r.national.name),
        "source_id": r.national.source_id,
        "resource_id": r.national.resource_id,
        "gem_name": gem.name if gem else "",
        "gem_normalized_name": normalize_gem_field_name(gem.name) if gem else "",
        "gem_source_id": gem.source_id if gem else "",
        "gem_resource_id": gem.resource_id if gem else "",
    }


def write_csv(rows: list[Row], path: str) -> None:
    def order(r: Row) -> tuple:
        distance = r.distance_miles if r.distance_miles is not None else math.inf
        return (DECISION_ORDER[r.decision], r.reason, distance, r.national.name)

    lines = [_csv_row(r) for r in sorted(rows, key=order)]
    with open(path, "w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(lines[0]) if lines else [])
        writer.writeheader()
        writer.writerows(lines)


def _is_pending(candidate: Candidate | None) -> bool:
    return candidate is not None and candidate.status == "PENDING"


def print_summary(rows: list[Row]) -> None:
    counts = Counter((r.decision, r.reason) for r in rows)
    for decision in (MERGE, REVIEW, SKIP):
        total = sum(n for (d, _), n in counts.items() if d == decision)
        pending = sum(
            r.decision == decision and _is_pending(r.existing_candidate) for r in rows
        )
        queued_note = f" ({pending} already queued)" if pending else ""
        print(f"{decision}: {total}{queued_note}")
        for (d, reason), n in sorted(counts.items(), key=lambda kv: -kv[1]):
            if d == decision:
                print(f"  {n:5d}  {reason}")


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--api-url",
        default=DEFAULT_API_URL,
        help=f"the API's v1 address (default: {DEFAULT_API_URL})",
    )
    parser.add_argument(
        "--max-miles",
        type=float,
        default=DEFAULT_MAX_MILES,
        help=f"furthest apart a pair can be to merge (default: {DEFAULT_MAX_MILES:g})",
    )
    parser.add_argument(
        "--sources",
        nargs="+",
        required=True,
        choices=sorted(NATIONAL_DATASETS),
        help="the national datasets to match to GEM",
    )
    parser.add_argument("--out", help="CSV path (default: <sources>_gem_matches.csv)")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--queue",
        action="store_true",
        help='queue every "merge" pair as a merge candidate for review',
    )
    mode.add_argument(
        "--merge",
        action="store_true",
        help='merge every "merge" pair without review; queue the "review" pairs',
    )
    args = parser.parse_args()

    if not (math.isfinite(args.max_miles) and args.max_miles >= 0):
        parser.error("--max-miles must be a finite number, 0 or more")
    sources = sorted(set(args.sources))
    out = args.out or f"{'_'.join(sources)}_gem_matches.csv"

    api = StitchApi(args.api_url, os.environ.get("STITCH_API_TOKEN"))
    countries = {NATIONAL_DATASETS[source].country for source in sources}
    try:
        records = load_source_records(api, countries)
        check_coverage(api, records, sources)
        candidates = load_merge_candidates(api)
    except RuntimeError as exc:
        print(f"error: {exc}. Nothing was changed.", file=sys.stderr)
        return 2
    rows = match(records, sources, candidates, args.max_miles)
    write_csv(rows, out)
    print_summary(rows)
    if not (args.queue or args.merge):
        print(f"Wrote {len(rows)} rows to {out} (dry run: nothing was changed)")
        return 0
    print(f"Wrote {len(rows)} rows to {out}")
    return 1 if apply(api, rows, merge=args.merge) else 0


if __name__ == "__main__":
    sys.exit(main())
