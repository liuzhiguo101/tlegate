"""
Scale benchmark and high-volume performance test for tlegate (5,000 records).
"""
import time
import json
from pathlib import Path
import pytest
from tlegate.parse_tle import parse_tle_lines
from tlegate.diff import parse_records_from_content
from tlegate.convert import convert_to_omm_json

def test_scale_benchmark_5000_records():
    fixture_path = Path("tests/fixtures/golden_30.json")
    if not fixture_path.exists():
        pytest.skip("Golden fixtures not available.")

    golden_data = json.loads(fixture_path.read_text(encoding="utf-8"))

    # Repeat golden records to reach 5,000 records
    bulk_lines = []
    target_count = 5000
    while len(bulk_lines) < target_count * 3:
        for idx, item in enumerate(golden_data):
            sat_id = 10000 + (len(bulk_lines) // 3) % 89999
            l1 = item["line1"]
            l2 = item["line2"]
            bulk_lines.extend([f"SAT-{sat_id}", l1, l2])
            if len(bulk_lines) >= target_count * 3:
                break

    content = "\n".join(bulk_lines)

    print(f"Running scale benchmark with {target_count} records...")
    start_time = time.time()
    records = parse_records_from_content(content)
    parse_duration = time.time() - start_time

    assert len(records) == target_count, f"Expected {target_count} parsed records, got {len(records)}"
    print(f"Successfully parsed {target_count} records in {parse_duration:.3f} seconds.")

    # Benchmark conversion to OMM JSON for subset
    start_time = time.time()
    omm_objs = [convert_to_omm_json(r) for r in records[:1000]]
    omm_duration = time.time() - start_time
    assert len(omm_objs) == 1000
    print(f"Converted 1,000 records to OMM JSON in {omm_duration:.3f} seconds.")

    assert parse_duration < 10.0, f"Parsing {target_count} records took too long: {parse_duration}s"
