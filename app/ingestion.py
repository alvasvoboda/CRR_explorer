import csv
import hashlib
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode

import httpx

from app.config import MAX_OASIS_DAYS, OASIS_BASE_URL, RAW_DIR, REFERENCE_FILE
from app.db import connect
from app.normalize import normalize
from app.parser import parse_payload
from app.reports import REPORTS


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def oasis_timestamp(day: date) -> str:
    return day.strftime("%Y%m%dT00:00-0000")


def chunks(start: date, end: date):
    cursor = start
    while cursor <= end:
        chunk_end = min(end + timedelta(days=1), cursor + timedelta(days=MAX_OASIS_DAYS))
        yield cursor, chunk_end
        cursor = chunk_end


def build_url(report_type: str, start: date, end_exclusive: date) -> str:
    definition = REPORTS[report_type]
    params = {
        ("groupid" if definition.endpoint == "group" else "queryname"): definition.query_name,
        "startdatetime": oasis_timestamp(start),
        "enddatetime": oasis_timestamp(end_exclusive),
        "version": definition.version,
        "resultformat": 6,
    }
    params.update(dict(definition.parameters))
    endpoint = OASIS_BASE_URL.replace("SingleZip", "GroupZip") if definition.endpoint == "group" else OASIS_BASE_URL
    return f"{endpoint}?{urlencode(params)}"


def ingest_bytes(conn, report_type: str, start: str, end: str, source_url: str,
                 payload: bytes, content_type: str, raw_path: str | None = None) -> int:
    fetched_at = utcnow()
    cursor = conn.execute(
        """INSERT INTO ingestion_runs
        (report_type,start_date,end_date,source_url,fetched_at,status,raw_path)
        VALUES (?,?,?,?,?,'parsing',?)""",
        (report_type, start, end, source_url, fetched_at, raw_path),
    )
    run_id = cursor.lastrowid
    warnings, count = [], 0
    try:
        for parsed in parse_payload(payload, content_type):
            warnings.extend(parsed.warnings)
            for index, row in enumerate(parsed.rows, 1):
                item = normalize(row, report_type, parsed.name, index)
                conn.execute(
                    """INSERT INTO report_records
                    (run_id,report_type,source_file,row_number,interval_start,interval_end,
                     source_node,sink_node,node_id,metric_value,metric_name,raw_json)
                    VALUES (:run_id,:report_type,:source_file,:row_number,:interval_start,
                     :interval_end,:source_node,:sink_node,:node_id,:metric_value,:metric_name,:raw_json)""",
                    {"run_id": run_id, **item},
                )
                count += 1
        conn.execute(
            "UPDATE ingestion_runs SET status='success',row_count=?,warnings_json=? WHERE id=?",
            (count, json.dumps(warnings), run_id),
        )
    except Exception as exc:
        conn.execute(
            "UPDATE ingestion_runs SET status='error',error=?,warnings_json=? WHERE id=?",
            (str(exc), json.dumps(warnings), run_id),
        )
    return run_id


def fetch_report(db_path, report_type: str, start: date, end: date) -> list[int]:
    if report_type not in REPORTS:
        raise ValueError("Unsupported report type")
    if end < start:
        raise ValueError("End date must not precede start date")
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    run_ids = []
    with connect(db_path) as conn, httpx.Client(timeout=120, follow_redirects=True) as client:
        for chunk_start, chunk_end in chunks(start, end):
            url = build_url(report_type, chunk_start, chunk_end)
            try:
                response = client.get(url)
                response.raise_for_status()
            except Exception as exc:
                cursor = conn.execute(
                    """INSERT INTO ingestion_runs
                    (report_type,start_date,end_date,source_url,fetched_at,status,error)
                    VALUES(?,?,?,?,?,'error',?)""",
                    (report_type, str(chunk_start), str(chunk_end - timedelta(days=1)),
                     url, utcnow(), f"Download failed: {exc}"),
                )
                run_ids.append(cursor.lastrowid)
                continue
            digest = hashlib.sha256(response.content).hexdigest()[:12]
            filename = f"{report_type}_{chunk_start}_{chunk_end}_{digest}.zip"
            path = RAW_DIR / filename
            path.write_bytes(response.content)
            run_ids.append(ingest_bytes(
                conn, report_type, str(chunk_start), str(chunk_end - timedelta(days=1)),
                url, response.content, response.headers.get("content-type", ""), str(path.relative_to(RAW_DIR.parent.parent)),
            ))
    return run_ids


def import_geolocations(conn, path: Path = REFERENCE_FILE) -> tuple[int, list[str]]:
    warnings, count = [], 0
    with path.open(encoding="utf-8-sig", newline="") as handle:
        for line, row in enumerate(csv.DictReader(handle), 2):
            node = (row.get("node_id") or "").strip()
            try:
                lat, lon = float(row.get("latitude", "")), float(row.get("longitude", ""))
                if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                    raise ValueError
            except ValueError:
                warnings.append(f"Line {line}: invalid coordinates")
                continue
            if not node:
                warnings.append(f"Line {line}: missing node_id")
                continue
            conn.execute(
                """INSERT INTO node_geolocations(node_id,name,latitude,longitude,source,notes,imported_at)
                VALUES(?,?,?,?,?,?,?) ON CONFLICT(node_id) DO UPDATE SET
                name=excluded.name,latitude=excluded.latitude,longitude=excluded.longitude,
                source=excluded.source,notes=excluded.notes,imported_at=excluded.imported_at""",
                (node, row.get("name"), lat, lon, row.get("source"), row.get("notes"), utcnow()),
            )
            count += 1
    return count, warnings
