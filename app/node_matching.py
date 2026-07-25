import json

from app.node_reference import normalize_node_id, utcnow


def _distinct_crr_ids(conn):
    rows = conn.execute(
        """SELECT source_node value FROM report_records WHERE source_node IS NOT NULL
        UNION SELECT sink_node FROM report_records WHERE sink_node IS NOT NULL
        UNION SELECT node_id FROM report_records WHERE node_id IS NOT NULL"""
    )
    return sorted(row["value"] for row in rows if row["value"])


def _candidates(conn, snapshot_id):
    exact, normalized = {}, {}
    for row in conn.execute(
        "SELECT node_id,normalized_id,latitude,longitude FROM node_reference WHERE snapshot_id=?",
        (snapshot_id,),
    ):
        item = dict(row)
        exact.setdefault(row["node_id"], []).append(item)
        normalized.setdefault(row["normalized_id"], []).append(item)
    aliases_exact, aliases_normalized = {}, {}
    for row in conn.execute(
        """SELECT alias_id,normalized_alias,target_node_id,method,source,evidence_json
        FROM node_aliases WHERE snapshot_id IS NULL OR snapshot_id=?""", (snapshot_id,)
    ):
        item = dict(row)
        aliases_exact.setdefault(row["alias_id"], []).append(item)
        aliases_normalized.setdefault(row["normalized_alias"], []).append(item)
    return exact, normalized, aliases_exact, aliases_normalized


def classify(identifier, indexes):
    exact, normalized, aliases_exact, aliases_normalized = indexes
    key = normalize_node_id(identifier)
    candidates, method, confidence, evidence = exact.get(identifier, []), "exact", 1.0, {}
    if not candidates:
        candidates, method, confidence = normalized.get(key, []), "normalized", 0.95
    if not candidates:
        edges = aliases_exact.get(identifier, [])
        method, confidence = "alias_exact", 0.9
        if not edges:
            edges = aliases_normalized.get(key, [])
            method, confidence = "alias_normalized", 0.8
        targets = sorted({edge["target_node_id"] for edge in edges})
        candidates = [item for target in targets for item in exact.get(target, [])]
        evidence = {"alias_edges": edges}
    unique = {
        (item["node_id"], item.get("latitude"), item.get("longitude")): item
        for item in candidates
    }
    if len(unique) == 1:
        matched = next(iter(unique.values()))["node_id"]
        return {
            "status": "matched", "method": method, "matched_node_id": matched,
            "confidence": confidence, "candidates": list(unique.values()), "evidence": evidence,
        }
    if len(unique) > 1 or candidates:
        return {
            "status": "ambiguous", "method": method, "matched_node_id": None,
            "confidence": None, "candidates": list(unique.values()) or candidates,
            "evidence": evidence,
        }
    return {
        "status": "unmatched", "method": "none", "matched_node_id": None,
        "confidence": None, "candidates": [], "evidence": evidence,
    }


def run_matching(conn, snapshot_id: int | None = None) -> int:
    if snapshot_id is None:
        active = conn.execute(
            "SELECT id FROM node_reference_refreshes WHERE is_active=1"
        ).fetchone()
        if not active:
            raise ValueError("No active node-reference snapshot")
        snapshot_id = active["id"]
    cursor = conn.execute(
        "INSERT INTO node_match_runs(snapshot_id,started_at,status) VALUES(?,?,'running')",
        (snapshot_id, utcnow()),
    )
    run_id = cursor.lastrowid
    try:
        identifiers, counts = _distinct_crr_ids(conn), {"matched": 0, "ambiguous": 0, "unmatched": 0}
        indexes = _candidates(conn, snapshot_id)
        for identifier in identifiers:
            result = classify(identifier, indexes)
            counts[result["status"]] += 1
            conn.execute(
                """INSERT INTO node_match_results
                (run_id,original_id,normalized_id,status,method,matched_node_id,
                 confidence,candidates_json,evidence_json)
                VALUES(?,?,?,?,?,?,?,?,?)""",
                (run_id, identifier, normalize_node_id(identifier), result["status"],
                 result["method"], result["matched_node_id"], result["confidence"],
                 json.dumps(result["candidates"], sort_keys=True),
                 json.dumps(result["evidence"], sort_keys=True)),
            )
        conn.execute(
            """UPDATE node_match_runs SET completed_at=?,status='success',
            identifier_count=?,matched_count=?,ambiguous_count=?,unmatched_count=?
            WHERE id=?""",
            (utcnow(), len(identifiers), counts["matched"], counts["ambiguous"],
             counts["unmatched"], run_id),
        )
    except Exception as exc:
        conn.execute(
            "UPDATE node_match_runs SET completed_at=?,status='error',error=? WHERE id=?",
            (utcnow(), str(exc), run_id),
        )
        raise
    return run_id
