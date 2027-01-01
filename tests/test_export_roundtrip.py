"""Cross-format coverage through the registered exporters."""

import csv
import io
import json

import pytest

from incite.export import FORMATS
from incite.models import Paper


@pytest.fixture
def exported():
    papers = [
        Paper(id="a", title='A, "B"', authors=["Zoë", "李"], year=2025, doi="10.1234/a"),
        Paper(id="b", title="Second", authors=[], journal="Journal", doi="10.1234/b"),
    ]
    options = {"confidences": [0.0, 0.8], "matched_paragraphs": ["first\nsecond", None]}
    csv_text = FORMATS["csv"].export_items(papers, **options)
    records = json.loads(FORMATS["json"].export_items(papers, **options))
    return csv_text, records


def test_optional_metadata_survives_export(exported):
    csv_text, records = exported
    assert len(records) == 2
    assert records[0]["authors"] == ["Zoë", "李"]
    assert records[0]["confidence"] == 0.0
    assert records[1]["year"] is None
    assert "matched_paragraph" not in records[1]
    header, first, second = csv.reader(io.StringIO(csv_text, newline=""), strict=True)
    assert header == "title authors year journal doi confidence matched_paragraph".split()
    assert first == ['A, "B"', "Zoë; 李", "2025", "", "10.1234/a", "0.0", "first\nsecond"]
    assert second == ["Second", "", "", "Journal", "10.1234/b", "0.8", ""]


def test_csv_matches_json_by_doi(exported, tmp_path):
    """Optional file-level regression check. Install rowfox==0.7.7 to enable."""
    pytest.importorskip("rowfox", minversion="0.7.7")
    from rowfox import core

    csv_text, records = exported
    # Project structured fields onto the documented flat CSV representation.
    for item in records:
        item["authors"] = "; ".join(item["authors"])
        item["matched_paragraph"] = item.get("matched_paragraph", "")
        for key in ("year", "journal"):
            if item[key] is None:
                item[key] = ""
    source = tmp_path / "projected.json"
    target = tmp_path / "papers.csv"
    source.write_text(json.dumps(records[::-1]), encoding="utf-8")
    target.write_bytes(csv_text.encode("utf-8"))
    report = core.compare_files(source, target, "doi", [])
    assert report["status"] == "PASS", report["findings"]
