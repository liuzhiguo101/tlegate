"""
Strict validation rules engine for orbital elements and TLE records.
"""
from typing import Any

from tlegate.model import ParsedTLE, TLEError


def validate_tle_record(tle: ParsedTLE, strict: bool = True) -> list[dict[str, Any]]:
    """
    Apply strict physical and syntactic rules to a ParsedTLE object.
    Returns list of warnings. Raises TLEError on strict errors.
    """
    warnings = []

    # 1. Eccentricity check: 0 <= e < 1 for Earth satellites
    if not (0.0 <= tle.eccentricity < 1.0):
        msg = f"Eccentricity {tle.eccentricity} out of valid bounds [0, 1)"
        if strict:
            raise TLEError(
                code="E_FIELD_RANGE",
                message=msg,
                field="eccentricity",
                expected="0 <= e < 1",
                actual=tle.eccentricity,
                fix_hint="Check eccentricity field formatting or orbital model."
            )
        else:
            warnings.append({"code": "W_RANGE", "message": msg, "field": "eccentricity"})

    # 2. Inclination check: 0 <= i <= 180
    if not (0.0 <= tle.inclination <= 180.0):
        msg = f"Inclination {tle.inclination} out of valid bounds [0, 180]"
        if strict:
            raise TLEError(
                code="E_FIELD_RANGE",
                message=msg,
                field="inclination",
                expected="0 <= i <= 180",
                actual=tle.inclination,
                fix_hint="Check inclination field formatting."
            )
        else:
            warnings.append({"code": "W_RANGE", "message": msg, "field": "inclination"})

    # 3. Mean motion check: typically > 0 (e.g. 0.5 to 20 rev/day)
    if tle.mean_motion <= 0.0:
        msg = f"Mean motion {tle.mean_motion} must be greater than 0"
        if strict:
            raise TLEError(
                code="E_FIELD_RANGE",
                message=msg,
                field="mean_motion",
                expected="> 0",
                actual=tle.mean_motion,
                fix_hint="Mean motion represents orbits per day and cannot be negative or zero."
            )

    # 4. 6-digit satellite number warning / check
    if tle.catalog_number > 99999:
        msg = f"Catalog number {tle.catalog_number} exceeds 5 digits (Alpha-5 / 6-digit OAM encoding)"
        warnings.append({"code": "W_CATNR_OVERFLOW", "message": msg, "field": "catalog_number"})

    return warnings
