# Stitch API Reference

## Auth

### `GET /api/v2/auth/me`

Return the caller's token claims and matching user, if one exists.

**Response:** `200`

- `user`: User | null
- `claims`: TokenClaimsView

---

## Other

### `GET /api/v2/health`

Check whether the application is running.

**Response:** `200`

---

### `GET /api/v2/health/details`

Check application readiness, including database connectivity.

**Response:** `200`

---

## Oil Gas Fields

### `GET /api/v2/oil-gas-fields`

List fields visible to the caller. Use `page` and `page_size` for pagination and repeat a filter parameter to select multiple values.

**Response:** `200`

- `items`: array[OGFieldListItemWithSourcesView]
- `total_count`: integer
- `page`: integer
- `page_size`: integer
- `total_pages`: integer

---

### `POST /api/v2/oil-gas-fields`

Create a field with its source records.

**Request Body:** `OGFieldResource`

- `id`: integer | null
- `source_data`: array[GemSource | WoodMacSource | RMISource | LLMSource | CCRSource | ALBSource | BCSource | NORSource | TXSource | LASource | WYSource | COSource | NDSource | NMSource | CASource | AKSource | BRASource | PASource | OHSource | UTSource | OKSource | WVSource | IRQSource | NGASource | BOEMSource | MEXSource | SKSource | KAZSource | MBSource | USGSSource | MTSource | NATCSource | EIASource | MISource | KSSource | NYSource | FLSource | ONTSource | COLSource | GBRSource | AUSSource | ITASource | ARGSource | EITISource | RUSSource | AAPGSource | CIASource]
- `repointed_to`: integer | null
- `constituents`: array[integer]
- `provenance`: object[string, array[object] | null]
- `view`: OilGasFieldBase | null

**Response:** `200`

- `id`: integer | null
- `source_data`: array[GemSourceView | WoodMacSourceView | RMISourceView | LLMSourceView | CCRSourceView | ALBSourceView | BCSourceView | NORSourceView | TXSourceView | LASourceView | WYSourceView | COSourceView | NDSourceView | NMSourceView | CASourceView | AKSourceView | BRASourceView | PASourceView | OHSourceView | UTSourceView | OKSourceView | WVSourceView | IRQSourceView | NGASourceView | BOEMSourceView | MEXSourceView | SKSourceView | KAZSourceView | MBSourceView | USGSSourceView | MTSourceView | NATCSourceView | EIASourceView | MISourceView | KSSourceView | NYSourceView | FLSourceView | ONTSourceView | COLSourceView | GBRSourceView | AUSSourceView | ITASourceView | ARGSourceView | EITISourceView | RUSSourceView | AAPGSourceView | CIASourceView]
- `repointed_to`: integer | null
- `constituents`: array[integer]
- `provenance`: object[string, array[object] | null]
- `view`: OilGasFieldBase | null

---

### `GET /api/v2/oil-gas-fields/filter-options`

List distinct filter values from licensed sources. Start with no filters to see all options.
Pass the same search and filter parameters as the field list, excluding pagination, sorting and `source`.
Every selection narrows the available values, including those for the selected field itself.

**Response:** `200`

- `basin`: array[string]
- `country`: array[string]
- `field_status`: array[string]
- `primary_hydrocarbon_group`: array[string]
- `region`: array[string]
- `state_province`: array[string]

---

### `GET /api/v2/oil-gas-fields/sources`

List source records visible to the caller, one page at a time.

**Response:** `200`

- `items`: array[GemSourceView | WoodMacSourceView | RMISourceView | LLMSourceView | CCRSourceView | ALBSourceView | BCSourceView | NORSourceView | TXSourceView | LASourceView | WYSourceView | COSourceView | NDSourceView | NMSourceView | CASourceView | AKSourceView | BRASourceView | PASourceView | OHSourceView | UTSourceView | OKSourceView | WVSourceView | IRQSourceView | NGASourceView | BOEMSourceView | MEXSourceView | SKSourceView | KAZSourceView | MBSourceView | USGSSourceView | MTSourceView | NATCSourceView | EIASourceView | MISourceView | KSSourceView | NYSourceView | FLSourceView | ONTSourceView | COLSourceView | GBRSourceView | AUSSourceView | ITASourceView | ARGSourceView | EITISourceView | RUSSourceView | AAPGSourceView | CIASourceView]
- `total_count`: integer
- `page`: integer
- `page_size`: integer
- `total_pages`: integer

---

### `GET /api/v2/oil-gas-fields/sources/{id}`

Retrieve a source with its original `source_record`. Missing and unlicensed sources both return 404.

**Response:** `200`

- GemSource | WoodMacSource | RMISource | LLMSource | CCRSource | ALBSource | BCSource | NORSource | TXSource | LASource | WYSource | COSource | NDSource | NMSource | CASource | AKSource | BRASource | PASource | OHSource | UTSource | OKSource | WVSource | IRQSource | NGASource | BOEMSource | MEXSource | SKSource | KAZSource | MBSource | USGSSource | MTSource | NATCSource | EIASource | MISource | KSSource | NYSource | FLSource | ONTSource | COLSource | GBRSource | AUSSource | ITASource | ARGSource | EITISource | RUSSource | AAPGSource | CIASource

---

### `GET /api/v2/oil-gas-fields/merges`

List merge candidates. Use `status` to filter the page. The status counts cover the whole queue.

**Response:** `200`

- `items`: array[MergeCandidateListItemView]
- `total_count`: integer
- `page`: integer
- `page_size`: integer
- `status_counts`: object[string, integer]
- `total_pages`: integer

---

### `POST /api/v2/oil-gas-fields/merges`

Queue groups for review. Send an array even for one group, for example
`[{"resource_ids":[12,34]},{"resource_ids":[56,78]}]`.
Each group needs at least two resource IDs. A group already queued or reviewed, or repeated
in this batch, appears in `skipped` regardless of ID order. An invalid group rolls back the whole batch.

**Request Body:** array[MergeCandidateCreateRequest]

**Response:** `200`

- `created`: array[MergeCandidateView]
- `skipped`: array[array[integer]]

---

### `GET /api/v2/oil-gas-fields/merges/suggest`

Find likely duplicates without writing to the queue. The response excludes existing candidates
and counts them in `already_queued`. For each group you want to queue, wrap its IDs in
`{"resource_ids":[12,34]}` and POST the array of objects to `/api/v2/oil-gas-fields/merges`.

**Response:** `200`

- `groups`: array[array[integer]]
- `already_queued`: integer

---

### `GET /api/v2/oil-gas-fields/merges/{id}`

Inspect a candidate and compare field values across its resources before review.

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

Review a pending candidate once. Send `{"status":"APPROVED","review_notes":"Same field"}`
to merge the resources, or `{"status":"DENIED"}` to decline. Notes are optional.
Approval returns the resulting resource ID in `merged_resource_id`.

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

Return field values, provenance and visible sources. For a merged field, `id` identifies the current resource and `requested_resource_id` contains the original ID.

**Response:** `200`

- `id`: integer
- `data`: OilGasFieldBase
- `provenance`: object[string, string | null]
- `source_data`: array[GemSourceView | WoodMacSourceView | RMISourceView | LLMSourceView | CCRSourceView | ALBSourceView | BCSourceView | NORSourceView | TXSourceView | LASourceView | WYSourceView | COSourceView | NDSourceView | NMSourceView | CASourceView | AKSourceView | BRASourceView | PASourceView | OHSourceView | UTSourceView | OKSourceView | WVSourceView | IRQSourceView | NGASourceView | BOEMSourceView | MEXSourceView | SKSourceView | KAZSourceView | MBSourceView | USGSSourceView | MTSourceView | NATCSourceView | EIASourceView | MISourceView | KSSourceView | NYSourceView | FLSourceView | ONTSourceView | COLSourceView | GBRSourceView | AUSSourceView | ITASourceView | ARGSourceView | EITISourceView | RUSSourceView | AAPGSourceView | CIASourceView]
- `requested_resource_id`: integer | null

---

### `GET /api/v2/oil-gas-fields/{id}/sources`

List the visible sources attached to a field, following merges.

**Response:** `200`

- array[GemSource | WoodMacSource | RMISource | LLMSource | CCRSource | ALBSource | BCSource | NORSource | TXSource | LASource | WYSource | COSource | NDSource | NMSource | CASource | AKSource | BRASource | PASource | OHSource | UTSource | OKSource | WVSource | IRQSource | NGASource | BOEMSource | MEXSource | SKSource | KAZSource | MBSource | USGSSource | MTSource | NATCSource | EIASource | MISource | KSSource | NYSource | FLSource | ONTSource | COLSource | GBRSource | AUSSource | ITASource | ARGSource | EITISource | RUSSource | AAPGSource | CIASource]

---

### `POST /api/v2/oil-gas-fields/{id}/sources`

Create a source and attach it to this field. Include the original `source_record`.

**Request Body:** GemSource | WoodMacSource | RMISource | LLMSource | CCRSource | ALBSource | BCSource | NORSource | TXSource | LASource | WYSource | COSource | NDSource | NMSource | CASource | AKSource | BRASource | PASource | OHSource | UTSource | OKSource | WVSource | IRQSource | NGASource | BOEMSource | MEXSource | SKSource | KAZSource | MBSource | USGSSource | MTSource | NATCSource | EIASource | MISource | KSSource | NYSource | FLSource | ONTSource | COLSource | GBRSource | AUSSource | ITASource | ARGSource | EITISource | RUSSource | AAPGSource | CIASource

**Response:** `200`

- GemSourceView | WoodMacSourceView | RMISourceView | LLMSourceView | CCRSourceView | ALBSourceView | BCSourceView | NORSourceView | TXSourceView | LASourceView | WYSourceView | COSourceView | NDSourceView | NMSourceView | CASourceView | AKSourceView | BRASourceView | PASourceView | OHSourceView | UTSourceView | OKSourceView | WVSourceView | IRQSourceView | NGASourceView | BOEMSourceView | MEXSourceView | SKSourceView | KAZSourceView | MBSourceView | USGSSourceView | MTSourceView | NATCSourceView | EIASourceView | MISourceView | KSSourceView | NYSourceView | FLSourceView | ONTSourceView | COLSourceView | GBRSourceView | AUSSourceView | ITASourceView | ARGSourceView | EITISourceView | RUSSourceView | AAPGSourceView | CIASourceView

---

### `POST /api/v2/oil-gas-fields/{id}/suggest`

Request suggestions without changing the resource. Send one or more fields, for example
`{"fields":["basin","region"]}`. Requires `resource:read` and `service:llm:suggest`.
Only sources visible to the caller are used. Fields that already have a visible value are
currently skipped. If all requested fields are skipped, the response is `[]`.

**Request Body:** `FieldSuggestionRequest`

- `fields`: array[string]

**Response:** `200`

- array[FieldSuggestion]

---

### `GET /api/v2/oil-gas-fields/{id}/fields/{field}/sources`

List the source values for one field in priority order.

**Response:** `200`

- array[OGFieldSourceValueView]

---

### `PUT /api/v2/oil-gas-fields/{id}/fields/{field}/sources/priority`

Supply every source ID from the field values endpoint exactly once in `ordered_source_pks`, highest priority first. This requires read access to all sources.

**Request Body:** `SetFieldPriorityRequest`

- `ordered_source_pks`: array[integer]

**Response:** `200`

- array[OGFieldSourceValueView]

---
