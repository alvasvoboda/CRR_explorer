from app.normalize import normalize


def test_normalize_preserves_raw_and_projects_path():
    result = normalize(
        {"SOURCE_APNODE": "A", "SINK_APNODE": "B", "ON_MW": "1,234.5", "EXTRA": "kept"},
        "CRR_INVENTORY", "x.csv", 1,
    )
    assert result["source_node"] == "A"
    assert result["sink_node"] == "B"
    assert result["metric_name"] == "ON_MW"
    assert result["metric_value"] == 1234.5
    assert '"EXTRA": "kept"' in result["raw_json"]

