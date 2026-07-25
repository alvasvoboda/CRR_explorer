# CAISO CRR Explorer

A local, auditable FastAPI application for downloading selected public CAISO OASIS
CRR-related reports, preserving their source rows, maintaining a persistent public
node-location reference, matching report identifiers to that reference, and reviewing
the results in tables and on a Leaflet map.

The application is intentionally conservative: unknown report columns remain preserved
as JSON, ambiguous node matches do not receive coordinates, and every download,
reference refresh, and match run retains provenance.

## Current status

- **Working now:** live-validated CRR Clearing ingestion, fixture-based CRR Inventory
  ingestion, defensive ZIP/CSV/XML parsing, SQLite persistence, public Price Map
  reference refresh, versioned reference snapshots and diffs, exact/normalized/alias
  matching, mapping review, map rendering, and CSV exports.
- **Partially working:** CRR normalization uses a small common projection rather than a
  complete report-specific model; Inventory and public CRR bid URLs are registered but
  not currently live-validated end to end; mapping coverage depends on identifiers
  present in the public Price Map and curated alias references.
- **Not yet implemented:** validated production parsers for all CRR report families,
  automatic `ATL_LDF`/`ATL_RESOURCE`/Full Network Model workbook reconciliation,
  report-specific CRR analytics, and multi-day animation.

## Architecture

```text
CAISO OASIS -> raw ZIP/CSV/XML -> defensive parser -> SQLite report records

CAISO Price Map -> immutable JSON snapshot -> versioned node reference
repo-local CSV -> validated snapshot -----------^

CRR identifiers + optional alias edges -> match run -> review tables / persistent map
```

- Backend: FastAPI with small Python modules
- UI: Jinja templates and vanilla JavaScript
- Storage: repo-local SQLite at `data/crr_explorer.sqlite3`
- Raw cache: `data/raw/`
- Price Map snapshots: `data/raw/node_reference/`
- Fallback reference import: `data/reference/node_geolocations.csv`
- Map: Leaflet with OpenStreetMap tiles

See [SCHEMA.md](SCHEMA.md), [DEVELOPER_NOTES.md](DEVELOPER_NOTES.md),
[REPORT_DISCOVERY.md](REPORT_DISCOVERY.md), and
[NODE_MAPPING_DISCOVERY.md](NODE_MAPPING_DISCOVERY.md).

## Public sources currently used

- OASIS SingleZip/GroupZip endpoints at `oasis.caiso.com`
- CAISO public Price Map JSON:
  `https://wwwmobile.caiso.com/Web.Service.Chart/api/v3/ChartService/PriceContourMap1`
- CAISO OASIS interface specifications and public network-model reference pages for
  discovery and schema evidence
- OpenStreetMap tiles for the local map basemap

No proprietary credentials are required.

## Install and run

Requirements: Python 3.11+ and internet access for dependency installation.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dev]"
.\.venv\Scripts\python -m uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000. If that port is occupied, choose another:

```powershell
.\.venv\Scripts\python -m uvicorn app.main:app --reload --port 8001
```

The convenience script installs dependencies and starts the default server:

```powershell
.\scripts\run.ps1
```

## Offline demonstration

Load the small synthetic CRR Inventory fixture:

```powershell
.\.venv\Scripts\python scripts\load_fixture.py
```

The test suite contains a complete isolated fixture pipeline covering CRR ingestion,
Price Map-shaped reference ingestion, alias ingestion, matching, and UI/API behavior.

## Node-location discovery and persistence

Normal map use never scrapes coordinates continuously.

1. Open **Mapping data**.
2. Choose **Refresh public node map** for a deliberate public refresh, or **Import
   repo-local CSV** to use `data/reference/node_geolocations.csv`.
3. The app saves an immutable raw snapshot, checksum, source URL, timestamp, parsed
   nodes, and added/changed/retired comparison.
4. Choose **Run node matching**.
5. Mapping and map pages read the persisted snapshot and match run.

Matching attempts exact identifiers first, then a conservative normalized identifier,
then explicit imported alias edges. A normalized collision or multiple coordinate
targets is ambiguous; it is never silently selected.

## UI pages

- `/` — ingest selected reports and review ingestion runs.
- `/data` — filter downloaded rows, inspect preserved source fields, and export CSV.
- `/mapping` — refresh/import node references, inspect snapshots and changes, run
  matching, review methods/confidence/candidates, and export match results.
- `/map` — select a match run and report filters, display confidently mapped points or
  paths, and review unresolved identifiers beside the map.
- `/docs` — generated FastAPI API documentation.

## Tests

```powershell
.\.venv\Scripts\python -m pytest -q
.\.venv\Scripts\python -m compileall -q app scripts
```

Tests are fixture-only and do not depend on live CAISO availability.

## Known gaps before broader CRR integration

- **Report selection:** four report entries exist, but only `CRR_CLEARING` has been
  successfully live-validated. Monthly public-bid group spelling remains uncertain.
- **CRR fetching:** date chunking, caching, and error logging work; report-specific
  parameters still need validation for Inventory and public bids.
- **CRR normalization:** complete source rows are retained, but only common identifier,
  interval, and metric aliases are projected. There are no authoritative per-family
  normalized tables yet.
- **CRR-to-node joins:** the implemented join resolves exact, normalized, and explicitly
  imported alias edges. Automatic APNode-to-PNode resolution from ATLAS/FNM sources is
  not implemented.
- **Mapped CRR values:** the map displays projected values when available. Some Clearing
  rows have useful `APNODE_ID_PRICE`; other reports or records may show neutral markers
  when no metric alias is recognized.
- **Multi-day analysis:** date filtering works, but playback and animation do not exist.

## Recommended next development stage

Choose one public CRR report family—preferably `CRR_CLEARING` because a live response is
already verified—and build a versioned, report-specific schema profile and normalization
test from a saved lawful public fixture. Then validate its node field semantics and join
those normalized rows to the existing persistent match layer. Do not broaden to another
report family until that path is stable.
