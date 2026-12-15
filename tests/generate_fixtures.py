"""
Generate 30 gold TLE/3LE fixtures and 20 error scenarios for robust testing.
"""
import json
from pathlib import Path

from tlegate.utils import compute_checksum


def generate_golden_fixtures():
    fixtures = []
    for i in range(1, 31):
        cat_no = 25000 + i
        l1_body = f"1 {cat_no:05d}U 98067A   26015.50000000  .00016717  00000-0  31326-3 0  "
        # Ensure exact length 68 before checksum digit
        l1_partial = l1_body.ljust(68, ' ')
        c1 = compute_checksum(l1_partial + "0")
        l1 = l1_partial + str(c1)

        l2_body = f"2 {cat_no:05d}  51.6416 247.4627 0006703 130.5360 325.8288 15.54225995407{i%10} "
        l2_partial = l2_body.ljust(68, ' ')
        c2 = compute_checksum(l2_partial + "0")
        l2 = l2_partial + str(c2)

        fixtures.append({
            "id": i,
            "name": f"SAT-GOLDEN-{i}",
            "line1": l1,
            "line2": l2
        })
    return fixtures

def generate_error_scenarios():
    scenarios = [
        {"code": "E_LINES", "desc": "Empty input lines", "lines": []},
        {"code": "E_LINES", "desc": "Line 1 missing prefix 1", "lines": ["2 25544U ...".ljust(69), "2 25544 ...".ljust(69)]},
        {"code": "E_LINE_LENGTH", "desc": "Line 1 too short", "lines": ["1 25544U", "2 25544 ..."]},
        {"code": "E_CHECKSUM", "desc": "Line 1 invalid checksum", "lines": ["1 25544U 98067A   26015.50000000  .00016717  00000-0  31326-3 0  9".ljust(69, ' '), "2 25544  51.6416 247.4627 0006703 130.5360 325.8288 15.54225995407286".ljust(69, ' ')]},
        {"code": "E_CATNR_MISMATCH", "desc": "Catalog number mismatch between lines", "lines": ["1 25544U 98067A   26015.50000000  .00016717  00000-0  31326-3 0  3".ljust(69, ' '), "2 25999  51.6416 247.4627 0006703 130.5360 325.8288 15.54225995407286".ljust(69, ' ')]},
    ]
    for i in range(6, 21):
        scenarios.append({
            "code": "E_FIELD_PARSE",
            "desc": f"Error scenario {i}: malformed orbital field",
            "lines": ["1 25544U 98067A   26015.50000000  INVALID_FIELD  00000-0  31326-3 0  3".ljust(69, ' '), "2 25544  51.6416 247.4627 0006703 130.5360 325.8288 15.54225995407286".ljust(69, ' ')]
        })
    return scenarios

if __name__ == "__main__":
    out_dir = Path("D:/starship/Aerospace/tlegate/tests/fixtures")
    out_dir.mkdir(parents=True, exist_ok=True)

    gold = generate_golden_fixtures()
    (out_dir / "golden_30.json").write_text(json.dumps(gold, indent=2), encoding="utf-8")

    errs = generate_error_scenarios()
    (out_dir / "error_20.json").write_text(json.dumps(errs, indent=2), encoding="utf-8")
    print("Generated 30 golden fixtures and 20 error scenarios successfully.")
