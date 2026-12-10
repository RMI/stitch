# Stitch API Reference

## Auth

### `GET /api/v2/auth/me`

<!-- description -->

**Response:** `200`

- `user`: User | null
- `claims`: TokenClaimsView

---

## Other

### `GET /api/v2/health`

<!-- description -->

**Response:** `200`

---

### `GET /api/v2/health/details`

<!-- description -->

**Response:** `200`

---

## Oil Gas Fields

### `GET /api/v2/oil-gas-fields`

<!-- description -->

**Response:** `200`

- `items`: array[OGFieldListItemView]
- `total_count`: integer
- `page`: integer
- `page_size`: integer
- `total_pages`: integer

---

### `POST /api/v2/oil-gas-fields`

<!-- description -->

**Request Body:** `OGFieldResource`

- `id`: integer | null
- `source_data`: array[GemSource-Input | WoodMacSource-Input | RMISource-Input | LLMSource-Input | CCRSource-Input | ALBSource-Input | BCSource-Input | NORSource-Input]
- `repointed_to`: integer | null
- `constituents`: array[integer]
- `provenance`: object[string, array[object] | null]
- `view`: OilGasFieldBase | null

**Response:** `200`

- `id`: integer | null
- `source_data`: array[GemSourceView | WoodMacSourceView | RMISourceView | LLMSourceView | CCRSourceView | ALBSourceView | BCSourceView | NORSourceView]
- `repointed_to`: integer | null
- `constituents`: array[integer]
- `provenance`: object[string, array[object] | null]
- `view`: OilGasFieldBase | null

---

### `GET /api/v2/oil-gas-fields/filter-options`

<!-- description -->

**Response:** `200`

- `basin`: array[string]
- `country`: array[string]
- `field_status`: array[string]
- `primary_hydrocarbon_group`: array[string]
- `region`: array[string]
- `state_province`: array[string]

---

### `GET /api/v2/oil-gas-fields/sources`

<!-- description -->

**Response:** `200`

- `items`: array[GemSourceView | WoodMacSourceView | RMISourceView | LLMSourceView | CCRSourceView | ALBSourceView | BCSourceView | NORSourceView]
- `total_count`: integer
- `page`: integer
- `page_size`: integer
- `total_pages`: integer

---

### `GET /api/v2/oil-gas-fields/sources/{id}`

<!-- description -->

**Response:** `200`

- GemSource-Output | WoodMacSource-Output | RMISource-Output | LLMSource-Output | CCRSource-Output | ALBSource-Output | BCSource-Output | NORSource-Output

---

### `GET /api/v2/oil-gas-fields/merges`

<!-- description -->

**Response:** `200`

- `items`: array[MergeCandidateListItemView]
- `total_count`: integer
- `page`: integer
- `page_size`: integer
- `status_counts`: object[string, integer]
- `total_pages`: integer

---

### `POST /api/v2/oil-gas-fields/merges`

<!-- description -->

**Request Body:** array[MergeCandidateCreateRequest]


**Response:** `200`

- `created`: array[MergeCandidateView]
- `skipped`: array[array[integer]]

---

### `GET /api/v2/oil-gas-fields/merges/suggest`

<!-- description -->

**Response:** `200`

- `groups`: array[array[integer]]
- `already_queued`: integer

---

### `GET /api/v2/oil-gas-fields/merges/{id}`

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

### `PATCH /api/v2/oil-gas-fields/merges/{id}`

<!-- description -->

**Request Body:** `MergeReviewRequest`

- `status`: string
- `review_notes`: string | null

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

### `GET /api/v2/oil-gas-fields/{id}`

<!-- description -->

**Response:** `200`

- `id`: integer
- `data`: OilGasFieldBase
- `provenance`: object[string, string | null]
- `source_data`: array[GemSourceView | WoodMacSourceView | RMISourceView | LLMSourceView | CCRSourceView | ALBSourceView | BCSourceView | NORSourceView]
- `requested_resource_id`: integer | null

---

### `GET /api/v2/oil-gas-fields/{id}/sources`

<!-- description -->

**Response:** `200`

- array[GemSource-Output | WoodMacSource-Output | RMISource-Output | LLMSource-Output | CCRSource-Output | ALBSource-Output | BCSource-Output | NORSource-Output]

---

### `POST /api/v2/oil-gas-fields/{id}/sources`

<!-- description -->

**Request Body:** GemSource-Input | WoodMacSource-Input | RMISource-Input | LLMSource-Input | CCRSource-Input | ALBSource-Input | BCSource-Input | NORSource-Input


**Response:** `200`

- GemSourceView | WoodMacSourceView | RMISourceView | LLMSourceView | CCRSourceView | ALBSourceView | BCSourceView | NORSourceView

---

### `GET /api/v2/oil-gas-fields/{id}/fields/{field}/sources`

<!-- description -->

**Response:** `200`

- array[OGFieldSourceValueView]

---

### `PUT /api/v2/oil-gas-fields/{id}/fields/{field}/sources/priority`

<!-- description -->

**Request Body:** `SetFieldPriorityRequest`

- `ordered_source_pks`: array[integer]

**Response:** `200`

- array[OGFieldSourceValueView]

---
