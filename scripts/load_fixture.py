from pathlib import Path

from app.config import DB_PATH
from app.db import connect
from app.ingestion import ingest_bytes, import_geolocations

fixture = Path("tests/fixtures/crr_inventory_sample.csv")
with connect(DB_PATH) as conn:
    run_id = ingest_bytes(
        conn, "CRR_INVENTORY", "2026-01-01", "2026-01-01",
        "fixture://tests/fixtures/crr_inventory_sample.csv",
        fixture.read_bytes(), "text/csv", str(fixture),
    )
    count, warnings = import_geolocations(conn)
print(f"Loaded run {run_id}; imported {count} locations; warnings={warnings}")

