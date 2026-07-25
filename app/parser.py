import csv
import io
import re
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass
from pathlib import Path


@dataclass
class ParsedFile:
    name: str
    rows: list[dict[str, str]]
    warnings: list[str]


def clean_key(value: str) -> str:
    return re.sub(r"_+", "_", re.sub(r"[^A-Z0-9]+", "_", value.strip().upper())).strip("_")


def parse_csv(data: bytes, name: str = "response.csv") -> ParsedFile:
    text = data.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    warnings = []
    if not reader.fieldnames:
        return ParsedFile(name, [], ["CSV has no header"])
    normalized = [clean_key(field or "") for field in reader.fieldnames]
    if len(set(normalized)) != len(normalized):
        warnings.append("Normalized CSV column names are not unique; later values may overwrite earlier ones")
    rows = []
    for raw in reader:
        rows.append({clean_key(k or ""): (v or "").strip() for k, v in raw.items()})
    return ParsedFile(name, rows, warnings)


def parse_xml(data: bytes, name: str = "response.xml") -> ParsedFile:
    root = ET.fromstring(data)
    rows = []
    for element in root.iter():
        children = list(element)
        if children and all(not list(child) for child in children):
            row = {clean_key(child.tag.split("}")[-1]): (child.text or "").strip() for child in children}
            if len(row) >= 2:
                rows.append(row)
    # OASIS error responses are XML and must not be mistaken for report rows.
    errors = [r for r in rows if "ERR_CODE" in r or "ERROR_CODE" in r]
    if errors:
        detail = errors[0].get("ERR_DESC") or errors[0].get("ERROR_DESC") or str(errors[0])
        raise ValueError(f"OASIS error response: {detail}")
    if not rows:
        return ParsedFile(name, [], ["XML contained no tabular leaf records"])
    return ParsedFile(name, rows, [])


def parse_payload(data: bytes, content_type: str = "", name: str = "response") -> list[ParsedFile]:
    if data[:4] == b"PK\x03\x04" or "zip" in content_type.lower():
        parsed = []
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            for member in archive.infolist():
                if member.is_dir():
                    continue
                body = archive.read(member)
                suffix = Path(member.filename).suffix.lower()
                if suffix == ".csv":
                    parsed.append(parse_csv(body, member.filename))
                elif suffix == ".xml":
                    parsed.append(parse_xml(body, member.filename))
        if not parsed:
            raise ValueError("ZIP contained no supported CSV or XML files")
        return parsed
    stripped = data.lstrip()
    if stripped.startswith(b"<") or "xml" in content_type.lower():
        return [parse_xml(data, name)]
    return [parse_csv(data, name)]

