"""
OMM (Orbit Mean-Elements Message) JSON and CSV parser module.
"""
import json

from tlegate.model import ParsedTLE, TLEError


def parse_omm_json(content: str, file_name: str | None = None) -> list[ParsedTLE]:
    """
    Parse CCSDS OMM JSON format into ParsedTLE objects.
    """
    try:
        data = json.loads(content)
    except json.JSONDecodeError as e:
        raise TLEError(
            code="E_JSON_PARSE",
            message=f"Invalid JSON format: {e}",
            file=file_name,
            fix_hint="Ensure file is valid JSON conforming to OMM schema."
        )

    if isinstance(data, dict):
        records = [data]
    elif isinstance(data, list):
        records = data
    else:
        raise TLEError(
            code="E_SCHEMA",
            message="OMM JSON root must be an object or array of objects",
            file=file_name,
            fix_hint="Provide a JSON object or array of OMM records."
        )

    parsed_list = []
    for idx, rec in enumerate(records):
        try:
            # Extract common OMM fields (CCSDS standard or flattened dict)
            metadata = rec.get("metadata", rec)
            data_sec = rec.get("data", rec).get("meanElements", rec)

            name = metadata.get("OBJECT_NAME", rec.get("name", "UNKNOWN"))
            cat_no = int(metadata.get("NORAD_CAT_ID", rec.get("catalog_number", 0)))

            # Extract mean elements
            inc = float(data_sec.get("INCLINATION", rec.get("inclination", 0.0)))
            raan = float(data_sec.get("RA_OF_ASC_NODE", rec.get("right_ascension", 0.0)))
            ecc = float(data_sec.get("ECCENTRICITY", rec.get("eccentricity", 0.0)))
            argp = float(data_sec.get("ARG_OF_PERICENTER", rec.get("arg_of_perigee", 0.0)))
            ma = float(data_sec.get("MEAN_ANOMALY", rec.get("mean_anomaly", 0.0)))
            mm = float(data_sec.get("MEAN_MOTION", rec.get("mean_motion", 0.0)))

            ndot = float(data_sec.get("MEAN_MOTION_DOT", rec.get("ndot", 0.0)))
            nddot = float(data_sec.get("MEAN_MOTION_DDOT", rec.get("nddot", 0.0)))
            bstar = float(data_sec.get("BSTAR", rec.get("bstar", 0.0)))
            rev_no = int(data_sec.get("REV_AT_EPOCH", rec.get("revolution_number", 0)))

            parsed_list.append(ParsedTLE(
                name=name,
                catalog_number=cat_no,
                epoch_year=2026, # simplified default if not parsed from epoch string
                epoch_day=1.0,
                ndot=ndot,
                nddot=nddot,
                bstar=bstar,
                element_set_number=1,
                checksum1=0,
                checksum2=0,
                inclination=inc,
                right_ascension=raan,
                eccentricity=ecc,
                arg_of_perigee=argp,
                mean_anomaly=ma,
                mean_motion=mm,
                revolution_number=rev_no,
                raw_lines=[]
            ))
        except Exception as e:
            raise TLEError(
                code="E_OMM_FIELD",
                message=f"Failed to parse OMM record at index {idx}: {e}",
                file=file_name,
                fix_hint="Ensure OMM JSON contains required fields like NORAD_CAT_ID and mean elements."
            )

    return parsed_list
