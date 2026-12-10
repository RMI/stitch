# Stitch for Waste: spike notes

Branch `spike/sfw-demo` replaces oil & gas (O&G) with waste facilities, to find
out which parts of Stitch belong to a sector. It is a throwaway branch and is
never merged. Tickets: SFW-69 (the swap), SFW-85 (demo data), SFW-22 (field
list).

## What works

Run locally as usual (`make frontend-dev`, `make api-dev` or `make dev-docker`).

- **List, search, filter, sort:** about 230 seeded facilities. Search covers
  name, English name, operator and owner. Filters: country, facility type,
  status, operator, owner, waste depth.
- **Detail page:** three sections (Identity and location, Operations, Waste
  and emissions), per-field source provenance, curator edits (saved as source
  `rmi`), and per-field source priority.
- **Licensed sources:** `lmop` and `waste_atlas` are restricted. Without access,
  their values are hidden and other sources' values win instead (an LMOP-only
  owner disappears; GHGRP values remain). A facility only a hidden source
  reports stays listed as a blank row (ID only), as in upstream Stitch.
- **Demo access switcher:** with `AUTH_DISABLED=true`, a "Viewing as" dropdown
  in the LOCAL banner hides LMOP, Waste Atlas or both, without Auth0. It sends
  an `X-Stitch-Demo-Hide-Sources` header that the API reads only when auth is
  disabled. The LLM service still fetches with its own credentials, so it sees
  every source.
- **Merge review:** link-all finds the exact-name clusters, including two
  deliberate false positives (same name and country, different sites).
- **LLM suggestions:** eight AI-fillable fields, tested against Azure.
- **Demo theme:** green, so the demo can't be mistaken for O&G Stitch.

Dropped: the ETL page and the user guide.

## The waste model

22 attributes from WasteMAP's `StandardizedFacilityTableSpecification.md`,
latest year only, scalars only.

| Kind | Attributes |
|---|---|
| Text | name, name_translated, country, operator, owner |
| Text, fixed values | facility_type (8 values), facility_status (Active/Inactive), waste_depth (`<=5m`/`>5m`) |
| Number | latitude, longitude; year, opening_year, closing_year |
| Non-negative number (new type) | area_square_meters, annual_incoming_waste_metric_tonnes, waste_in_place_metric_tonnes, ch4_emissions_metric_tonnes |
| 0–1 ratio (new type) | gccs_collection_efficiency |
| Yes/no (new value kind) | is_location_exact, is_year_exact, has_landfill_gas_collection, has_cover |

**Sources, in priority order:** `rmi` (curator edits; WasteMAP calls this
`manual_entry`) > `ghgrp` > `lmop`\* > `waste_atlas`\* > `osm` > `llm`.
\* = restricted.

**AI-fillable (SFW-22):** operator, owner, facility_type, facility_status,
opening_year, closing_year, has_landfill_gas_collection, has_cover.

## Where the sector lives

A sector is defined by several lists that have to agree. Some are checked
against each other automatically; the rest drift silently.

| Where | What it holds | Kept in sync by |
|---|---|---|
| `packages/stitch-ogsi/.../types.py` | source keys, fixed-value lists, new numeric types | the source of truth |
| `packages/stitch-ogsi/.../og_field.py` | the attribute model, `FacilityAttributeName` | import-time check |
| `packages/stitch-ogsi/.../model/__init__.py` | one Source/SourceView class per source, `SOURCE_PRIORITY` | nothing |
| `api/.../oil_gas_field_source_value.py` | `ATTRIBUTE_KINDS` (storage per attribute) | import-time check |
| `api/.../og_field_resource_state.py` | precomputed list table columns | schema test |
| `api/.../entities.py` | sortable fields, filters, filter options | nothing |
| `api/.../db/queries.py` | search and exact-match fields | nothing |
| `api/.../read_model/permissions.py` | public/restricted sources, permission profiles | nothing |
| `api/alembic/versions/…waste_baseline.py` | tables, attribute CHECKs, columns, indexes, priority rows | `alembic check` |
| `stitch-llm/.../suggestions.py` | AI-fillable fields, their validation | nothing |
| `stitch-frontend/src/constants/fieldMeta.js` | labels, units, sections, fixed values (again), merge order, AI fields (again) | nothing |
| `stitch-frontend/src/config/filters.js`, `listColumns.js` | filter and column choices | nothing |
| `stitch-frontend/src/constants/sourceMeta.js` | source keys (again), labels, colours | nothing |
| `deployments/seed` | generated demo data | nothing |

Adding one plain attribute (step 1b: four non-negative numbers) touched 15
files in about 220 lines, almost all of it copying the name into these lists.

## Gaps found

**Types and storage**

- **No yes/no value kind.** Added here: a `value_bool` column, `ValueKind.BOOL`
  and boolean list-table columns. The value columns are passed around by
  position in 8 places (queries, list table, detail view, field-sources
  endpoint), so a new kind costs about 80 lines across 7 API files. Postgres
  has no `max(boolean)`, so the source-list pivot casts to 0/1. SQLite-only
  tests would not have caught that.
- **Core percent type is 0–100.** `stitch.core`'s `FractionalPercentage` can't
  hold WasteMAP's 0–1 ratios, hence the new `Ratio01`. Core has no
  non-negative number type either (`NonNegativeFloat` added here).
- **Source keys are 10 characters at most** (`String(10)`, and a `VARCHAR(3)`
  enum in the old baseline). `waste_atlas` is 11, so the columns were widened
  to 32.
- **The JSON value kind is now unused.** O&G used it for owner/operator lists
  with stakes; waste's owner and operator are plain text.
- **Arrays aren't modelled:** `cover_types`, and per-project `gccs_*` values.
- **One year only:** WasteMAP is year-varying (SFW-4); the spike keeps the latest.

**Permissions**

- The list table precomputes one row per permission profile and allows
  profiles 0–3 (a CHECK constraint). That only fits exactly two restricted
  sources. A third would change the profile scheme, the CHECK and the rebuild.

**Frontend**

- **Units live in labels** ("Area (m²)"). There's no unit metadata, and
  numbers show raw (`8200000.0`, no thousands separators).
- **Fixed values are copied** from the Python types into `fieldMeta.js` by
  hand.
- **XKX shows as "XKX".** The country-name lookup has no entry for WasteMAP's
  non-ISO codes (XKX, ZNC, UNK).
- **The curator source is hard-coded** as `rmi` in `ResourceFieldCard.jsx`.
- `etlBaseUrl` / `etlUrl` config remains, unused since the ETL page was removed.

**Merge candidates**

- Link-all matches on exact name and country only, so common names give false
  positives (two in the demo data). Coordinates would separate them.

**LLM**

- The prompt didn't state allowed values, so fixed-value fields failed
  validation. Fixed here (`value_format`). The same gap existed for O&G.
- Two instructions still conflict with web search: "Use only the provided
  coalesced_resource and source_records" and "Return VALUE: null when the value
  cannot be inferred from the provided data".
- Values without a web citation are dropped even when the rationale states
  them. That's deliberate grounding, but it makes several fields come back
  empty for well-documented sites.

**Left as O&G on purpose** (to keep the diff about the sector, not names)

- Package and module names: `stitch-ogsi`, `stitch.ogsi`, `og_field*.py`,
  `oil_gas_field*.py`, `routers/oil_gas_fields.py`, test file names.
- Docs not updated: `deployments/api/API_REFERENCE.md`, `READ_MODEL.md`,
  `deployments/CI_DEPLOYMENTS.md`, most of `deployments/PERFORMANCE.md`, and the
  root README's pitch.

**Changed beyond a straight swap**

- Operator and owner became multi-select filters (O&G filtered on region,
  basin and state instead).
- One fresh Alembic baseline replaces the 12-revision O&G chain. A separate
  waste deployment would start from a fresh database anyway.

## Candidates to move out of the app

- **Into `stitch-core`:** the yes/no value kind, `NonNegativeFloat`, a 0–1
  ratio type, wider source keys.
- **One sector definition** listing each attribute's kind, label, unit, fixed
  values and whether it is searchable, filterable, sortable and AI-fillable.
  `ATTRIBUTE_KINDS`, list-table columns, filters, search fields, the LLM
  allowlist and the frontend's field metadata could all be generated from it,
  or served to the frontend by the API instead of copied.
- **One source definition:** key, priority, restricted or not, label, colour.
- **A shared row type** for the typed value columns, so a new value kind
  doesn't mean editing every query and unpacking site.

## Diff size (for SFW-69)

Against `main` (merge base `4ab04a0d`), including this write-up's doc changes
but not this file:

```
159 files changed, 4281 insertions(+), 7882 deletions(-)
Excluding tests: 96 files changed, 2283 insertions(+), 5558 deletions(-)
```

By area:

| Area | Files | + | − | Notes |
|---|---|---|---|---|
| Domain model (`packages/stitch-ogsi`) | 6 | 312 | 375 | |
| API source (`deployments/api/src`) | 23 | 509 | 426 | |
| Migrations (`deployments/api/alembic`) | 12 | 269 | 599 | 11 O&G revisions deleted, 1 baseline added |
| API tests | 32 | 1067 | 1153 | mostly fixture renames |
| Seed (`deployments/seed`) | 16 | 873 | 1243 | new generator; 6 O&G data files deleted |
| Frontend (`deployments/stitch-frontend/src`) | 47 | 864 | 3394 | ETL page and O&G mock data deleted |
| Frontend app code only | 25 | 227 | 336 | excludes tests, mock data, ETL page, guide |
| LLM (`deployments/stitch-llm`) | 9 | 206 | 142 | |
| Client (`packages/stitch-client`) | 2 | 147 | 149 | about half is a ruff reformat |
| Config (compose, env, CI) | 3 | 4 | 10 | seed count variable |
| Docs | 7 | 55 | 28 | |

By step:

| Commit | Step | Files | + | − |
|---|---|---|---|---|
| `15c0385d` | Swap O&G for a minimal waste model (existing types) | 106 | 1991 | 2834 |
| `f17f22a6`, `8e09dda5` | Waste UI and green theme | 46 | 749 | 3673 |
| `ee169b32` | Seed data (SFW-85) | 18 | 682 | 1255 |
| `91994cd1` | Non-negative numbers (4 fields) | 15 | 221 | 12 |
| `8cee8d7f` | 0–1 ratio (1 field) | 13 | 81 | 13 |
| `55a941b9` | Yes/no value kind (4 fields) | 25 | 414 | 25 |
| `3493ac2c`, `b0d6e0c8`, `43999226` | Client and LLM | 13 | 207 | 140 |

Rows with several commits add up each commit's numbers, so a file changed in
two of them counts twice. This step (clean-up and notes) isn't listed.

To refresh the numbers after more commits:

```
git diff --shortstat $(git merge-base main HEAD)
git diff --shortstat $(git merge-base main HEAD) -- . ':!**/tests/**' ':!**/*.test.*'
```

## Verification

- Tests at the end of the spike: API 500 (including the Postgres-only tests),
  model 24, client 74, LLM 47, seed 14, frontend 540. All pass. Lint, format
  and `alembic check` are clean.
- Live checks against a local API and Postgres after each step: the seed loads,
  sorting by the new numeric and yes/no fields works, link-all creates merge
  candidates, and the LLM service returns suggestions (placeholder mode here,
  Azure in a manual run).
- Not checked by hand: each of the four permission profiles with real Auth0
  tokens (covered by API tests only).

## Points of interest for later

- Arrays and multiple years per facility.
- Unit metadata and number formatting.
- Non-ISO country codes in the UI.
- A per-sector registry (see "Candidates to move out of the app").
- Demo data: discuss further (SFW-85 follow-up).
