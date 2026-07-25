import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from app.config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS ingestion_runs (
  id INTEGER PRIMARY KEY, report_type TEXT NOT NULL, start_date TEXT, end_date TEXT,
  source_url TEXT, fetched_at TEXT NOT NULL, status TEXT NOT NULL,
  raw_path TEXT, row_count INTEGER DEFAULT 0, warnings_json TEXT DEFAULT '[]',
  error TEXT
);
CREATE TABLE IF NOT EXISTS report_records (
  id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL REFERENCES ingestion_runs(id),
  report_type TEXT NOT NULL, source_file TEXT, row_number INTEGER,
  interval_start TEXT, interval_end TEXT, source_node TEXT, sink_node TEXT,
  node_id TEXT, metric_value REAL, metric_name TEXT, raw_json TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_records_report ON report_records(report_type);
CREATE INDEX IF NOT EXISTS ix_records_source ON report_records(source_node);
CREATE INDEX IF NOT EXISTS ix_records_sink ON report_records(sink_node);
CREATE INDEX IF NOT EXISTS ix_records_node ON report_records(node_id);
CREATE TABLE IF NOT EXISTS node_geolocations (
  node_id TEXT PRIMARY KEY, name TEXT, latitude REAL NOT NULL, longitude REAL NOT NULL,
  source TEXT, notes TEXT, imported_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS node_reference_refreshes (
  id INTEGER PRIMARY KEY, source_type TEXT NOT NULL, source_url TEXT,
  fetched_at TEXT NOT NULL, status TEXT NOT NULL, raw_path TEXT, checksum TEXT,
  node_count INTEGER DEFAULT 0, added_count INTEGER DEFAULT 0,
  changed_count INTEGER DEFAULT 0, retired_count INTEGER DEFAULT 0,
  conflict_count INTEGER DEFAULT 0, is_active INTEGER DEFAULT 0,
  warnings_json TEXT DEFAULT '[]', error TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS ux_active_node_snapshot
  ON node_reference_refreshes(is_active) WHERE is_active=1;
CREATE TABLE IF NOT EXISTS node_reference (
  id INTEGER PRIMARY KEY, snapshot_id INTEGER NOT NULL
    REFERENCES node_reference_refreshes(id),
  node_id TEXT NOT NULL, normalized_id TEXT NOT NULL, latitude REAL NOT NULL,
  longitude REAL NOT NULL, node_type TEXT, region TEXT, raw_json TEXT NOT NULL,
  UNIQUE(snapshot_id,node_id,latitude,longitude)
);
CREATE INDEX IF NOT EXISTS ix_node_reference_snapshot_node
  ON node_reference(snapshot_id,node_id);
CREATE INDEX IF NOT EXISTS ix_node_reference_snapshot_normalized
  ON node_reference(snapshot_id,normalized_id);
CREATE TABLE IF NOT EXISTS node_reference_changes (
  id INTEGER PRIMARY KEY, snapshot_id INTEGER NOT NULL
    REFERENCES node_reference_refreshes(id),
  node_id TEXT NOT NULL, change_type TEXT NOT NULL, prior_json TEXT, current_json TEXT
);
CREATE TABLE IF NOT EXISTS node_aliases (
  id INTEGER PRIMARY KEY, snapshot_id INTEGER
    REFERENCES node_reference_refreshes(id),
  alias_id TEXT NOT NULL, normalized_alias TEXT NOT NULL, target_node_id TEXT NOT NULL,
  method TEXT NOT NULL, source TEXT NOT NULL, evidence_json TEXT NOT NULL,
  UNIQUE(snapshot_id,alias_id,target_node_id,source)
);
CREATE INDEX IF NOT EXISTS ix_node_alias_exact ON node_aliases(alias_id);
CREATE INDEX IF NOT EXISTS ix_node_alias_normalized ON node_aliases(normalized_alias);
CREATE TABLE IF NOT EXISTS node_match_runs (
  id INTEGER PRIMARY KEY, snapshot_id INTEGER NOT NULL
    REFERENCES node_reference_refreshes(id),
  started_at TEXT NOT NULL, completed_at TEXT, status TEXT NOT NULL,
  identifier_count INTEGER DEFAULT 0, matched_count INTEGER DEFAULT 0,
  ambiguous_count INTEGER DEFAULT 0, unmatched_count INTEGER DEFAULT 0,
  error TEXT
);
CREATE TABLE IF NOT EXISTS node_match_results (
  id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL REFERENCES node_match_runs(id),
  original_id TEXT NOT NULL, normalized_id TEXT NOT NULL, status TEXT NOT NULL,
  method TEXT NOT NULL, matched_node_id TEXT, confidence REAL,
  candidates_json TEXT NOT NULL, evidence_json TEXT NOT NULL,
  UNIQUE(run_id,original_id)
);
CREATE INDEX IF NOT EXISTS ix_node_match_run_status
  ON node_match_results(run_id,status);
"""


def connect(path: Path | str = DB_PATH) -> sqlite3.Connection:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.executescript(SCHEMA)
    return conn


@contextmanager
def session(path: Path | str = DB_PATH):
    conn = connect(path)
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def row_dict(row):
    result = dict(row)
    if "warnings_json" in result:
        result["warnings"] = json.loads(result.pop("warnings_json") or "[]")
    return result
