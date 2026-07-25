import json
from dataclasses import dataclass
from datetime import datetime


SOURCE_KEYS = ("SOURCE", "SOURCE_APNODE", "SOURCE_NODE", "SOURCE_PNODE")
SINK_KEYS = ("SINK", "SINK_APNODE", "SINK_NODE", "SINK_PNODE")
NODE_KEYS = ("NODE", "NODE_ID", "APNODE_ID", "PNODE", "RESOURCE_NAME")
START_KEYS = (
    "START_DATE_TIME", "START_DATE_GMT", "START_DATE", "STARTDATETIME",
    "INTERVAL_START_GMT", "INTERVALSTARTTIME_GMT",
)
END_KEYS = (
    "END_DATE_TIME", "END_DATE_GMT", "END_DATE", "ENDDATETIME",
    "INTERVAL_END_GMT", "INTERVALENDTIME_GMT",
)
METRIC_KEYS = (
    "APNODE_ID_PRICE", "ON_MW", "OFF_MW", "MW", "CRR_MW", "AWARD_MW", "MCP", "CLEARING_PRICE",
    "MARKET_CLEARING_PRICE", "BID_PRICE",
)


def first(row, keys):
    for key in keys:
        value = row.get(key)
        if value not in (None, ""):
            return value
    return None


def number(value):
    try:
        return float(str(value).replace(",", ""))
    except (TypeError, ValueError):
        return None


def normalize(row: dict, report_type: str, source_file: str, row_number: int) -> dict:
    metric_name = next((key for key in METRIC_KEYS if row.get(key) not in (None, "")), None)
    return {
        "report_type": report_type,
        "source_file": source_file,
        "row_number": row_number,
        "interval_start": first(row, START_KEYS),
        "interval_end": first(row, END_KEYS),
        "source_node": first(row, SOURCE_KEYS),
        "sink_node": first(row, SINK_KEYS),
        "node_id": first(row, NODE_KEYS),
        "metric_value": number(row.get(metric_name)) if metric_name else None,
        "metric_name": metric_name,
        "raw_json": json.dumps(row, sort_keys=True),
    }
