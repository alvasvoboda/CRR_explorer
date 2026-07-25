# Implementation Plan and Gate Status

## Completed

- **Gate 1:** repository assessment, security boundary, and architecture selection.
- **Gate 2:** public CRR/OASIS and Price Map source discovery.
- **Gate 3:** persistent node-reference snapshots, diffs, aliases, deterministic
  matching, provenance, fixtures, and integration tests.
- **Gate 4:** ingestion/data/mapping review pages and persistent match-aware map.
- **Gate 5:** documentation accuracy, validation, stabilization, and handoff freeze.

## Frozen architecture

Keep the current flow:

```text
public source -> immutable repository-local raw payload -> defensive parser -> SQLite
CRR identifiers + active reference snapshot + explicit aliases -> persisted match run
persisted match run -> review tables, CSV exports, and Leaflet map
```

The mapping subsystem is stable enough to serve as the foundation for the next phase.
Do not replace it with ad hoc joins or continuous scraping.

## Verified implementation boundary

### Fully implemented

- ZIP/CSV/XML parsing and explicit OASIS error recognition.
- Raw report caching, ingestion audit rows, and source-row preservation.
- Successful live `CRR_CLEARING` ingestion.
- Price Map JSON refresh and repo-local CSV import.
- Versioned reference snapshots, activation, checksums, and diffs.
- Exact, unique normalized, explicit alias, ambiguous, and unmatched results.
- Mapping/data/map review UI and CSV exports.
- Fixture-only unit, integration, and route tests.

### Partial

- Common CRR projection exists, but report-specific normalized tables do not.
- Inventory works with a synthetic fixture; current live parameters remain unresolved.
- Public-bid report entries exist; current GroupZip spelling/parameters remain unresolved.
- Generic alias import exists; ATLAS/FNM-specific alias parsers do not.

### Planned, not implemented

- Authoritative normalization for a selected CRR family.
- Saved lawful live CRR fixtures suitable for regression tests.
- Automatic ATLAS/FNM reconciliation.
- Multi-day playback/animation.

## Narrow next phase

Implement production-grade `CRR_CLEARING` integration only:

1. save a small lawful public response fixture with provenance;
2. profile and document every observed column;
3. add a report-specific normalized table/model without removing `raw_json`;
4. validate APNode semantics and join to existing match results;
5. test filtered table, CSV, and map values;
6. stop before adding another CRR family.
