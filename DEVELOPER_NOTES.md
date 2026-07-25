# Developer Notes

## Frozen architecture

Gate 5 freezes the current single-process FastAPI/SQLite architecture. Server-rendered
HTML and small JavaScript files avoid a second frontend build system. SQLite preserves
source-shaped data, reference history, and mapping evidence without an external service.

No major subsystem was redesigned during stabilization.

## Backend modules

- `app/config.py` — repository-local paths and public endpoint constants.
- `app/db.py` — idempotent SQLite schema creation. There is no migration framework yet.
- `app/reports.py` — explicit report registry and request-shape metadata.
- `app/ingestion.py` — date chunking, HTTP fetch, immutable raw caching, ingestion-run
  logs, and insertion of normalized/common projections.
- `app/parser.py` — content-aware ZIP/CSV/XML parsing and explicit OASIS XML errors.
- `app/normalize.py` — conservative common-field aliases plus complete `raw_json`.
- `app/node_reference.py` — Price Map JSON parsing, CSV imports, checksums, snapshots,
  activation, diffs, and alias-edge imports.
- `app/node_matching.py` — deterministic exact, unique-normalized, explicit-alias,
  ambiguous, and unmatched classification.
- `app/main.py` — HTML routes, JSON endpoints, workflow actions, and CSV exports.

## Frontend structure

- `app/templates/index.html` — ingestion and logs.
- `app/templates/data.html` — downloaded-record browser.
- `app/templates/mapping.html` — reference snapshots, diffs, match runs, evidence.
- `app/templates/map.html` — persistent match-aware geographic review.
- `app/static/style.css` — shared plain UI.
- `app/static/mapping_map.js` — Leaflet rendering and unresolved-review panel.

The older `app/static/app.js` and `/api/map` route support the legacy geolocation path
but are no longer used by the primary map page. They remain for compatibility during
the freeze and should only be removed in a deliberate cleanup with tests.

## Persistent node-location storage

- Immutable public payloads: `data/raw/node_reference/` (ignored by Git).
- Database snapshot metadata: `node_reference_refreshes`.
- Snapshot nodes: `node_reference`.
- Inspectable changes: `node_reference_changes`.
- Explicit reference edges: `node_aliases`.
- Match-run summaries and results: `node_match_runs`, `node_match_results`.
- Repo-local fallback CSV: `data/reference/node_geolocations.csv`.

Successful validation activates a new snapshot; invalid payloads remain error records and
do not replace the active snapshot.

## Mapping provenance

Every result is tied to one match run and therefore one reference snapshot. Results
store the original identifier, normalized key, status, method, confidence, chosen target
when unique, all candidates, and evidence JSON. Alias records retain their source and
evidence. Reference refreshes retain source URL, timestamp, raw path, and checksum.

Confidence values express method policy, not measured statistical accuracy:

- exact: `1.0`
- unique normalized: `0.95`
- exact alias edge: `0.9`
- normalized alias edge: `0.8`
- ambiguous/unmatched: no confidence

## Current assumptions

- Price Map `l[*].m[*]` node markers use `n` for ID and `c` for latitude/longitude.
- Public display coordinates are visualization anchors, not engineering locations.
- Separator/case normalization is safe only when its target is unique.
- Absence from a later Price Map snapshot is a snapshot-level retirement observation,
  not proof that a market or physical node retired.
- Complete source rows are more trustworthy than the small common projection when a
  report schema changes.

## Important technical risks

- The public Price Map JSON is an implementation endpoint rather than a versioned OASIS
  contract.
- APNodes commonly represent multiple PNodes; automatic single-point selection would be
  misleading.
- OASIS report names, required parameters, retention, and schemas vary by vintage.
- The report registry contains public-bid entries whose current group IDs still require
  live validation.
- There is no schema migration tool, background job queue, retry policy, or pagination
  beyond the current bounded UI queries.
- Live ingestion and reference refresh run synchronously in the request process.
- Leaflet assets and OpenStreetMap tiles require internet access.

## Known gaps before CRR integration

CRR integration is present but incomplete. `CRR_CLEARING` download and parsing were
live-validated; the fixture proves Inventory-shaped source/sink ingestion and the full
join pipeline. What remains is report-specific normalization, verified Inventory/public
bid request parameters, saved lawful live fixtures, ATLAS/FNM alias parsing, and
report-specific analytics. Multi-day playback is not implemented.

The next phase should focus on one report family only and reuse—not replace—the frozen
reference and matching architecture.
