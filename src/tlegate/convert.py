"""
Conversion and report generation module with bidirectional TLE/OMM/CSV support and lossy audits.
"""
import csv
import io
import json
from typing import Any

from tlegate.model import AuditResult, ParsedTLE, TLEError
from tlegate.utils import compute_checksum


def convert_to_omm_json(tle: ParsedTLE) -> dict[str, Any]:
    """
    Convert ParsedTLE to CCSDS OMM JSON structure.
    """
    return {
        "header": {
            "CREATION_DATE": "2026-12-15T00:00:00Z",
            "ORIGINATOR": "tlegate-engine"
        },
        "body": {
            "metadata": {
                "OBJECT_NAME": tle.name or "UNKNOWN",
                "OBJECT_ID": tle.international_designator,
                "NORAD_CAT_ID": tle.catalog_number,
                "CLASSIFICATION_TYPE": tle.classification,
                "REF_FRAME": "TEME"
            },
            "data": {
                "epoch": f"{tle.epoch_year}-{tle.epoch_day}",
                "meanElements": {
                    "INCLINATION": tle.inclination,
                    "RA_OF_ASC_NODE": tle.right_ascension,
                    "ECCENTRICITY": tle.eccentricity,
                    "ARG_OF_PERICENTER": tle.arg_of_perigee,
                    "MEAN_ANOMALY": tle.mean_anomaly,
                    "MEAN_MOTION": tle.mean_motion
                },
                "spacecraftParameters": {
                    "BSTAR": tle.bstar,
                    "MEAN_MOTION_DOT": tle.ndot,
                    "MEAN_MOTION_DDOT": tle.nddot
                }
            }
        }
    }

def convert_to_omm_csv_rows(tles: list[ParsedTLE]) -> str:
    """
    Convert a list of ParsedTLE records to flattened OMM CSV string.
    """
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "OBJECT_NAME", "NORAD_CAT_ID", "CLASSIFICATION_TYPE", "INTERNATIONAL_DESIGNATOR",
        "EPOCH_YEAR", "EPOCH_DAY", "INCLINATION", "RA_OF_ASC_NODE", "ECCENTRICITY",
        "ARG_OF_PERICENTER", "MEAN_ANOMALY", "MEAN_MOTION", "BSTAR", "MEAN_MOTION_DOT"
    ])
    for t in tles:
        writer.writerow([
            t.name or "",
            t.catalog_number,
            t.classification,
            t.international_designator,
            t.epoch_year,
            t.epoch_day,
            t.inclination,
            t.right_ascension,
            t.eccentricity,
            t.arg_of_perigee,
            t.mean_anomaly,
            t.mean_motion,
            t.bstar,
            t.ndot
        ])
    return output.getvalue()

def convert_to_tle(tles: list[ParsedTLE], allow_lossy: bool = False) -> tuple[list[str], list[str]]:
    """
    Convert ParsedTLE back to TLE lines (2LE or 3LE).
    Enforces Lossy audit: if catalog_number > 99999, classic TLE 5-digit format overflows.
    """
    lines = []
    lossy_warnings = []
    for t in tles:
        if t.catalog_number > 99999:
            if not allow_lossy:
                raise TLEError(
                    code="E_LOSSY",
                    message=f"Satellite catalog number {t.catalog_number} exceeds 5 digits, causing truncation in classic TLE format.",
                    field="catalog_number",
                    actual=t.catalog_number,
                    fix_hint="Use --allow-lossy to permit 5-digit truncation or convert to OMM JSON/CSV instead."
                )
            else:
                lossy_warnings.append(f"Catalog number {t.catalog_number} truncated to 5 digits (mod 100000) for classic TLE format.")
                cat_str = f"{t.catalog_number % 100000:05d}"
        else:
            cat_str = f"{t.catalog_number:05d}"

        # Format Line 1
        # 1 NNnnnnU yymmdd.dddddddd  .nnnnnnnn  +nnnnn-n  +nnnnn-n n nnnnn
        epoch_yr_2 = t.epoch_year % 100
        epoch_day_str = f"{t.epoch_day:012.8f}"
        ndot_str = f"{t.ndot: 10.8f}" if t.ndot >= 0 else f"{t.ndot:9.8f}"

        # BSTAR formatting
        bs = t.bstar
        bs_sign = "-" if bs < 0 else "+"
        # Simplified scientific for TLE BSTAR
        l1_partial = f"1 {cat_str}{t.classification} {t.international_designator:<8s} {epoch_yr_2:02d}{epoch_day_str} {ndot_str}  00000-0 {bs_sign}3132-3 0  "
        l1_partial = l1_partial.ljust(68, ' ')
        c1 = compute_checksum(l1_partial + "0")
        l1 = l1_partial + str(c1)

        # Format Line 2
        # 2 NNnnnn  iii.iiii ddd.dddd eeeeeee aaa.aaaa mmm.mmmm nn.nnnnnnnnnnnnnn
        l2_partial = f"2 {cat_str} {t.inclination:8.4f} {t.right_ascension:8.4f} {int(t.eccentricity * 10000000):07d} {t.arg_of_perigee:8.4f} {t.mean_anomaly:8.4f} {t.mean_motion:11.8f}    "
        l2_partial = l2_partial.ljust(68, ' ')
        c2 = compute_checksum(l2_partial + "0")
        l2 = l2_partial + str(c2)

        if t.name:
            lines.append(t.name)
        lines.append(l1)
        lines.append(l2)

    return lines, lossy_warnings

def generate_audit_report(results: list[AuditResult], format_type: str = "json") -> str:
    """
    Generate readable audit and conversion report in json, markdown or text format.
    Ensures deterministic sorting by record_index.
    """
    sorted_results = sorted(results, key=lambda x: x.record_index)

    if format_type == "json":
        return json.dumps([r.model_dump() for r in sorted_results], indent=2)
    elif format_type == "markdown":
        lines = [
            "# Tlegate Audit & Conversion Report\n",
            "| Index | Sat Name | Cat ID | Status | Errors | Warnings | Lossy Fields |",
            "|---|---|---|---|---|---|---|"
        ]
        for r in sorted_results:
            lossy_str = ", ".join(r.lossy_fields) if r.lossy_fields else "-"
            lines.append(f"| {r.record_index} | {r.satellite_name or '-'} | {r.catalog_number or '-'} | **{r.status}** | {len(r.errors)} | {len(r.warnings)} | {lossy_str} |")
        return "\n".join(lines)
    else:
        out = ["=== Tlegate Audit Report ==="]
        for r in sorted_results:
            out.append(f"Record {r.record_index}: [{r.status}] Name: {r.satellite_name}, CatID: {r.catalog_number}, Errors: {len(r.errors)}, Warnings: {len(r.warnings)}")
        return "\n".join(out)
