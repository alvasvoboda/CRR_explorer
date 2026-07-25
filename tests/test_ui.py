from pathlib import Path

from fastapi.testclient import TestClient

import app.main as main_module
from app.db import connect
from app.ingestion import ingest_bytes
from app.main import app


def test_downloaded_data_browser_renders():
    with TestClient(app) as client:
        response = client.get("/data")
    assert response.status_code == 200
    assert "Downloaded records" in response.text
    assert "Source row" in response.text


def test_downloaded_data_filters_and_export():
    with TestClient(app) as client:
        page = client.get("/data", params={"mapping": "unmapped", "node": "EXAMPLE"})
        exported = client.get("/export.csv", params={"mapping": "unmapped"})
    assert page.status_code == 200
    assert exported.status_code == 200
    assert exported.headers["content-type"].startswith("text/csv")


def test_mapping_workspace_import_match_and_export(tmp_path, monkeypatch):
    db = tmp_path / "mapping-ui.sqlite3"
    with connect(db) as conn:
        ingest_bytes(
            conn, "CRR_INVENTORY", "2026-01-01", "2026-01-01",
            "fixture://crr", Path("tests/fixtures/crr_inventory_sample.csv").read_bytes(),
            "text/csv",
        )
    monkeypatch.setattr(main_module, "DB_PATH", db)
    with TestClient(app) as client:
        imported = client.post("/mapping/import-local", follow_redirects=False)
        matched = client.post("/mapping/run", follow_redirects=False)
        page = client.get("/mapping")
        exported = client.get("/mapping/export.csv", params={"run_id": 1})
        map_page = client.get("/map")
        map_data = client.get("/api/mapping-map")
        map_export = client.get("/map/export.csv")
    assert imported.status_code == 303
    assert matched.status_code == 303
    assert page.status_code == 200
    assert "Reference snapshots" in page.text
    assert "Match results" in page.text
    assert exported.status_code == 200
    assert "original_id" in exported.text
    assert map_page.status_code == 200
    assert "Persistent reference layer" in map_page.text
    assert map_data.status_code == 200
    assert map_data.json()["counts"]["mapped_records"] == 1
    assert map_export.status_code == 200
    assert "resolved_source" in map_export.text
