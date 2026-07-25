from pathlib import Path

from app.db import connect
from app.ingestion import ingest_bytes
from app.node_matching import classify, run_matching
from app.node_reference import import_alias_csv, import_snapshot


def test_classify_ambiguous_normalized_collision():
    indexes = (
        {},
        {"AB": [
            {"node_id": "A-B", "latitude": 34, "longitude": -118},
            {"node_id": "A_B", "latitude": 35, "longitude": -119},
        ]},
        {},
        {},
    )
    result = classify("AB", indexes)
    assert result["status"] == "ambiguous"
    assert result["matched_node_id"] is None


def test_full_ingestion_reference_alias_and_matching_pipeline(tmp_path):
    db = tmp_path / "pipeline.sqlite3"
    crr = Path("tests/fixtures/crr_inventory_sample.csv").read_bytes()
    node_map = Path("tests/fixtures/price_map_sample.json").read_bytes()
    aliases = Path("tests/fixtures/node_aliases_sample.csv").read_bytes()
    with connect(db) as conn:
        ingest_bytes(
            conn, "CRR_INVENTORY", "2026-01-01", "2026-01-01",
            "fixture://crr", crr, "text/csv",
        )
        snapshot_id = import_snapshot(
            conn, node_map, "price_map_json", "fixture://price-map",
        )
        assert import_alias_csv(
            conn, aliases, "fixture://aliases", snapshot_id
        ) == 1
        run_id = run_matching(conn, snapshot_id)
        run = conn.execute("SELECT * FROM node_match_runs WHERE id=?", (run_id,)).fetchone()
        results = {
            row["original_id"]: dict(row)
            for row in conn.execute(
                "SELECT * FROM node_match_results WHERE run_id=?", (run_id,)
            )
        }
    assert run["identifier_count"] == 5
    assert (run["matched_count"], run["ambiguous_count"], run["unmatched_count"]) == (3, 0, 2)
    assert results["EXAMPLE_SOURCE"]["method"] == "exact"
    assert results["EXAMPLE_SINK"]["method"] == "normalized"
    assert results["UNMAPPED_NODE"]["method"] == "alias_exact"
    assert results["PUBLIC_OWNER_001"]["status"] == "unmatched"
