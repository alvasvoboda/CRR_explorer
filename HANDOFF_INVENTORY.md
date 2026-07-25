# Handoff Inventory

This inventory describes the repository source prepared for handoff. Generated runtime
state (`.venv`, Python/test caches, SQLite databases, and downloaded raw payloads) is
excluded because it is reproducible, machine-specific, or intentionally ignored.

## Root files

| File | Purpose |
|---|---|
| `.gitignore` | Excludes environments, caches, generated database, and raw downloads. |
| `README.md` | User-facing purpose, current status, setup, workflows, gaps, and next phase. |
| `SECURITY_BOUNDARY.md` | Repository and public-data security boundary. |
| `IMPLEMENTATION_PLAN.md` | Completed gate status, frozen architecture, and narrow next phase. |
| `DEVELOPER_NOTES.md` | Backend/frontend architecture, provenance, assumptions, and risks. |
| `REPORT_DISCOVERY.md` | Verified and unresolved CAISO CRR/OASIS report findings. |
| `NODE_MAPPING_DISCOVERY.md` | Public Price Map discovery, reference persistence, and matching logic. |
| `SCHEMA.md` | SQLite tables and persistence semantics. |
| `pyproject.toml` | Python package metadata, dependencies, and pytest configuration. |
| `HANDOFF_INVENTORY.md` | Complete reviewable source inventory. |

## Application backend

| File | Purpose |
|---|---|
| `app/__init__.py` | Python package marker. |
| `app/config.py` | Repository-local paths and public endpoint constants. |
| `app/db.py` | Idempotent SQLite schema and connection helpers. |
| `app/reports.py` | Explicit CAISO report registry and request metadata. |
| `app/parser.py` | Defensive ZIP, CSV, and XML parsing. |
| `app/normalize.py` | Conservative common report-field projection with source-row preservation. |
| `app/ingestion.py` | OASIS fetching, date chunking, raw caching, audit logs, and inserts. |
| `app/node_reference.py` | Price Map/CSV snapshots, validation, diffs, activation, and alias import. |
| `app/node_matching.py` | Exact, normalized, alias, ambiguous, and unmatched classification. |
| `app/main.py` | FastAPI application, HTML/API routes, workflow actions, and exports. |

## Templates and static UI

| File | Purpose |
|---|---|
| `app/templates/index.html` | Ingestion controls and run-log review. |
| `app/templates/data.html` | Downloaded-record browser and source-row inspection. |
| `app/templates/mapping.html` | Reference snapshot, change, match, and evidence review. |
| `app/templates/map.html` | Persistent match-aware geographic view and review panel. |
| `app/static/style.css` | Shared application styling and responsive layouts. |
| `app/static/mapping_map.js` | Current Leaflet persistent-map rendering and review behavior. |
| `app/static/app.js` | Legacy map JavaScript retained for compatibility during the freeze. |

## Repository-local data templates

| File | Purpose |
|---|---|
| `data/raw/.gitkeep` | Keeps the ignored raw-download directory in Git. |
| `data/reference/node_geolocations.csv` | Documented fallback node-coordinate import format and placeholders. |

## Scripts

| File | Purpose |
|---|---|
| `scripts/run.ps1` | Creates the environment, installs dependencies, and starts the app. |
| `scripts/load_fixture.py` | Loads the deterministic CRR Inventory demonstration fixture. |

## Tests and fixtures

| File | Purpose |
|---|---|
| `tests/fixtures/crr_inventory_sample.csv` | Synthetic Inventory-shaped CRR fixture. |
| `tests/fixtures/price_map_sample.json` | Small public-Price-Map-shaped node fixture. |
| `tests/fixtures/node_aliases_sample.csv` | Explicit alias-edge fixture. |
| `tests/test_parser.py` | CSV/ZIP/XML and OASIS-error parser tests. |
| `tests/test_normalize.py` | Common projection and source preservation tests. |
| `tests/test_ingestion.py` | Ingestion metadata, errors, geolocation, and URL tests. |
| `tests/test_node_reference.py` | Identifier normalization, map parsing, snapshot, and diff tests. |
| `tests/test_node_matching.py` | Ambiguity and complete fixture mapping-pipeline tests. |
| `tests/test_ui.py` | Data, mapping, map, API, and CSV route tests. |

## Handoff artifacts

Files under `handoff/` are generated preservation artifacts and are intentionally not
part of the source inventory or initial source commit:

- `handoff/current-work.patch` — binary-safe Git patch applicable to an empty repository.
- `handoff/repository-source.zip` — archive generated from the initial source commit.
