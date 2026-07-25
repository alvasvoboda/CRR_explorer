# Local Schema

SQLite is used because it is inspectable with standard tools and requires no service.
The default database is `data/crr_explorer.sqlite3` and is intentionally ignored by Git.

## `ingestion_runs`

One row per downloaded date chunk. It records report name, requested coverage, exact
source URL, UTC fetch time, repo-relative raw path, status, parsed row count, warnings,
and an error message. An OASIS XML error produces an error run, not report records.

## `report_records`

One row per source row. `raw_json` preserves every normalized source column without
forcing different reports into one destructive schema. Search/map projections include:

- `source_node`: first recognized `SOURCE`, `SOURCE_APNODE`, `SOURCE_NODE`, or `SOURCE_PNODE`
- `sink_node`: equivalent `SINK` aliases
- `node_id`: `NODE`, `NODE_ID`, `APNODE_ID`, `PNODE`, or `RESOURCE_NAME`
- interval start/end: documented date/time aliases
- metric: the first available value in the explicitly ordered list in
  `app/normalize.py` (for example `ON_MW`, `OFF_MW`, `MW`, or clearing price)

This aliasing is deliberately visible and conservative. Unknown columns stay in
`raw_json`; a schema change does not discard data.

## `node_geolocations`

Exact-match node reference with `node_id`, display name, latitude, longitude, source,
notes, and UTC import time. Latitude/longitude bounds are validated. Missing identifiers
are not fuzzy-matched and never receive invented coordinates.

This is the legacy/simple geolocation table. The durable matching pipeline uses the
versioned tables below.

## `node_reference_refreshes`

One row per deliberate public Price Map refresh or repo-local import. Stores source type,
source URL, UTC fetch time, repo-relative raw path, SHA-256 checksum, parse status,
activation state, node/change/conflict counts, warnings, and errors. A partial or invalid
snapshot never becomes active.

## `node_reference`

Coordinate-bearing nodes for one reference snapshot. Stores exact and conservative
normalized identifiers, latitude/longitude, node type, region, and complete raw source
JSON. Multiple coordinate rows for one identifier are retained so conflicts can be
classified as ambiguous.

## `node_reference_changes`

Inspectable differences from the previously active snapshot: `added`, `changed`, or
`retired`, with prior/current JSON. Absence from a new public map snapshot is recorded as
retired relative to that snapshot; it is not treated as proof of physical retirement.

## `node_aliases`

Versioned or global directed reference edges from an original identifier to a target
map-node identifier. Each edge retains method, public/fixture source, and evidence JSON.
The generic importer requires `alias_id,target_node_id` and does not invent mappings.

## `node_match_runs` and `node_match_results`

A match run binds results to a specific node-reference snapshot and stores category
counts. Each distinct CRR source/sink/node identifier receives exactly one result:

- `matched`: one coordinate-bearing target via exact, unique normalized, or alias path;
- `ambiguous`: multiple target identifiers or conflicting coordinate records;
- `unmatched`: no supported coordinate path.

Results retain the original/normalized identifier, method, confidence, selected target
when unique, all candidates, and evidence. No fuzzy edit-distance match is performed.

## Raw downloads

Responses are content-address-suffixed files under `data/raw/`. Parsed fixture input is
under `tests/fixtures/`. The raw cache is excluded from Git to avoid accidentally
committing large downloads.

Price-map refresh payloads are stored under `data/raw/node_reference/`.
