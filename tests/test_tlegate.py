"""
Tests for tlegate TLE parser, checksum, strict rules and fixtures.
"""
import pytest

from tlegate.model import TLEError
from tlegate.parse_tle import parse_tle_lines
from tlegate.rules import validate_tle_record
from tlegate.utils import compute_checksum


def test_compute_checksum():
    l1_base = "1 25544U 98067A   26015.50000000  .00016717  00000-0  31326-3 0  ".ljust(68, ' ')
    c = compute_checksum(l1_base + "0")
    l1_full = l1_base + str(c)
    assert compute_checksum(l1_full) == c

def test_parse_valid_3le():
    l1_base = "1 25544U 98067A   26015.50000000  .00016717  00000-0  31326-3 0  ".ljust(68, ' ')
    l1 = l1_base + str(compute_checksum(l1_base + "0"))

    l2_base = "2 25544  51.6416 247.4627 0006703 130.5360 325.8288 15.5422599540728".ljust(68, ' ')
    l2 = l2_base + str(compute_checksum(l2_base + "0"))

    fixture = [
        "ISS (ZARYA)",
        l1,
        l2
    ]
    parsed, consumed = parse_tle_lines(fixture, strict=True)
    assert consumed == 3
    assert parsed.name == "ISS (ZARYA)"
    assert parsed.catalog_number == 25544
    assert parsed.inclination == 51.6416
    assert parsed.eccentricity == 0.0006703

    warnings = validate_tle_record(parsed, strict=True)
    assert len(warnings) == 0

def test_strict_checksum_error():
    l1_base = "1 25544U 98067A   26015.50000000  .00016717  00000-0  31326-3 0  ".ljust(68, ' ')
    l1 = l1_base + "9"
    l2 = "2 25544  51.6416 247.4627 0006703 130.5360 325.8288 15.54225995407286".ljust(69, ' ')
    fixture = [l1, l2]
    with pytest.raises(TLEError) as exc_info:
        parse_tle_lines(fixture, strict=True)
    assert exc_info.value.code == "E_CHECKSUM"
    assert "checksum mismatch" in exc_info.value.message
    assert exc_info.value.fix_hint is not None

def test_strict_line_length_error():
    fixture = [
        "1 25544U short",
        "2 25544 short"
    ]
    with pytest.raises(TLEError) as exc_info:
        parse_tle_lines(fixture, strict=True)
    assert exc_info.value.code == "E_LINE_LENGTH"
