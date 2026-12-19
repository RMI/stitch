"""Match national oil & gas field datasets to GEM fields, and merge them.

Supported datasets: Alberta (alb), British Columbia (bc) and Norway (nor).

The script reads everything through the Stitch API and writes a CSV listing
every record of the chosen datasets and what happens to it. Then:

  (no flag)  Dry run. Writes the CSV and changes nothing in Stitch.
  --queue    Also queues every "merge" pair for review in the app.
  --merge    Merges every "merge" pair without review, and queues every
             "review" pair for a person to decide.

Every mode is safe to re-run: a pair is never queued twice, merged pairs
show as "already merged", and denied pairs are never merged.

Run instructions
----------------
1. Choose the API. --api-url defaults to the local stack, where login is
   usually off. For a deployed environment, pass its API address ending in
   /api/v1 and put an access token in STITCH_API_TOKEN. Merges and queued
   candidates are recorded under the token's account.

2. Check the token's permissions:

     curl -s -H "Authorization: Bearer $STITCH_API_TOKEN" <api-url>/auth/me

   They must include resource:read, merge-candidate:read,
   merge-candidate:create, merge-candidate:review (for --merge), and
   source:read:<dataset> for EVERY dataset (alb, bc, ccr, gem, llm, nor, rmi,
   wm). The API hides datasets a token isn't licensed for, so without e.g.
   source:read:wm the script can't see existing WoodMac records, and a merge
   could put two of them in one resource.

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

No rebuild is needed afterwards: every change goes through the API. The CSV
goes to <sources>_gem_matches.csv (or --out), one row per record, sorted
merge, review, skip. It is a working file: don't commit it.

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
     (the same province for alb and bc; anywhere in Norway for nor, whose
     records have no province),
  2. both records have coordinates and are at most --max-miles apart, and
  3. no other GEM field in that area is closer to the record.

Pairs that meet all three are "merge" pairs. Pairs that fail 2 or 3 are
"review" pairs, as are pairs whose GEM field is claimed by more than one
record, and pairs whose merge would put two records from the same dataset in
one resource. Everything else is skipped, with the reason in the CSV.
"""

from __future__ import annotations

import argparse
import csv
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

MERGE = "merge"
REVIEW = "review"
SKIP = "skip"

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
    if stripped == base or not stripped:
        return None
    return stripped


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
        request = urllib.request.Request(url, headers=self.headers)
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return json.load(response)
        except urllib.error.HTTPError as exc:
            body = exc.read().decode(errors="replace")[:500]
            raise RuntimeError(f"GET {url} failed: {exc.code} {body}") from exc

    def post(self, path: str, payload: dict) -> dict:
        url = f"{self.base_url}{path}"
        request = urllib.request.Request(
            url,
            data=json.dumps(payload).encode(),
            headers={**self.headers, "Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return json.load(response)
        except urllib.error.HTTPError as exc:
            body = exc.read().decode(errors="replace")[:500]
            raise RuntimeError(f"POST {url} failed: {exc.code} {body}") from exc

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


@dataclass(frozen=True)
class Candidate:
    id: int
    status: str


def load_merge_candidates(api: StitchApi) -> dict[frozenset[int], Candidate]:
    """Every existing merge candidate, keyed by its resource ids."""
    items = api.get_all_pages("/oil-gas-fields/merge-candidates", {})
    return {
        frozenset(c["resource_ids"]): Candidate(c["id"], c["status"]) for c in items
    }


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
        status = row.existing_candidate.status if row.existing_candidate else None
        if row.national.resource_id == row.gem.resource_id:
            row.decision, row.reason = SKIP, "already merged"
        elif status is not None and status != "PENDING":
            row.decision, row.reason = SKIP, f"merge candidate was {status.lower()}"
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
    With ``merge``: merge every "merge" pair, and queue every "review" pair
    that isn't queued yet. A failed pair is reported and the rest carry on.
    """
    if merge:
        jobs = [(row, "merge", _merge) for row in rows if row.decision == MERGE]
        jobs += [
            (row, "queue", _queue)
            for row in rows
            if row.decision == REVIEW and row.existing_candidate is None
        ]
    else:
        jobs = [
            (row, "queue", _queue)
            for row in rows
            if row.decision == MERGE and row.existing_candidate is None
        ]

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
CSV_COLUMNS = [
    "decision",
    "reason",
    "existing_candidate",
    "distance_miles",
    "nearest_other_gem_miles",
    "nearest_other_gem_name",
    "source",
    "name",
    "normalized_name",
    "source_id",
    "resource_id",
    "gem_name",
    "gem_normalized_name",
    "gem_source_id",
    "gem_resource_id",
]


def _miles(value: float | None) -> str:
    return "" if value is None else f"{value:.2f}"


def write_csv(rows: list[Row], path: str) -> None:
    rows = sorted(
        rows,
        key=lambda r: (
            DECISION_ORDER[r.decision],
            r.reason,
            r.distance_miles if r.distance_miles is not None else math.inf,
            r.national.name,
        ),
    )
    with open(path, "w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(CSV_COLUMNS)
        for r in rows:
            writer.writerow(
                [
                    r.decision,
                    r.reason,
                    (
                        f"{r.existing_candidate.status} #{r.existing_candidate.id}"
                        if r.existing_candidate
                        else ""
                    ),
                    _miles(r.distance_miles),
                    _miles(r.nearest_other_gem_miles),
                    r.nearest_other_gem.name if r.nearest_other_gem else "",
                    r.national.source,
                    r.national.name,
                    normalize_national_name(r.national.name),
                    r.national.source_id,
                    r.national.resource_id,
                    r.gem.name if r.gem else "",
                    normalize_gem_field_name(r.gem.name) if r.gem else "",
                    r.gem.source_id if r.gem else "",
                    r.gem.resource_id if r.gem else "",
                ]
            )


def print_summary(rows: list[Row]) -> None:
    counts = Counter((r.decision, r.reason) for r in rows)
    for decision in (MERGE, REVIEW, SKIP):
        total = sum(n for (d, _), n in counts.items() if d == decision)
        pending = sum(
            1 for r in rows if r.decision == decision and r.existing_candidate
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

    sources = sorted(set(args.sources))
    out = args.out or f"{'_'.join(sources)}_gem_matches.csv"

    api = StitchApi(args.api_url, os.environ.get("STITCH_API_TOKEN"))
    countries = {NATIONAL_DATASETS[source].country for source in sources}
    records = load_source_records(api, countries)
    candidates = load_merge_candidates(api)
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
