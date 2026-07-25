import json
from pathlib import Path

from app.db import connect
from app.node_reference import (
    extract_price_map_nodes,
    import_alias_csv,
    import_snapshot,
    normalize_node_id,
)


def test_normalize_node_id_is_conservative():
    assert normalize_node_id(" OTMESA_2-PL1X3_APND ") == "OTMESA2PL1X3APND"


def test_price_map_parser_deduplicates_display_levels():
    payload = json.loads(Path("tests/fixtures/price_map_sample.json").read_text())
    nodes, warnings = extract_price_map_nodes(payload)
    assert len(nodes) == 2
    assert nodes[0]["node_id"] == "EXAMPLE_SOURCE"
    assert warnings == []


def test_snapshot_diff_and_activation(tmp_path):
    db = tmp_path / "snapshots.sqlite3"
    first = b"node_id,latitude,longitude,node_type,region\nA,34,-118,GEN,CA\nB,35,-119,LOAD,CA\n"
    second = b"node_id,latitude,longitude,node_type,region\nA,34.5,-118,GEN,CA\nC,36,-120,LOAD,CA\n"
    with connect(db) as conn:
        first_id = import_snapshot(conn, first, "csv_import", "fixture:first")
        second_id = import_snapshot(conn, second, "csv_import", "fixture:second")
        refresh = conn.execute(
            "SELECT * FROM node_reference_refreshes WHERE id=?", (second_id,)
        ).fetchone()
        changes = {
            (row["node_id"], row["change_type"])
            for row in conn.execute(
                "SELECT * FROM node_reference_changes WHERE snapshot_id=?", (second_id,)
            )
        }
        active = conn.execute(
            "SELECT id FROM node_reference_refreshes WHERE is_active=1"
        ).fetchone()["id"]
    assert (refresh["added_count"], refresh["changed_count"], refresh["retired_count"]) == (1, 1, 1)
    assert changes == {("A", "changed"), ("B", "retired"), ("C", "added")}
    assert active == second_id

