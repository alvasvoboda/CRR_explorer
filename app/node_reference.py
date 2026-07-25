import csv
import hashlib
import io
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import httpx

from app.config import NODE_RAW_DIR, PRICE_MAP_URL, ROOT


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def normalize_node_id(value: str) -> str:
    """Conservative comparison key; never sufficient when it collides."""
    return re.sub(r"[^A-Z0-9]", "", (value or "").strip().upper())


def extract_price_map_nodes(payload: dict) -> tuple[list[dict], list[str]]:
    warnings = []
    grouped: dict[str, list[dict]] = {}
    levels = payload.get("l")
    if not isinstance(levels, list):
        raise ValueError("Price-map payload has no list-valued 'l' levels")
    for level_index, level in enumerate(levels):
        markers = level.get("m", []) if isinstance(level, dict) else []
        if not isinstance(markers, list):
            warnings.append(f"Level {level_index}: markers are not a list")
            continue
        for marker in markers:
            if not isinstance(marker, dict) or marker.get("t") != "Node":
                continue
            node_id, coords = marker.get("n"), marker.get("c")
            if not node_id or not isinstance(coords, list) or len(coords) < 2:
                warnings.append(f"Level {level_index}: skipped node with missing ID/coordinates")
                continue
            try:
                lat, lon = float(coords[0]), float(coords[1])
                if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                    raise ValueError
            except (TypeError, ValueError):
                warnings.append(f"{node_id}: invalid coordinates")
                continue
            item = {
                "node_id": str(node_id).strip(),
                "normalized_id": normalize_node_id(str(node_id)),
                "latitude": lat, "longitude": lon,
                "node_type": marker.get("p"), "region": marker.get("a"),
                "raw_json": json.dumps(marker, sort_keys=True),
            }
            key = item["node_id"]
            grouped.setdefault(key, [])
            if not any(
                existing["latitude"] == lat and existing["longitude"] == lon
                for existing in grouped[key]
            ):
                grouped[key].append(item)
    nodes = [item for values in grouped.values() for item in values]
    if not nodes:
        raise ValueError("Price-map payload produced no valid nodes")
    return nodes, warnings


def parse_node_csv(data: bytes) -> tuple[list[dict], list[str]]:
    rows, warnings = [], []
    reader = csv.DictReader(io.StringIO(data.decode("utf-8-sig", errors="replace")))
    required = {"node_id", "latitude", "longitude"}
    if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
        raise ValueError("Node CSV requires node_id, latitude, and longitude columns")
    for line, raw in enumerate(reader, 2):
        node_id = (raw.get("node_id") or "").strip()
        try:
            lat, lon = float(raw["latitude"]), float(raw["longitude"])
            if not node_id or not (-90 <= lat <= 90 and -180 <= lon <= 180):
                raise ValueError
        except (TypeError, ValueError):
            warnings.append(f"Line {line}: invalid node ID or coordinates")
            continue
        rows.append({
            "node_id": node_id, "normalized_id": normalize_node_id(node_id),
            "latitude": lat, "longitude": lon, "node_type": raw.get("node_type"),
            "region": raw.get("region"), "raw_json": json.dumps(raw, sort_keys=True),
        })
    if not rows:
        raise ValueError("Node CSV produced no valid nodes")
    return rows, warnings


def _snapshot_rows(conn, snapshot_id):
    rows = conn.execute(
        "SELECT node_id,latitude,longitude,node_type,region FROM node_reference WHERE snapshot_id=?",
        (snapshot_id,),
    )
    return {row["node_id"]: dict(row) for row in rows}


def import_snapshot(conn, data: bytes, source_type: str, source_url: str,
                    raw_path: str | None = None) -> int:
    checksum = hashlib.sha256(data).hexdigest()
    cursor = conn.execute(
        """INSERT INTO node_reference_refreshes
        (source_type,source_url,fetched_at,status,raw_path,checksum)
        VALUES(?,?,?,'parsing',?,?)""",
        (source_type, source_url, utcnow(), raw_path, checksum),
    )
    snapshot_id = cursor.lastrowid
    try:
        if source_type == "price_map_json":
            nodes, warnings = extract_price_map_nodes(json.loads(data))
        elif source_type == "csv_import":
            nodes, warnings = parse_node_csv(data)
        else:
            raise ValueError(f"Unsupported node source type: {source_type}")
        previous = conn.execute(
            "SELECT id FROM node_reference_refreshes WHERE is_active=1 ORDER BY id DESC LIMIT 1"
        ).fetchone()
        prior = _snapshot_rows(conn, previous["id"]) if previous else {}
        current, conflicts = {}, set()
        for node in nodes:
            key = node["node_id"]
            if key in current and (
                current[key]["latitude"], current[key]["longitude"]
            ) != (node["latitude"], node["longitude"]):
                conflicts.add(key)
            current[key] = node
            conn.execute(
                """INSERT OR IGNORE INTO node_reference
                (snapshot_id,node_id,normalized_id,latitude,longitude,node_type,region,raw_json)
                VALUES(:snapshot_id,:node_id,:normalized_id,:latitude,:longitude,
                       :node_type,:region,:raw_json)""",
                {"snapshot_id": snapshot_id, **node},
            )
        added = set(current) - set(prior)
        retired = set(prior) - set(current)
        changed = {
            key for key in set(current) & set(prior)
            if any(current[key].get(field) != prior[key].get(field)
                   for field in ("latitude", "longitude", "node_type", "region"))
        }
        for change_type, keys in (("added", added), ("retired", retired), ("changed", changed)):
            for key in sorted(keys):
                conn.execute(
                    """INSERT INTO node_reference_changes
                    (snapshot_id,node_id,change_type,prior_json,current_json)
                    VALUES(?,?,?,?,?)""",
                    (snapshot_id, key, change_type,
                     json.dumps(prior.get(key), sort_keys=True),
                     json.dumps(current.get(key), sort_keys=True)),
                )
        conn.execute("UPDATE node_reference_refreshes SET is_active=0 WHERE is_active=1")
        conn.execute(
            """UPDATE node_reference_refreshes SET status='success',is_active=1,
            node_count=?,added_count=?,changed_count=?,retired_count=?,conflict_count=?,
            warnings_json=? WHERE id=?""",
            (len(current), len(added), len(changed), len(retired), len(conflicts),
             json.dumps(warnings), snapshot_id),
        )
    except Exception as exc:
        conn.execute(
            "UPDATE node_reference_refreshes SET status='error',error=? WHERE id=?",
            (str(exc), snapshot_id),
        )
    return snapshot_id


def refresh_price_map(conn) -> int:
    NODE_RAW_DIR.mkdir(parents=True, exist_ok=True)
    response = httpx.get(PRICE_MAP_URL, timeout=120, follow_redirects=True)
    response.raise_for_status()
    digest = hashlib.sha256(response.content).hexdigest()[:12]
    filename = f"price_map_{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}_{digest}.json"
    path = NODE_RAW_DIR / filename
    path.write_bytes(response.content)
    return import_snapshot(
        conn, response.content, "price_map_json", PRICE_MAP_URL,
        str(path.relative_to(ROOT)),
    )


def import_alias_csv(conn, data: bytes, source: str, snapshot_id: int | None = None):
    reader = csv.DictReader(io.StringIO(data.decode("utf-8-sig", errors="replace")))
    required = {"alias_id", "target_node_id"}
    if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
        raise ValueError("Alias CSV requires alias_id and target_node_id")
    count = 0
    for line, row in enumerate(reader, 2):
        alias, target = (row.get("alias_id") or "").strip(), (row.get("target_node_id") or "").strip()
        if not alias or not target:
            continue
        conn.execute(
            """INSERT OR IGNORE INTO node_aliases
            (snapshot_id,alias_id,normalized_alias,target_node_id,method,source,evidence_json)
            VALUES(?,?,?,?,?,?,?)""",
            (snapshot_id, alias, normalize_node_id(alias), target,
             row.get("method") or "reference_file", source, json.dumps({"line": line, **row})),
        )
        count += 1
    return count
