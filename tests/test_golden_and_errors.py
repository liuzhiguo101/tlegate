"""
Comprehensive pytest suite for 30 golden fixtures and 20 error scenarios.
"""
import json
from pathlib import Path

import pytest

from tlegate.model import TLEError
from tlegate.parse_tle import parse_tle_lines
from tlegate.rules import validate_tle_record


def test_30_golden_fixtures():
    fixture_path = Path("D:/starship/Aerospace/tlegate/tests/fixtures/golden_30.json")
    if not fixture_path.exists():
        pytest.skip("Golden fixtures not generated yet.")

    data = json.loads(fixture_path.read_text(encoding="utf-8"))
    assert len(data) == 30

    for item in data:
        lines = [item["name"], item["line1"], item["line2"]]
        parsed, consumed = parse_tle_lines(lines, strict=True)
        assert consumed == 3
        assert parsed.catalog_number == int(item["line1"][2:7].strip())
        warnings = validate_tle_record(parsed, strict=True)
        assert isinstance(warnings, list)

def test_20_error_scenarios():
    fixture_path = Path("D:/starship/Aerospace/tlegate/tests/fixtures/error_20.json")
    if not fixture_path.exists():
        pytest.skip("Error scenarios not generated yet.")

    data = json.loads(fixture_path.read_text(encoding="utf-8"))
    assert len(data) == 20

    for item in data:
        lines = item["lines"]
        with pytest.raises(TLEError) as exc_info:
            parse_tle_lines(lines, strict=True)
        assert exc_info.value.code is not None
        assert exc_info.value.fix_hint is not None
