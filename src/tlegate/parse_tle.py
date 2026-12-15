"""
TLE and 3LE parsing module with strict validation and line error reporting.
"""

from tlegate.model import ParsedTLE, TLEError
from tlegate.utils import compute_checksum, parse_scientific_notation


def parse_tle_lines(
    lines: list[str],
    file_name: str | None = None,
    start_line_num: int = 1,
    strict: bool = True
) -> tuple[ParsedTLE, int]:
    """
    Parse a single TLE (2 lines or 3 lines with name).
    Returns (ParsedTLE, lines_consumed).
    """
    cleaned_lines = [l.rstrip('\r\n') for l in lines]

    # Determine if 3LE or 2LE
    has_name = False
    name = None
    line1_idx = 0

    if not cleaned_lines:
        raise TLEError(
            code="E_LINES",
            message="Empty input lines",
            file=file_name,
            line=start_line_num,
            fix_hint="Provide valid 2-line or 3-line TLE format."
        )

    if cleaned_lines[0].startswith('1 '):
        has_name = False
        line1_idx = 0
    elif len(cleaned_lines) > 1 and cleaned_lines[1].startswith('1 '):
        has_name = True
        name = cleaned_lines[0].strip()
        line1_idx = 1
    else:
        # Check if first line could be name and second line 1 ...
        if len(cleaned_lines) > 1 and not cleaned_lines[0].startswith('1 ') and not cleaned_lines[0].startswith('2 '):
            has_name = True
            name = cleaned_lines[0].strip()
            line1_idx = 1
        else:
            raise TLEError(
                code="E_LINES",
                message=f"Line does not start with '1 ': '{cleaned_lines[0]}'",
                file=file_name,
                line=start_line_num,
                column=1,
                field="line1_prefix",
                expected="1 ",
                actual=cleaned_lines[0][:2],
                fix_hint="Ensure Line 1 starts with character '1'."
            )

    consumed = (3 if has_name else 2)
    if len(cleaned_lines) < consumed:
        raise TLEError(
            code="E_LINES",
            message=f"Incomplete TLE record: expected {consumed} lines, got {len(cleaned_lines)}",
            file=file_name,
            line=start_line_num,
            fix_hint="Ensure both Line 1 and Line 2 are present."
        )

    l1 = cleaned_lines[line1_idx]
    l2 = cleaned_lines[line1_idx + 1]

    # Check line lengths (standard TLE is 69 or 70 chars)
    for idx, l in enumerate([l1, l2], start=line1_idx + 1):
        actual_len = len(l)
        if actual_len not in (68, 69, 70):
            msg = f"Line {idx} has invalid length {actual_len} (expected 69 or 70)"
            if strict:
                raise TLEError(
                    code="E_LINE_LENGTH",
                    message=msg,
                    file=file_name,
                    line=start_line_num + idx - 1,
                    column=actual_len,
                    field=f"line{idx}_length",
                    expected=69,
                    actual=actual_len,
                    fix_hint="Check for trailing spaces or line wrap issues. Standard TLE lines must be 69 characters."
                )

    # Validate Line 1 prefix
    if not l1.startswith('1 '):
        raise TLEError(
            code="E_LINES",
            message=f"Line 1 must start with '1 ', got '{l1[:2]}'",
            file=file_name,
            line=start_line_num + line1_idx,
            column=1,
            field="line1_prefix",
            expected="1 ",
            actual=l1[:2],
            fix_hint="Fix Line 1 prefix to start with '1 '."
        )

    # Validate Line 2 prefix
    if not l2.startswith('2 '):
        raise TLEError(
            code="E_LINES",
            message=f"Line 2 must start with '2 ', got '{l2[:2]}'",
            file=file_name,
            line=start_line_num + line1_idx + 1,
            column=1,
            field="line2_prefix",
            expected="2 ",
            actual=l2[:2],
            fix_hint="Fix Line 2 prefix to start with '2 '."
        )

    # Validate Checksum 1
    try:
        c1_str = l1[-1]
        c1_expected = int(c1_str)
        c1_computed = compute_checksum(l1)
        if c1_expected != c1_computed:
            msg = f"Line 1 checksum mismatch: expected {c1_expected}, computed {c1_computed}"
            if strict:
                raise TLEError(
                    code="E_CHECKSUM",
                    message=msg,
                    file=file_name,
                    line=start_line_num + line1_idx,
                    column=len(l1),
                    field="checksum1",
                    expected=c1_expected,
                    actual=c1_computed,
                    fix_hint="Recalculate Mod-112 checksum for Line 1 or correct corrupted digits."
            )
    except ValueError:
        if strict:
            raise TLEError(
                code="E_CHECKSUM",
                message=f"Line 1 invalid checksum character: '{l1[-1]}'",
                file=file_name,
                line=start_line_num + line1_idx,
                column=len(l1),
                field="checksum1",
                fix_hint="Last character of TLE line must be a single digit checksum (0-9)."
            )

    # Validate Checksum 2
    try:
        c2_str = l2[-1]
        c2_expected = int(c2_str)
        c2_computed = compute_checksum(l2)
        if c2_expected != c2_computed:
            msg = f"Line 2 checksum mismatch: expected {c2_expected}, computed {c2_computed}"
            if strict:
                raise TLEError(
                    code="E_CHECKSUM",
                    message=msg,
                    file=file_name,
                    line=start_line_num + line1_idx + 1,
                    column=len(l2),
                    field="checksum2",
                    expected=c2_expected,
                    actual=c2_computed,
                    fix_hint="Recalculate Mod-112 checksum for Line 2 or correct corrupted digits."
            )
    except ValueError:
        if strict:
            raise TLEError(
                code="E_CHECKSUM",
                message=f"Line 2 invalid checksum character: '{l2[-1]}'",
                file=file_name,
                line=start_line_num + line1_idx + 1,
                column=len(l2),
                field="checksum2",
                fix_hint="Last character of TLE line must be a single digit checksum (0-9)."
            )

    # Extract fields from Line 1 (Fixed-width parsing)
    try:
        catalog_number = int(l1[2:7].strip())
        classification = l1[7:8].strip() or "U"
        international_designator = l1[9:17].strip()
        epoch_year = int(l1[18:20].strip())
        # Convert 2-digit year to 4-digit (57-99 -> 1957-1999, 00-56 -> 2000-2056)
        epoch_year = epoch_year + 1900 if epoch_year >= 57 else epoch_year + 2000
        epoch_day = float(l1[20:32].strip())
        ndot = float(l1[33:43].strip() or "0.0")
        nddot = parse_scientific_notation(l1[44:52])
        bstar = parse_scientific_notation(l1[53:61])
        ephemeris_type = int(l1[62:63].strip() or "0")
        element_set_number = int(l1[64:68].strip() or "0")
        checksum1 = int(l1[68])
    except (ValueError, IndexError) as e:
        raise TLEError(
            code="E_FIELD_PARSE",
            message=f"Failed to parse Line 1 fields: {e}",
            file=file_name,
            line=start_line_num + line1_idx,
            fix_hint="Ensure fixed-width columns of Line 1 adhere to NORAD TLE specification."
        )

    # Extract fields from Line 2
    try:
        cat_num_l2 = int(l2[2:7].strip())
        if cat_num_l2 != catalog_number:
            msg = f"Catalog number mismatch between Line 1 ({catalog_number}) and Line 2 ({cat_num_l2})"
            if strict:
                raise TLEError(
                    code="E_CATNR_MISMATCH",
                    message=msg,
                    file=file_name,
                    line=start_line_num + line1_idx + 1,
                    field="catalog_number",
                    expected=catalog_number,
                    actual=cat_num_l2,
                    fix_hint="Ensure satellite catalog number matches in both lines."
                )
        inclination = float(l2[8:16].strip())
        right_ascension = float(l2[17:25].strip())
        ecc_str = l2[26:33].strip()
        eccentricity = float("0." + ecc_str) if ecc_str else 0.0
        arg_of_perigee = float(l2[34:42].strip())
        mean_anomaly = float(l2[43:51].strip())
        mean_motion = float(l2[52:63].strip())
        revolution_number = int(l2[63:68].strip() or "0")
        checksum2 = int(l2[68])
    except (ValueError, IndexError) as e:
        raise TLEError(
            code="E_FIELD_PARSE",
            message=f"Failed to parse Line 2 fields: {e}",
            file=file_name,
            line=start_line_num + line1_idx + 1,
            fix_hint="Ensure fixed-width columns of Line 2 adhere to NORAD TLE specification."
        )

    parsed = ParsedTLE(
        name=name,
        catalog_number=catalog_number,
        classification=classification,
        international_designator=international_designator,
        epoch_year=epoch_year,
        epoch_day=epoch_day,
        ndot=ndot,
        nddot=nddot,
        bstar=bstar,
        ephemeris_type=ephemeris_type,
        element_set_number=element_set_number,
        checksum1=checksum1,
        inclination=inclination,
        right_ascension=right_ascension,
        eccentricity=eccentricity,
        arg_of_perigee=arg_of_perigee,
        mean_anomaly=mean_anomaly,
        mean_motion=mean_motion,
        revolution_number=revolution_number,
        checksum2=checksum2,
        raw_lines=[l1, l2] if not name else [name, l1, l2]
    )

    return parsed, consumed
