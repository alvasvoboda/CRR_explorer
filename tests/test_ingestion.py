from pathlib import Path

from app.db import connect
from datetime import date

from app.ingestion import build_url, ingest_bytes, import_geolocations


def test_fixture_ingestion_and_mapping(tmp_path):
    db = tmp_path / "test.sqlite3"
    fixture = Path("tests/fixtures/crr_inventory_sample.csv")
    geo = tmp_path / "geo.csv"
    geo.write_text(
        "node_id,name,latitude,longitude,source,notes\n"
        "EXAMPLE_SOURCE,Source,34,-118,test,\n"
        "EXAMPLE_SINK,Sink,37,-122,test,\n",
        encoding="utf-8",
    )
    with connect(db) as conn:
        run_id = ingest_bytes(
            conn, "CRR_INVENTORY", "2026-01-01", "2026-01-01",
            "fixture://sample", fixture.read_bytes(), "text/csv",
        )
        count, warnings = import_geolocations(conn, geo)
        run = conn.execute("SELECT * FROM ingestion_runs WHERE id=?", (run_id,)).fetchone()
        records = conn.execute("SELECT * FROM report_records ORDER BY id").fetchall()
    assert run["status"] == "success"
    assert run["row_count"] == 2
    assert len(records) == 2
    assert records[0]["source_node"] == "EXAMPLE_SOURCE"
    assert records[1]["source_node"] == "UNMAPPED_NODE"
    assert (count, warnings) == (2, [])


def test_error_response_is_recorded(tmp_path):
    db = tmp_path / "error.sqlite3"
    payload = b"<ROOT><ERR><ERR_CODE>1000</ERR_CODE><ERR_DESC>No data</ERR_DESC></ERR></ROOT>"
    with connect(db) as conn:
        run_id = ingest_bytes(
            conn, "CRR_INVENTORY", "2026-01-01", "2026-01-01",
            "https://example.invalid", payload, "application/xml",
        )
        run = conn.execute("SELECT * FROM ingestion_runs WHERE id=?", (run_id,)).fetchone()
    assert run["status"] == "error"
    assert "No data" in run["error"]


def test_report_specific_urls():
    inventory = build_url("CRR_INVENTORY", date(2026, 1, 1), date(2026, 1, 2))
    bids = build_url("PUB_CRR_BID_MONTHLY_GRP", date(2026, 1, 1), date(2026, 1, 2))
    assert "SingleZip?queryname=CRR_INVENTORY" in inventory
    assert "market_name=ALL" in inventory
    assert "GroupZip?groupid=PUB_CRR_BID_MONTHLY_GRP" in bids
