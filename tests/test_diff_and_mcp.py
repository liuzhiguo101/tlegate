"""
Comprehensive unit tests for diff engine, tlegate diff CLI, tlegate demo sandbox, and MCP tool handlers.
"""
import json
from pathlib import Path

from typer.testing import CliRunner

from tlegate.cli import app
from tlegate.diff import diff_two_records
from tlegate.parse_tle import parse_tle_lines
from tlegate.utils import compute_checksum

runner = CliRunner()

def make_valid_tle(cat_num: int, epoch_day: float, inc: float, raan: float, ecc: int, argp: float, ma: float, mm: float, rev: int, name: str = "ISS (ZARYA)") -> list[str]:
    cat_str = f"{cat_num:05d}"
    l1_base = f"1 {cat_str}U 98067A   26{epoch_day:012.8f}  .00016717  00000-0  31326-3 0  ".ljust(68, ' ')
    c1 = compute_checksum(l1_base + "0")
    l1 = l1_base + str(c1)

    l2_base = f"2 {cat_str}  {inc:8.4f} {raan:8.4f} {ecc:07d} {argp:8.4f} {ma:8.4f} {mm:11.8f}    ".ljust(68, ' ')
    c2 = compute_checksum(l2_base + "0")
    l2 = l2_base + str(c2)

    return [name, l1, l2]

def test_diff_engine_and_cli(tmp_path: Path):
    t1_lines = make_valid_tle(25544, 15.50000000, 51.6416, 247.4627, 6703, 130.5360, 325.8288, 15.54225995, 40728)
    t2_lines = make_valid_tle(25544, 16.50000000, 51.6420, 247.4500, 6710, 130.5400, 325.8000, 15.54226500, 40744)

    f1 = tmp_path / "old.tle"
    f2 = tmp_path / "new.tle"
    f1.write_text("\n".join(t1_lines), encoding="utf-8")
    f2.write_text("\n".join(t2_lines), encoding="utf-8")

    p1, _ = parse_tle_lines(t1_lines)
    p2, _ = parse_tle_lines(t2_lines)
    diff_res = diff_two_records(p1, p2)
    assert diff_res.norad_id == 25544
    assert len(diff_res.drifts) > 0
    assert "DISCLAIMER" in diff_res.disclaimer

    res = runner.invoke(app, ["diff", str(f1), str(f2), "--format", "json"])
    assert res.exit_code == 0
    data = json.loads(res.stdout)
    assert data[0]["norad_id"] == 25544

    res_md = runner.invoke(app, ["diff", str(f1), str(f2), "--format", "markdown"])
    assert res_md.exit_code == 0
    assert "Orbital Difference Report" in res_md.stdout

def test_demo_command():
    res = runner.invoke(app, ["demo"])
    assert res.exit_code == 0
    assert "tlegate Built-in Demo Sandbox" in res.stdout
    assert "Orbital Difference" in res.stdout

def test_mcp_tools_directly():
    import asyncio

    from mcp.types import CallToolRequestParams

    from tlegate.mcp import handle_call_tool

    t1_lines = make_valid_tle(25544, 15.50000000, 51.6416, 247.4627, 6703, 130.5360, 325.8288, 15.54225995, 40728)
    t2_lines = make_valid_tle(25544, 16.50000000, 51.6420, 247.4500, 6710, 130.5400, 325.8000, 15.54226500, 40744)

    t1_content = "\n".join(t1_lines)
    t2_content = "\n".join(t2_lines)

    # 1. validate_tles
    params1 = CallToolRequestParams(name="validate_tles", arguments={"content": t1_content})
    res_val = asyncio.run(handle_call_tool(None, params1))
    val_data = json.loads(res_val.content[0].text)
    assert val_data[0]["status"] == "OK"

    # 2. convert_tles
    params2 = CallToolRequestParams(name="convert_tles", arguments={"content": t1_content, "target_format": "omm-json"})
    res_conv = asyncio.run(handle_call_tool(None, params2))
    conv_data = json.loads(res_conv.content[0].text)
    assert conv_data[0]["body"]["metadata"]["NORAD_CAT_ID"] == 25544

    # 3. diff_tles
    params3 = CallToolRequestParams(name="diff_tles", arguments={"old_content": t1_content, "new_content": t2_content, "format_type": "json"})
    res_diff = asyncio.run(handle_call_tool(None, params3))
    diff_data = json.loads(res_diff.content[0].text)
    # diff_tles json format returns a list of diff results
    assert diff_data[0]["norad_id"] == 25544
