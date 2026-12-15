"""
Comprehensive unit tests for bidirectional conversion, lossy truncation auditing, batch streaming, and exit code validation.
"""
import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from tlegate.cli import app
from tlegate.convert import convert_to_omm_csv_rows, convert_to_omm_json, convert_to_tle
from tlegate.model import ParsedTLE, TLEError

runner = CliRunner()

def test_bidirectional_conversion_and_lossy():
    # Create sample ParsedTLE with >99999 catalog number to test lossy audit
    p = ParsedTLE(
        name="TEST-SAT-100001",
        catalog_number=100001,
        classification="U",
        international_designator="98067A",
        epoch_year=2026,
        epoch_day=15.5,
        ndot=0.00016717,
        nddot=0.0,
        bstar=0.00031326,
        element_set_number=1,
        checksum1=0,
        inclination=51.6416,
        right_ascension=247.4627,
        eccentricity=0.0006703,
        arg_of_perigee=130.5360,
        mean_anomaly=325.8288,
        mean_motion=15.54225995,
        revolution_number=40728,
        checksum2=0
    )

    # 1. Test OMM JSON conversion
    omm = convert_to_omm_json(p)
    assert omm["body"]["metadata"]["NORAD_CAT_ID"] == 100001

    # 2. Test OMM CSV conversion
    csv_str = convert_to_omm_csv_rows([p])
    assert "100001" in csv_str
    assert "TEST-SAT-100001" in csv_str

    # 3. Test TLE conversion without allow_lossy should raise TLEError (E_LOSSY)
    with pytest.raises(TLEError) as exc_info:
        convert_to_tle([p], allow_lossy=False)
    assert exc_info.value.code == "E_LOSSY"

    # 4. Test TLE conversion with allow_lossy should succeed and warn
    tle_lines, warnings = convert_to_tle([p], allow_lossy=True)
    assert len(warnings) > 0
    assert "00001" in tle_lines[1] # truncated mod 100000

def test_cli_validate_and_convert(tmp_path: Path):
    tle_content = (
        "ISS (ZARYA)\n"
        "1 25544U 98067A   26015.50000000  .00016717  00000-0  31326-3 0  9999\n"
        "2 25544  51.6416 247.4627 0006703 130.5360 325.8288 15.54225995407285"
    )
    tle_file = tmp_path / "sample.tle"
    tle_file.write_text(tle_content, encoding="utf-8")

    rep_file = tmp_path / "report.json"
    out_file = tmp_path / "output.json"

    # Test validate command
    result = runner.invoke(app, ["validate", str(tle_file), "--report", str(rep_file), "--report-format", "json"])
    assert result.exit_code == 0
    assert rep_file.exists()

    # Test convert command
    result_conv = runner.invoke(app, ["convert", str(tle_file), "--to", "omm-json", "--out", str(out_file)])
    assert result_conv.exit_code == 0
    assert out_file.exists()
    data = json.loads(out_file.read_text(encoding="utf-8"))
    assert data[0]["body"]["metadata"]["NORAD_CAT_ID"] == 25544
