# Stitch Seed container

This package/deployment adds fake waste-facility data to a running Stitch
instance, for demonstration and testing purposes.

It also serves as a base/starting point of an ETL container, since this handles
model validation and POSTing waste facilities to the application.

## What it posts

1. Static JSON payloads from `data/` (mounted at `STATIC_PAYLOAD_DIR`):
   - `001-coalescing-demo.json`: one facility reported by every source, with
     conflicting values, to show per-field provenance and source priority.
   - `002-llm-demo.json`: a few real, well-known facilities with only a name
     and location, so LLM suggestions have something to fill in.
2. `FACILITY_COUNT` (default 200) generated facilities. Names are obviously
   fake (Faker places and companies), but each source looks like the real one:
   - `ghgrp` and `lmop` (licensed) report US landfills; GHGRP is dense and
     upper-cases names, LMOP fills in owners.
   - `waste_atlas` (licensed) and `osm` report facilities worldwide, sparsely,
     often under a local-language name.

   Facilities reported by more than one source are posted as either:
   - **exact** duplicates (same name ignoring case, same country, separate
     resources), which the link-all action turns into merge candidates;
   - **fuzzy** duplicates (similar names, separate resources), for manual
     merge review; or
   - one **merged** resource carrying every source.

`RANDOM_SEED` makes the generated data repeatable.

Downstream API auth is provided through `STITCH_CLIENT_BEARER_TOKEN`.
