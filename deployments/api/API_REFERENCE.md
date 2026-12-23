# Stitch API Reference

## Auth

### `GET /api/v1/auth/me`

<!-- description -->

**Response:** `200`

- `user`: User | null
- `claims`: TokenClaimsView

---

## Other

### `GET /api/v1/health`

<!-- description -->

**Response:** `200`

---

### `GET /api/v1/health/details`

<!-- description -->

**Response:** `200`

---

## Oil Gas Fields

### `GET /api/v1/oil-gas-fields/`

<!-- description -->

**Response:** `200`

- `items`: array[OGFieldListItemView]
- `total_count`: integer
- `page`: integer
- `page_size`: integer
- `total_pages`: integer

---

### `POST /api/v1/oil-gas-fields/`

<!-- description -->

**Request Body:** `OGFieldResource`

- `id`: integer | null
- `source_data`: array[GemSource-Input | WoodMacSource-Input | RMISource-Input | LLMSource-Input | CCRSource-Input | ALBSource-Input | BCSource-Input | NORSource-Input | TXSource-Input | LASource-Input | WYSource-Input | COSource-Input | NDSource-Input | NMSource-Input | CASource-Input | AKSource-Input | BRASource-Input | PASource-Input | OHSource-Input | UTSource-Input | OKSource-Input | WVSource-Input]
- `repointed_to`: integer | null
- `constituents`: array[integer]
- `provenance`: object[string, array[object] | null]
- `view`: OilGasFieldBase | null

**Response:** `200`

- `id`: integer | null
- `source_data`: array[GemSourceView | WoodMacSourceView | RMISourceView | LLMSourceView | CCRSourceView | ALBSourceView | BCSourceView | NORSourceView | TXSourceView | LASourceView | WYSourceView | COSourceView | NDSourceView | NMSourceView | CASourceView | AKSourceView | BRASourceView | PASourceView | OHSourceView | UTSourceView | OKSourceView | WVSourceView]
- `repointed_to`: integer | null
- `constituents`: array[integer]
- `provenance`: object[string, array[object] | null]
- `view`: OilGasFieldBase | null

---

### `GET /api/v1/oil-gas-fields/filter-options`

Distinct values available for each filter dropdown, limited to the caller's licensed sources.

Accepts the same filter and search parameters as `GET /api/v1/oil-gas-fields/` (not paging, sorting or `source`). Options cascade: each field lists only the values still reachable under the active filters. A field's own selection narrows its own list in the response, so clients are encouraged to access once without any filters, and use this endpoint to determine what combinations are valid while interrogating the dataset

**Response:** `200`

- `basin`: array[string]
- `country`: array[string]
- `field_status`: array[string]
- `primary_hydrocarbon_group`: array[string]
- `region`: array[string]
- `state_province`: array[string]

---

### `GET /api/v1/oil-gas-fields/merge-candidates`

<!-- description -->

**Response:** `200`

- `items`: array[MergeCandidateListItemView]
- `total_count`: integer
- `page`: integer
- `page_size`: integer
- `status_counts`: object[string, integer]
- `total_pages`: integer

---

### `POST /api/v1/oil-gas-fields/merge-candidates`

<!-- description -->

**Request Body:** `MergeCandidateCreateRequest`

- `resource_ids`: array[integer]

**Response:** `200`

- `id`: integer
- `resource_ids`: array[integer]
- `status`: MergeCandidateStatus
- `review_notes`: string | null
- `merged_resource_id`: integer | null
- `created`: string
- `updated`: string
- `created_by_id`: integer
- `last_updated_by_id`: integer
- `reviewed_at`: string | null
- `reviewed_by_id`: integer | null

---

### `GET /api/v1/oil-gas-fields/merge-candidates/{id}`

<!-- description -->

**Response:** `200`

- `id`: integer
- `resource_ids`: array[integer]
- `status`: MergeCandidateStatus
- `review_notes`: string | null
- `merged_resource_id`: integer | null
- `created`: string
- `updated`: string
- `created_by_id`: integer
- `last_updated_by_id`: integer
- `reviewed_at`: string | null
- `reviewed_by_id`: integer | null
- `name`: string | null
- `compare`: array[FieldComparisonView]

---

### `POST /api/v1/oil-gas-fields/merge-candidates/link-all`

Query every group of duplicate resources and queue each one for review.
`apply_merges` defaults to true, passing false makes the call a dry run that reports the
groups and writes nothing. Groups whose resource-id set already has a candidate are
skipped, so repeat runs are safe.

**Query Parameters:**

- `apply_merges`: boolean (default `true`)

**Response:** `200` — `LinkAllResponse`

- `apply_merges`: boolean
- `match_groups`: array[array[integer]]
- `merge_candidates_created`: integer
- `merge_candidates_skipped`: integer

---

### `POST /api/v1/oil-gas-fields/merge-candidates/{id}/approve`

<!-- description -->

**Request Body:** MergeCandidateReviewRequest | null

**Response:** `200`

- `id`: integer
- `resource_ids`: array[integer]
- `status`: MergeCandidateStatus
- `review_notes`: string | null
- `merged_resource_id`: integer | null
- `created`: string
- `updated`: string
- `created_by_id`: integer
- `last_updated_by_id`: integer
- `reviewed_at`: string | null
- `reviewed_by_id`: integer | null

---

### `POST /api/v1/oil-gas-fields/merge-candidates/{id}/deny`

<!-- description -->

**Request Body:** MergeCandidateReviewRequest | null

**Response:** `200`

- `id`: integer
- `resource_ids`: array[integer]
- `status`: MergeCandidateStatus
- `review_notes`: string | null
- `merged_resource_id`: integer | null
- `created`: string
- `updated`: string
- `created_by_id`: integer
- `last_updated_by_id`: integer
- `reviewed_at`: string | null
- `reviewed_by_id`: integer | null

---

### `GET /api/v1/oil-gas-fields/{id}`

<!-- description -->

**Response:** `200`

- `name`: string | null
- `country`: string | null
- `latitude`: number | null
- `longitude`: number | null
- `name_local`: string | null
- `state_province`: string | null
- `region`: string | null
- `basin`: string | null
- `owners`: array[OilGasOwner] | null
- `operators`: array[OilGasOperator] | null
- `location_type`: string | null
- `production_conventionality`: string | null
- `primary_hydrocarbon_group`: string | null
- `reservoir_formation`: string | null
- `discovery_year`: integer | null
- `production_start_year`: integer | null
- `fid_year`: integer | null
- `field_status`: string | null
- `id`: integer
- `requested_resource_id`: integer | null

---

### `GET /api/v1/oil-gas-fields/{id}/detail`

<!-- description -->

**Response:** `200`

- `id`: integer
- `data`: OilGasFieldBase
- `provenance`: object[string, string | null]
- `source_data`: array[GemSourceView | WoodMacSourceView | RMISourceView | LLMSourceView | CCRSourceView | ALBSourceView | BCSourceView | NORSourceView | TXSourceView | LASourceView | WYSourceView | COSourceView | NDSourceView | NMSourceView | CASourceView | AKSourceView | BRASourceView | PASourceView | OHSourceView | UTSourceView | OKSourceView | WVSourceView]
- `requested_resource_id`: integer | null

---

### `GET /api/v1/oil-gas-fields/{id}/fields/{field}/sources`

<!-- description -->

**Response:** `200`

- array[OGFieldSourceValueView]

---

### `PUT /api/v1/oil-gas-fields/{id}/fields/{field}/sources/priority`

<!-- description -->

**Request Body:** `SetFieldPriorityRequest`

- `ordered_source_pks`: array[integer]

**Response:** `200`

- array[OGFieldSourceValueView]

---

### `POST /api/v1/oil-gas-fields/{id}/sources`

<!-- description -->

**Request Body:** GemSource-Input | WoodMacSource-Input | RMISource-Input | LLMSource-Input | CCRSource-Input | ALBSource-Input | BCSource-Input | NORSource-Input | TXSource-Input | LASource-Input | WYSource-Input | COSource-Input | NDSource-Input | NMSource-Input | CASource-Input | AKSource-Input | BRASource-Input | PASource-Input | OHSource-Input | UTSource-Input | OKSource-Input | WVSource-Input

**Response:** `200`

- GemSourceView | WoodMacSourceView | RMISourceView | LLMSourceView | CCRSourceView | ALBSourceView | BCSourceView | NORSourceView | TXSourceView | LASourceView | WYSourceView | COSourceView | NDSourceView | NMSourceView | CASourceView | AKSourceView | BRASourceView | PASourceView | OHSourceView | UTSourceView | OKSourceView | WVSourceView

---

## Oil Gas Field Sources

### `POST /api/v1/oil-gas-field-sources/`

<!-- description -->

**Request Body:** GemSource-Input | WoodMacSource-Input | RMISource-Input | LLMSource-Input | CCRSource-Input | ALBSource-Input | BCSource-Input | NORSource-Input | TXSource-Input | LASource-Input | WYSource-Input | COSource-Input | NDSource-Input | NMSource-Input | CASource-Input | AKSource-Input | BRASource-Input | PASource-Input | OHSource-Input | UTSource-Input | OKSource-Input | WVSource-Input

**Response:** `200`

- GemSourceView | WoodMacSourceView | RMISourceView | LLMSourceView | CCRSourceView | ALBSourceView | BCSourceView | NORSourceView | TXSourceView | LASourceView | WYSourceView | COSourceView | NDSourceView | NMSourceView | CASourceView | AKSourceView | BRASourceView | PASourceView | OHSourceView | UTSourceView | OKSourceView | WVSourceView

---

### `GET /api/v1/oil-gas-field-sources/`

<!-- description -->

**Response:** `200`

- `items`: array[GemSourceView | WoodMacSourceView | RMISourceView | LLMSourceView | CCRSourceView | ALBSourceView | BCSourceView | NORSourceView | TXSourceView | LASourceView | WYSourceView | COSourceView | NDSourceView | NMSourceView | CASourceView | AKSourceView | BRASourceView | PASourceView | OHSourceView | UTSourceView | OKSourceView | WVSourceView]
- `total_count`: integer
- `page`: integer
- `page_size`: integer
- `total_pages`: integer

---

### `GET /api/v1/oil-gas-field-sources/{id}`

<!-- description -->

**Response:** `200`

- GemSourceView | WoodMacSourceView | RMISourceView | LLMSourceView | CCRSourceView | ALBSourceView | BCSourceView | NORSourceView | TXSourceView | LASourceView | WYSourceView | COSourceView | NDSourceView | NMSourceView | CASourceView | AKSourceView | BRASourceView | PASourceView | OHSourceView | UTSourceView | OKSourceView | WVSourceView

---

### `GET /api/v1/oil-gas-field-sources/{id}/detail`

<!-- description -->

**Response:** `200`

- GemSource-Output | WoodMacSource-Output | RMISource-Output | LLMSource-Output | CCRSource-Output | ALBSource-Output | BCSource-Output | NORSource-Output | TXSource-Output | LASource-Output | WYSource-Output | COSource-Output | NDSource-Output | NMSource-Output | CASource-Output | AKSource-Output | BRASource-Output | PASource-Output | OHSource-Output | UTSource-Output | OKSource-Output | WVSource-Output

---
