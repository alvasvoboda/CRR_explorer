import csv
import io
import json
from contextlib import asynccontextmanager
from datetime import date

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.config import DB_PATH, REFERENCE_FILE, ROOT
from app.db import connect, row_dict
from app.ingestion import fetch_report, import_geolocations
from app.node_matching import run_matching
from app.node_reference import import_snapshot, refresh_price_map
from app.reports import REPORTS


@asynccontextmanager
async def lifespan(_app: FastAPI):
    with connect(DB_PATH) as conn:
        if REFERENCE_FILE.exists():
            import_geolocations(conn)
    yield


app = FastAPI(title="CAISO CRR Explorer", version="0.1.0", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=ROOT / "app" / "static"), name="static")
templates = Jinja2Templates(directory=ROOT / "app" / "templates")


def filters(report_type=None, node=None, start=None, end=None):
    clauses, params = [], []
    if report_type:
        clauses.append("r.report_type=?")
        params.append(report_type)
    if node:
        clauses.append("(r.source_node LIKE ? OR r.sink_node LIKE ? OR r.node_id LIKE ?)")
        params.extend([f"%{node}%"] * 3)
    if start:
        clauses.append("COALESCE(r.interval_start,'') >= ?")
        params.append(start)
    if end:
        clauses.append("COALESCE(r.interval_start,'') <= ?")
        params.append(end + "T99")
    return (" WHERE " + " AND ".join(clauses)) if clauses else "", params


def record_filter_clauses(report_type="", node="", start="", end="", metric=""):
    where, params = filters(report_type, node, start, end)
    clauses = [where.removeprefix(" WHERE ")] if where else []
    if metric:
        clauses.append("r.metric_name=?")
        params.append(metric)
    return clauses, params


def data_filters(report_type="", node="", start="", end="", run_id="", mapping=""):
    where, params = filters(report_type, node, start, end)
    clauses = [where.removeprefix(" WHERE ")] if where else []
    if run_id:
        clauses.append("r.run_id=?")
        params.append(int(run_id))
    if mapping == "mapped":
        clauses.append(
            "((r.source_node IS NOT NULL AND gs.node_id IS NOT NULL AND gt.node_id IS NOT NULL) "
            "OR (r.node_id IS NOT NULL AND gn.node_id IS NOT NULL))"
        )
    elif mapping == "unmapped":
        clauses.append(
            "NOT ((r.source_node IS NOT NULL AND gs.node_id IS NOT NULL AND gt.node_id IS NOT NULL) "
            "OR (r.node_id IS NOT NULL AND gn.node_id IS NOT NULL))"
        )
    return (" WHERE " + " AND ".join(clauses)) if clauses else "", params


@app.get("/", response_class=HTMLResponse)
def index(request: Request, report_type: str = "", node: str = "", start: str = "", end: str = ""):
    where, params = filters(report_type, node, start, end)
    with connect(DB_PATH) as conn:
        records = [dict(row) for row in conn.execute(
            """SELECT r.*, gs.latitude source_lat,gs.longitude source_lon,
               gt.latitude sink_lat,gt.longitude sink_lon,
               gn.latitude node_lat,gn.longitude node_lon
               FROM report_records r
               LEFT JOIN node_geolocations gs ON gs.node_id=r.source_node
               LEFT JOIN node_geolocations gt ON gt.node_id=r.sink_node
               LEFT JOIN node_geolocations gn ON gn.node_id=r.node_id"""
            + where + " ORDER BY r.id DESC LIMIT 500", params
        )]
        runs = [row_dict(row) for row in conn.execute(
            "SELECT * FROM ingestion_runs ORDER BY id DESC LIMIT 30"
        )]
    for record in records:
        record["raw"] = json.loads(record.pop("raw_json"))
    return templates.TemplateResponse(request, "index.html", {
        "reports": REPORTS, "records": records, "runs": runs,
        "selected_report": report_type, "node": node, "start": start, "end": end,
    })


@app.get("/data", response_class=HTMLResponse)
def data_browser(
    request: Request, report_type: str = "", node: str = "", start: str = "",
    end: str = "", run_id: str = "", mapping: str = "", page: int = 1,
):
    page = max(1, page)
    page_size = 100
    where, params = data_filters(report_type, node, start, end, run_id, mapping)
    joins = """ FROM report_records r
        LEFT JOIN node_geolocations gs ON gs.node_id=r.source_node
        LEFT JOIN node_geolocations gt ON gt.node_id=r.sink_node
        LEFT JOIN node_geolocations gn ON gn.node_id=r.node_id"""
    with connect(DB_PATH) as conn:
        total = conn.execute("SELECT COUNT(*)" + joins + where, params).fetchone()[0]
        records = [dict(row) for row in conn.execute(
            """SELECT r.*, gs.node_id source_mapped,gt.node_id sink_mapped,
               gn.node_id node_mapped""" + joins + where +
            " ORDER BY r.id DESC LIMIT ? OFFSET ?",
            [*params, page_size, (page - 1) * page_size],
        )]
        stats = dict(conn.execute(
            """SELECT COUNT(*) records,COUNT(DISTINCT report_type) reports,
               COUNT(DISTINCT run_id) runs,COUNT(DISTINCT COALESCE(node_id,source_node,sink_node)) nodes
               FROM report_records"""
        ).fetchone())
        run_options = [dict(row) for row in conn.execute(
            "SELECT id,report_type,start_date,end_date,status,row_count FROM ingestion_runs ORDER BY id DESC"
        )]
    for record in records:
        record["raw"] = json.loads(record.pop("raw_json"))
        record["is_mapped"] = bool(
            (record["source_node"] and record["source_mapped"] and record["sink_mapped"])
            or (record["node_id"] and record["node_mapped"])
        )
    pages = max(1, (total + page_size - 1) // page_size)
    return templates.TemplateResponse(request, "data.html", {
        "reports": REPORTS, "records": records, "stats": stats, "runs": run_options,
        "total": total, "page": page, "pages": pages, "page_size": page_size,
        "selected_report": report_type, "node": node, "start": start, "end": end,
        "run_id": run_id, "mapping": mapping,
    })


@app.get("/mapping", response_class=HTMLResponse)
def mapping_browser(
    request: Request, status: str = "", method: str = "", q: str = "",
    run_id: str = "", page: int = 1,
):
    page, page_size = max(1, page), 100
    with connect(DB_PATH) as conn:
        snapshots = [dict(row) for row in conn.execute(
            "SELECT * FROM node_reference_refreshes ORDER BY id DESC LIMIT 25"
        )]
        match_runs = [dict(row) for row in conn.execute(
            "SELECT * FROM node_match_runs ORDER BY id DESC LIMIT 25"
        )]
        selected_run = int(run_id) if run_id else (
            match_runs[0]["id"] if match_runs else None
        )
        clauses, params = [], []
        if selected_run:
            clauses.append("mr.run_id=?")
            params.append(selected_run)
        else:
            clauses.append("1=0")
        if status:
            clauses.append("mr.status=?")
            params.append(status)
        if method:
            clauses.append("mr.method=?")
            params.append(method)
        if q:
            clauses.append("(mr.original_id LIKE ? OR mr.matched_node_id LIKE ?)")
            params.extend([f"%{q}%", f"%{q}%"])
        where = " WHERE " + " AND ".join(clauses)
        total = conn.execute(
            "SELECT COUNT(*) FROM node_match_results mr" + where, params
        ).fetchone()[0]
        results = [dict(row) for row in conn.execute(
            """SELECT mr.*,nr.latitude,nr.longitude,nr.node_type,nr.region
            FROM node_match_results mr
            LEFT JOIN node_match_runs mrun ON mrun.id=mr.run_id
            LEFT JOIN node_reference nr ON nr.snapshot_id=mrun.snapshot_id
              AND nr.node_id=mr.matched_node_id""" + where +
            " GROUP BY mr.id ORDER BY mr.status,mr.original_id LIMIT ? OFFSET ?",
            [*params, page_size, (page - 1) * page_size],
        )]
        changes = [dict(row) for row in conn.execute(
            """SELECT c.* FROM node_reference_changes c
            JOIN node_reference_refreshes s ON s.id=c.snapshot_id
            WHERE s.is_active=1 ORDER BY c.id DESC LIMIT 100"""
        )]
        methods = [
            row[0] for row in conn.execute(
                "SELECT DISTINCT method FROM node_match_results ORDER BY method"
            )
        ]
    for snapshot in snapshots:
        snapshot["warnings"] = json.loads(snapshot.pop("warnings_json") or "[]")
    for result in results:
        result["candidates"] = json.loads(result.pop("candidates_json") or "[]")
        result["evidence"] = json.loads(result.pop("evidence_json") or "{}")
    pages = max(1, (total + page_size - 1) // page_size)
    return templates.TemplateResponse(request, "mapping.html", {
        "snapshots": snapshots, "match_runs": match_runs, "selected_run": selected_run,
        "results": results, "changes": changes, "methods": methods, "total": total,
        "page": page, "pages": pages, "page_size": page_size,
        "status": status, "method": method, "q": q,
    })


@app.post("/mapping/import-local")
def mapping_import_local():
    try:
        with connect(DB_PATH) as conn:
            snapshot_id = import_snapshot(
                conn, REFERENCE_FILE.read_bytes(), "csv_import",
                f"repo://{REFERENCE_FILE.relative_to(ROOT)}",
                str(REFERENCE_FILE.relative_to(ROOT)),
            )
            snapshot = conn.execute(
                "SELECT status,error FROM node_reference_refreshes WHERE id=?",
                (snapshot_id,),
            ).fetchone()
        if snapshot["status"] == "error":
            raise ValueError(snapshot["error"])
        return RedirectResponse(
            f"/mapping?notice=Imported+local+reference+snapshot+{snapshot_id}", status_code=303
        )
    except Exception as exc:
        return RedirectResponse(f"/mapping?error={str(exc)[:300]}", status_code=303)


@app.post("/mapping/refresh")
def mapping_refresh():
    try:
        with connect(DB_PATH) as conn:
            snapshot_id = refresh_price_map(conn)
            snapshot = conn.execute(
                "SELECT status,error,node_count FROM node_reference_refreshes WHERE id=?",
                (snapshot_id,),
            ).fetchone()
        if snapshot["status"] == "error":
            raise ValueError(snapshot["error"])
        return RedirectResponse(
            f"/mapping?notice=Refreshed+snapshot+{snapshot_id}+with+{snapshot['node_count']}+nodes",
            status_code=303,
        )
    except Exception as exc:
        return RedirectResponse(f"/mapping?error={str(exc)[:300]}", status_code=303)


@app.post("/mapping/run")
def mapping_run():
    try:
        with connect(DB_PATH) as conn:
            match_run_id = run_matching(conn)
        return RedirectResponse(
            f"/mapping?run_id={match_run_id}&notice=Matching+run+completed", status_code=303
        )
    except Exception as exc:
        return RedirectResponse(f"/mapping?error={str(exc)[:300]}", status_code=303)


@app.get("/mapping/export.csv")
def mapping_export(run_id: int, status: str = "", method: str = "", q: str = ""):
    clauses, params = ["run_id=?"], [run_id]
    if status:
        clauses.append("status=?")
        params.append(status)
    if method:
        clauses.append("method=?")
        params.append(method)
    if q:
        clauses.append("(original_id LIKE ? OR matched_node_id LIKE ?)")
        params.extend([f"%{q}%", f"%{q}%"])
    with connect(DB_PATH) as conn:
        rows = conn.execute(
            """SELECT original_id,normalized_id,status,method,matched_node_id,
            confidence,candidates_json,evidence_json FROM node_match_results WHERE """
            + " AND ".join(clauses) + " ORDER BY status,original_id", params
        ).fetchall()
    output = io.StringIO()
    fields = [
        "original_id", "normalized_id", "status", "method", "matched_node_id",
        "confidence", "candidates_json", "evidence_json",
    ]
    writer = csv.DictWriter(output, fieldnames=fields)
    writer.writeheader()
    writer.writerows(dict(row) for row in rows)
    return StreamingResponse(iter([output.getvalue()]), media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=node_match_results.csv"})


@app.get("/map", response_class=HTMLResponse)
def persistent_map(
    request: Request, report_type: str = "", node: str = "", start: str = "",
    end: str = "", metric: str = "", run_id: str = "",
):
    with connect(DB_PATH) as conn:
        match_runs = [dict(row) for row in conn.execute(
            "SELECT * FROM node_match_runs WHERE status='success' ORDER BY id DESC LIMIT 25"
        )]
        selected_run = int(run_id) if run_id else (
            match_runs[0]["id"] if match_runs else None
        )
        metrics = [
            row[0] for row in conn.execute(
                "SELECT DISTINCT metric_name FROM report_records "
                "WHERE metric_name IS NOT NULL ORDER BY metric_name"
            )
        ]
        selected_summary = next(
            (run for run in match_runs if run["id"] == selected_run), None
        )
    return templates.TemplateResponse(request, "map.html", {
        "reports": REPORTS, "match_runs": match_runs, "selected_run": selected_run,
        "summary": selected_summary, "metrics": metrics, "metric": metric,
        "selected_report": report_type, "node": node, "start": start, "end": end,
    })


@app.get("/api/mapping-map")
def persistent_map_data(
    report_type: str = "", node: str = "", start: str = "", end: str = "",
    metric: str = "", run_id: str = "",
):
    clauses, params = record_filter_clauses(report_type, node, start, end, metric)
    with connect(DB_PATH) as conn:
        if run_id:
            selected_run = int(run_id)
        else:
            latest = conn.execute(
                "SELECT id FROM node_match_runs WHERE status='success' ORDER BY id DESC LIMIT 1"
            ).fetchone()
            if not latest:
                return {"features": [], "review": [], "counts": {
                    "mapped_records": 0, "ambiguous_records": 0, "unmatched_records": 0,
                }, "scanned": 0, "run_id": None}
            selected_run = latest["id"]
        clauses.insert(0, "1=1")
        where = " WHERE " + " AND ".join(clauses)
        sql = """SELECT r.id,r.report_type,r.interval_start,r.interval_end,
            r.source_node,r.sink_node,r.node_id,r.metric_name,r.metric_value,
            ms.status source_status,ms.method source_method,ms.matched_node_id source_matched,
            ms.confidence source_confidence,
            mts.status sink_status,mts.method sink_method,mts.matched_node_id sink_matched,
            mts.confidence sink_confidence,
            mn.status node_status,mn.method node_method,mn.matched_node_id node_matched,
            mn.confidence node_confidence,
            nrs.latitude source_lat,nrs.longitude source_lon,
            nrt.latitude sink_lat,nrt.longitude sink_lon,
            nrn.latitude node_lat,nrn.longitude node_lon,
            nrn.node_type node_type,nrn.region node_region
            FROM report_records r
            JOIN node_match_runs mrun ON mrun.id=?
            LEFT JOIN node_match_results ms
              ON ms.run_id=mrun.id AND ms.original_id=r.source_node
            LEFT JOIN node_match_results mts
              ON mts.run_id=mrun.id AND mts.original_id=r.sink_node
            LEFT JOIN node_match_results mn
              ON mn.run_id=mrun.id AND mn.original_id=r.node_id
            LEFT JOIN node_reference nrs
              ON nrs.snapshot_id=mrun.snapshot_id AND nrs.node_id=ms.matched_node_id
            LEFT JOIN node_reference nrt
              ON nrt.snapshot_id=mrun.snapshot_id AND nrt.node_id=mts.matched_node_id
            LEFT JOIN node_reference nrn
              ON nrn.snapshot_id=mrun.snapshot_id AND nrn.node_id=mn.matched_node_id"""
        rows = [dict(row) for row in conn.execute(
            sql + where + " GROUP BY r.id ORDER BY r.id DESC LIMIT 10000",
            [selected_run, *params],
        )]
    features, review, counts = [], [], {
        "mapped_records": 0, "ambiguous_records": 0, "unmatched_records": 0,
    }
    seen_review = set()
    for row in rows:
        if (
            row["source_status"] == "matched" and row["sink_status"] == "matched"
            and row["source_lat"] is not None and row["sink_lat"] is not None
        ):
            features.append({"kind": "path", **row})
            counts["mapped_records"] += 1
            continue
        if row["node_status"] == "matched" and row["node_lat"] is not None:
            features.append({"kind": "node", **row})
            counts["mapped_records"] += 1
            continue
        statuses = [
            (row["source_node"], row["source_status"], row["source_method"]),
            (row["sink_node"], row["sink_status"], row["sink_method"]),
            (row["node_id"], row["node_status"], row["node_method"]),
        ]
        record_status = "ambiguous" if any(item[1] == "ambiguous" for item in statuses) else "unmatched"
        counts[f"{record_status}_records"] += 1
        for identifier, match_status, match_method in statuses:
            key = (identifier, match_status)
            if identifier and match_status != "matched" and key not in seen_review:
                seen_review.add(key)
                review.append({
                    "identifier": identifier, "status": match_status or "unmatched",
                    "method": match_method or "none", "record_id": row["id"],
                })
    return {
        "features": features, "review": review, "counts": counts,
        "scanned": len(rows), "run_id": selected_run,
    }


@app.get("/map/export.csv")
def persistent_map_export(
    report_type: str = "", node: str = "", start: str = "", end: str = "",
    metric: str = "", run_id: str = "",
):
    data = persistent_map_data(report_type, node, start, end, metric, run_id)
    output = io.StringIO()
    fields = [
        "row_type", "record_id", "report_type", "interval_start", "original_source",
        "resolved_source", "source_method", "original_sink", "resolved_sink",
        "sink_method", "original_node", "resolved_node", "node_method",
        "metric_name", "metric_value", "review_status",
    ]
    writer = csv.DictWriter(output, fieldnames=fields)
    writer.writeheader()
    for item in data["features"]:
        writer.writerow({
            "row_type": item["kind"], "record_id": item["id"],
            "report_type": item["report_type"], "interval_start": item["interval_start"],
            "original_source": item["source_node"], "resolved_source": item["source_matched"],
            "source_method": item["source_method"], "original_sink": item["sink_node"],
            "resolved_sink": item["sink_matched"], "sink_method": item["sink_method"],
            "original_node": item["node_id"], "resolved_node": item["node_matched"],
            "node_method": item["node_method"], "metric_name": item["metric_name"],
            "metric_value": item["metric_value"], "review_status": "matched",
        })
    for item in data["review"]:
        writer.writerow({
            "row_type": "review_identifier", "record_id": item["record_id"],
            "original_node": item["identifier"], "node_method": item["method"],
            "review_status": item["status"],
        })
    return StreamingResponse(iter([output.getvalue()]), media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=mapped_crr_review.csv"})


@app.post("/ingest")
def ingest(report_type: str = Form(...), start: date = Form(...), end: date = Form(...)):
    try:
        fetch_report(DB_PATH, report_type, start, end)
        return RedirectResponse("/?notice=Ingestion+completed", status_code=303)
    except Exception as exc:
        return RedirectResponse(f"/?error={str(exc)[:300]}", status_code=303)


@app.post("/geolocations/import")
def import_locations():
    with connect(DB_PATH) as conn:
        count, warnings = import_geolocations(conn)
    message = f"Imported {count} locations"
    if warnings:
        message += f" with {len(warnings)} warnings"
    return RedirectResponse(f"/?notice={message}", status_code=303)


@app.get("/api/map")
def map_data(report_type: str = "", node: str = "", start: str = "", end: str = ""):
    where, params = filters(report_type, node, start, end)
    sql = """SELECT r.id,r.report_type,r.interval_start,r.source_node,r.sink_node,r.node_id,
        r.metric_value,r.metric_name,gs.latitude source_lat,gs.longitude source_lon,
        gt.latitude sink_lat,gt.longitude sink_lon,gn.latitude node_lat,gn.longitude node_lon
        FROM report_records r
        LEFT JOIN node_geolocations gs ON gs.node_id=r.source_node
        LEFT JOIN node_geolocations gt ON gt.node_id=r.sink_node
        LEFT JOIN node_geolocations gn ON gn.node_id=r.node_id""" + where + " LIMIT 5000"
    with connect(DB_PATH) as conn:
        rows = [dict(row) for row in conn.execute(sql, params)]
    features, unmapped = [], []
    for row in rows:
        if row["source_node"] and row["sink_node"] and row["source_lat"] is not None and row["sink_lat"] is not None:
            features.append({"kind": "path", **row})
        elif row["node_id"] and row["node_lat"] is not None:
            features.append({"kind": "node", **row})
        else:
            missing = [value for value in (row["source_node"], row["sink_node"], row["node_id"]) if value]
            unmapped.append({"id": row["id"], "identifiers": missing, "report_type": row["report_type"]})
    return {"features": features, "unmapped": unmapped, "scanned": len(rows)}


@app.get("/export.csv")
def export_csv(
    report_type: str = "", node: str = "", start: str = "", end: str = "",
    run_id: str = "", mapping: str = "",
):
    where, params = data_filters(report_type, node, start, end, run_id, mapping)
    with connect(DB_PATH) as conn:
        rows = conn.execute(
            "SELECT r.report_type,r.interval_start,r.interval_end,r.source_node,r.sink_node,r.node_id,"
            "r.metric_name,r.metric_value,r.source_file,r.row_number,r.raw_json FROM report_records r "
            "LEFT JOIN node_geolocations gs ON gs.node_id=r.source_node "
            "LEFT JOIN node_geolocations gt ON gt.node_id=r.sink_node "
            "LEFT JOIN node_geolocations gn ON gn.node_id=r.node_id"
            + where + " ORDER BY r.id", params
        ).fetchall()
    output = io.StringIO()
    fieldnames = list(rows[0].keys()) if rows else [
        "report_type", "interval_start", "interval_end", "source_node", "sink_node",
        "node_id", "metric_name", "metric_value", "source_file", "row_number", "raw_json",
    ]
    writer = csv.DictWriter(output, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(dict(row) for row in rows)
    return StreamingResponse(iter([output.getvalue()]), media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=crr_export.csv"})


@app.get("/health")
def health():
    return {"status": "ok"}
