"""
Orbital difference engine module (src/tlegate/diff.py).
Compares two TLE/OMM files or records for the same NORAD ID across epochs,
computing epoch span and orbital elements drift (semi-major axis, eccentricity,
inclination, RAAN, arg of perigee, mean anomaly, mean motion).
Includes strict disclaimer regarding atmospheric drag, maneuvers, and model updates.
"""
import json
import math
from typing import Any

from pydantic import BaseModel, Field

from tlegate.model import ParsedTLE, TLEError
from tlegate.parse_tle import parse_tle_lines

MU = 398600.4418  # Earth gravitational parameter km^3/s^2

class SatelliteDiffResult(BaseModel):
    norad_id: int
    satellite_name: str | None = None
    epoch_old: str
    epoch_new: str
    epoch_span_days: float
    drifts: list[dict[str, Any]] = Field(default_factory=list)
    disclaimer: str = (
        "DISCLAIMER: Variations in orbital elements between epochs may be caused by atmospheric drag, "
        "solar radiation pressure, gravity field harmonics, data version differences, or propagation model updates, "
        "and do not directly equate to active satellite propulsive maneuvers."
    )

def compute_semi_major_axis(mean_motion_rev_per_day: float) -> float:
    """
    Compute semi-major axis (km) from mean motion (rev/day) using Kepler's Third Law.
    n in rad/s = mean_motion_rev_per_day * 2 * pi / 86400
    a = (MU / n^2)^(1/3)
    """
    if mean_motion_rev_per_day <= 0:
        return 0.0
    n_rad_s = mean_motion_rev_per_day * 2.0 * math.pi / 86400.0
    a = (MU / (n_rad_s ** 2)) ** (1.0 / 3.0)
    return a

def diff_two_records(old_rec: ParsedTLE, new_rec: ParsedTLE) -> SatelliteDiffResult:
    """
    Compare two ParsedTLE records for the same satellite.
    """
    if old_rec.catalog_number != new_rec.catalog_number:
        raise TLEError(
            code="E_DIFF_MISMATCH",
            message=f"Cannot diff records with different catalog numbers: {old_rec.catalog_number} vs {new_rec.catalog_number}",
            field="catalog_number"
        )

    epoch_old_str = f"{old_rec.epoch_year}-Day {old_rec.epoch_day}"
    epoch_new_str = f"{new_rec.epoch_year}-Day {new_rec.epoch_day}"

    day_delta = (new_rec.epoch_year - old_rec.epoch_year) * 365.25 + (new_rec.epoch_day - old_rec.epoch_day)

    a_old = compute_semi_major_axis(old_rec.mean_motion)
    a_new = compute_semi_major_axis(new_rec.mean_motion)

    drifts = [
        {
            "element": "semi_major_axis",
            "name": "Semi-Major Axis (a)",
            "old": round(a_old, 3),
            "new": round(a_new, 3),
            "delta": round(a_new - a_old, 3),
            "unit": "km"
        },
        {
            "element": "eccentricity",
            "name": "Eccentricity (e)",
            "old": old_rec.eccentricity,
            "new": new_rec.eccentricity,
            "delta": round(new_rec.eccentricity - old_rec.eccentricity, 8),
            "unit": ""
        },
        {
            "element": "inclination",
            "name": "Inclination (i)",
            "old": old_rec.inclination,
            "new": new_rec.inclination,
            "delta": round(new_rec.inclination - old_rec.inclination, 4),
            "unit": "deg"
        },
        {
            "element": "right_ascension",
            "name": "RAAN (Ω)",
            "old": old_rec.right_ascension,
            "new": new_rec.right_ascension,
            "delta": round(new_rec.right_ascension - old_rec.right_ascension, 4),
            "unit": "deg"
        },
        {
            "element": "arg_of_perigee",
            "name": "Arg of Perigee (ω)",
            "old": old_rec.arg_of_perigee,
            "new": new_rec.arg_of_perigee,
            "delta": round(new_rec.arg_of_perigee - old_rec.arg_of_perigee, 4),
            "unit": "deg"
        },
        {
            "element": "mean_anomaly",
            "name": "Mean Anomaly (M)",
            "old": old_rec.mean_anomaly,
            "new": new_rec.mean_anomaly,
            "delta": round(new_rec.mean_anomaly - old_rec.mean_anomaly, 4),
            "unit": "deg"
        },
        {
            "element": "mean_motion",
            "name": "Mean Motion (n)",
            "old": old_rec.mean_motion,
            "new": new_rec.mean_motion,
            "delta": round(new_rec.mean_motion - old_rec.mean_motion, 8),
            "unit": "rev/day"
        }
    ]

    return SatelliteDiffResult(
        norad_id=old_rec.catalog_number,
        satellite_name=new_rec.name or old_rec.name,
        epoch_old=epoch_old_str,
        epoch_new=epoch_new_str,
        epoch_span_days=round(day_delta, 4),
        drifts=drifts
    )

def parse_records_from_content(content: str, file_name: str = "file") -> list[ParsedTLE]:
    """Helper to load all TLE records from file content."""
    lines = content.splitlines()
    records = []
    i = 0
    while i < len(lines):
        if not lines[i].strip():
            i += 1
            continue
        sub = lines[i:i+3]
        parsed, consumed = parse_tle_lines(sub, file_name=file_name, start_line_num=i+1, strict=True)
        records.append(parsed)
        i += consumed
    return records

def format_diff_report(diffs: list[SatelliteDiffResult], format_type: str = "json") -> str:
    """Format diff results into json, markdown or text."""
    if format_type == "json":
        return json.dumps([d.model_dump() for d in diffs], indent=2)
    elif format_type == "markdown":
        lines = [
            "# Tlegate Orbital Difference Report\n",
            "> **Disclaimer**: Variations in orbital elements between epochs may be caused by atmospheric drag, solar radiation pressure, gravity field harmonics, data version differences, or propagation model updates, and do not directly equate to active satellite propulsive maneuvers.\n"
        ]
        for d in diffs:
            lines.append(f"## Satellite: {d.satellite_name or 'UNKNOWN'} (NORAD ID: {d.norad_id})")
            lines.append(f"- **Epoch Span**: {d.epoch_old} -> {d.epoch_new} (Δ {d.epoch_span_days} days)")
            lines.append("\n| Element | Old | New | Delta | Unit |")
            lines.append("|---|---|---|---|---|")
            for dr in d.drifts:
                lines.append(f"| {dr['name']} | {dr['old']} | {dr['new']} | {dr['delta']} | {dr['unit']} |")
            lines.append("")
        return "\n".join(lines)
    else:
        out = [
            "=== Tlegate Orbital Difference Report ===",
            "DISCLAIMER: Variations in orbital elements do not directly equate to active satellite maneuvers.",
            ""
        ]
        for d in diffs:
            out.append(f"Satellite: {d.satellite_name} (NORAD: {d.norad_id}) | Span: {d.epoch_old} -> {d.epoch_new} ({d.epoch_span_days} days)")
            for dr in d.drifts:
                out.append(f"  {dr['name']}: {dr['old']} -> {dr['new']} (Δ {dr['delta']} {dr['unit']})")
        return "\n".join(out)
