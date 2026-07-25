import io
import zipfile

import pytest

from app.parser import parse_payload


def test_csv_normalizes_headers():
    parsed = parse_payload(b"Source APNode,Sink APNode,On MW\nA,B,1.5\n", "text/csv")[0]
    assert parsed.rows == [{"SOURCE_APNODE": "A", "SINK_APNODE": "B", "ON_MW": "1.5"}]


def test_zip_parses_csv():
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        archive.writestr("inventory.csv", "SOURCE,SINK,ON_MW\nA,B,2\n")
    parsed = parse_payload(stream.getvalue(), "application/zip")
    assert parsed[0].name == "inventory.csv"
    assert parsed[0].rows[0]["SOURCE"] == "A"


def test_oasis_xml_error_is_explicit():
    payload = b"<ROOT><ERR><ERR_CODE>1000</ERR_CODE><ERR_DESC>No data</ERR_DESC></ERR></ROOT>"
    with pytest.raises(ValueError, match="No data"):
        parse_payload(payload, "application/xml")

