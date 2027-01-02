import json

"""
CLI module using Typer supporting validate, convert, diff, mcp server startup, demo sandbox, and exit codes.
"""
from pathlib import Path

import typer

from tlegate.convert import (
    convert_to_omm_csv_rows,
    convert_to_omm_json,
    convert_to_tle,
    generate_audit_report,
)
from tlegate.diff import (
    diff_two_records,
    format_diff_report,
    parse_records_from_content,
)
from tlegate.model import AuditResult, ParsedTLE, TLEError
from tlegate.parse_omm import parse_omm_json
from tlegate.parse_tle import parse_tle_lines
from tlegate.rules import validate_tle_record

app = typer.Typer(help="tlegate: Offline-first, strict TLE/OMM conversion & audit engine.")

@app.command()
def validate(
    file: Path = typer.Argument(..., help="Path to TLE/OMM file to validate"),
    strict: bool = typer.Option(True, help="Enforce strict validation rules"),
    report: Path | None = typer.Option(None, help="Path to output audit report"),
    report_format: str = typer.Option("json", help="Report format: json, markdown, text")
):
    """Validate TLE/OMM file with strict rules and exit codes (0 OK, 2 WARN, 3 ERROR)."""
    if not file.exists():
        typer.echo(f"Error: file not found: {file}", err=True)
        raise typer.Exit(code=3)

    content = file.read_text(encoding="utf-8")
    lines = content.splitlines()

    audit_results = []
    has_error = False
    has_warn = False

    i = 0
    record_idx = 1
    while i < len(lines):
        if not lines[i].strip():
            i += 1
            continue

        sub_lines = lines[i:i+3]
        try:
            parsed, consumed = parse_tle_lines(sub_lines, file_name=str(file), start_line_num=i+1, strict=strict)
            warnings = validate_tle_record(parsed, strict=strict)

            if warnings:
                has_warn = True

            audit_results.append(AuditResult(
                status="WARN" if warnings else "OK",
                record_index=record_idx,
                satellite_name=parsed.name,
                catalog_number=parsed.catalog_number,
                warnings=warnings
            ))

            i += consumed
            record_idx += 1
        except TLEError as e:
            has_error = True
            audit_results.append(AuditResult(
                status="ERROR",
                record_index=record_idx,
                errors=[e.to_dict()]
            ))
            if strict:
                typer.echo(f"STRICT ERROR [Line {e.line}, Code: {e.code}]: {e.message}", err=True)
                if e.fix_hint:
                    typer.echo(f"  Fix Hint: {e.fix_hint}", err=True)
            i += 2
            record_idx += 1

    if report:
        rep_content = generate_audit_report(audit_results, format_type=report_format)
        report.write_text(rep_content, encoding="utf-8")
        typer.echo(f"Audit report written to {report}")

    if has_error:
        raise typer.Exit(code=3)
    elif has_warn:
        raise typer.Exit(code=2)
    else:
        typer.echo("Validation passed successfully with 0 errors and 0 warnings.")
        raise typer.Exit(code=0)

@app.command()
def convert(
    file: Path = typer.Argument(..., help="Path to input TLE/OMM file"),
    to: str = typer.Option("omm-json", help="Target format: omm-json, omm-csv, tle"),
    strict: bool = typer.Option(True, help="Enforce strict validation rules"),
    allow_lossy: bool = typer.Option(False, help="Allow lossy truncation (e.g. 6-digit catalog ID to TLE)"),
    out: Path | None = typer.Option(None, help="Path to output converted file"),
    report: Path | None = typer.Option(None, help="Path to output audit report"),
    report_format: str = typer.Option("json", help="Report format: json, markdown, text")
):
    """Convert between TLE, CCSDS OMM JSON, and OMM CSV with strict validation and lossy audit."""
    if not file.exists():
        typer.echo(f"Error: file not found: {file}", err=True)
        raise typer.Exit(code=3)

    content = file.read_text(encoding="utf-8")
    parsed_records: list[ParsedTLE] = []
    audit_results: list[AuditResult] = []
    has_error = False
    has_warn = False

    if file.suffix.lower() == ".json":
        try:
            parsed_records = parse_omm_json(content, file_name=str(file))
            for idx, p in enumerate(parsed_records, start=1):
                audit_results.append(AuditResult(status="OK", record_index=idx, satellite_name=p.name, catalog_number=p.catalog_number))
        except TLEError as e:
            has_error = True
            audit_results.append(AuditResult(status="ERROR", record_index=1, errors=[e.to_dict()]))
    else:
        lines = content.splitlines()
        i = 0
        record_idx = 1
        while i < len(lines):
            if not lines[i].strip():
                i += 1
                continue
            sub_lines = lines[i:i+3]
            try:
                parsed, consumed = parse_tle_lines(sub_lines, file_name=str(file), start_line_num=i+1, strict=strict)
                warnings = validate_tle_record(parsed, strict=strict)
                if warnings:
                    has_warn = True

                parsed_records.append(parsed)
                audit_results.append(AuditResult(
                    status="WARN" if warnings else "OK",
                    record_index=record_idx,
                    satellite_name=parsed.name,
                    catalog_number=parsed.catalog_number,
                    warnings=warnings
                ))
                i += consumed
                record_idx += 1
            except TLEError as e:
                has_error = True
                audit_results.append(AuditResult(
                    status="ERROR",
                    record_index=record_idx,
                    errors=[e.to_dict()]
                ))
                if strict:
                    typer.echo(f"STRICT ERROR [Line {e.line}, Code: {e.code}]: {e.message}", err=True)
                    if e.fix_hint:
                        typer.echo(f"  Fix Hint: {e.fix_hint}", err=True)
                i += 2
                record_idx += 1

    if has_error and strict:
        if report:
            rep_content = generate_audit_report(audit_results, format_type=report_format)
            report.write_text(rep_content, encoding="utf-8")
        raise typer.Exit(code=3)

    output_text = ""
    try:
        if to == "omm-json":
            json_objs = [convert_to_omm_json(p) for p in parsed_records]
            output_text = json.dumps(json_objs, indent=2)
        elif to == "omm-csv":
            output_text = convert_to_omm_csv_rows(parsed_records)
        elif to == "tle":
            tle_lines, lossy_warnings = convert_to_tle(parsed_records, allow_lossy=allow_lossy)
            output_text = "\n".join(tle_lines)
            if lossy_warnings:
                has_warn = True
                for r in audit_results:
                    r.lossy_fields = lossy_warnings
                    r.status = "WARN"
        else:
            typer.echo(f"Error: Unknown target format '{to}'", err=True)
            raise typer.Exit(code=3)
    except TLEError as e:
        typer.echo(f"CONVERSION ERROR [Code: {e.code}]: {e.message}", err=True)
        if e.fix_hint:
            typer.echo(f"  Fix Hint: {e.fix_hint}", err=True)
        raise typer.Exit(code=3)

    if out:
        out.write_text(output_text, encoding="utf-8")
        typer.echo(f"Successfully converted {len(parsed_records)} records to {to}. Output written to {out}")
    else:
        typer.echo(output_text)

    if report:
        rep_content = generate_audit_report(audit_results, format_type=report_format)
        report.write_text(rep_content, encoding="utf-8")
        typer.echo(f"Audit report written to {report}")

    if has_error:
        raise typer.Exit(code=3)
    elif has_warn:
        raise typer.Exit(code=2)
    else:
        raise typer.Exit(code=0)

@app.command()
def diff(
    old_file: Path = typer.Argument(..., help="Path to older TLE/OMM file"),
    new_file: Path = typer.Argument(..., help="Path to newer TLE/OMM file"),
    format: str = typer.Option("text", help="Output format: json, markdown, text")
):
    """Compare two TLE/OMM files for orbital element drifts and epoch spans."""
    if not old_file.exists() or not new_file.exists():
        typer.echo("Error: one or both input files do not exist.", err=True)
        raise typer.Exit(code=3)

    old_content = old_file.read_text(encoding="utf-8")
    new_content = new_file.read_text(encoding="utf-8")

    old_recs = parse_records_from_content(old_content, file_name=str(old_file))
    new_recs = parse_records_from_content(new_content, file_name=str(new_file))

    diffs = []
    for o, n in zip(old_recs, new_recs):
        d = diff_two_records(o, n)
        diffs.append(d)

    rep = format_diff_report(diffs, format_type=format)
    typer.echo(rep)
    raise typer.Exit(code=0)

@app.command()
def mcp():
    """Start the standard MCP server using stdio transport."""
    typer.echo("Starting tlegate MCP Server (stdio transport)...", err=True)
    from tlegate.mcp import run_mcp_server
    run_mcp_server()

@app.command()
def demo():
    """Run built-in demo sandbox illustrating strict validation, conversion, and diff workflow."""
    typer.echo("=== tlegate Built-in Demo Sandbox ===")

    iss_t1 = [
        "ISS (ZARYA)",
        "1 25544U 98067A   26015.50000000  .00016717  00000-0  31326-3 0  9999",
        "2 25544  51.6416 247.4627 0006703 130.5360 325.8288 15.54225995407285"
    ]
    # Slightly drifted epoch 2
    iss_t2 = [
        "ISS (ZARYA)",
        "1 25544U 98067A   26016.50000000  .00016800  00000-0  31326-3 0     6",
        "2 25544  51.6420 247.4500 0006710 130.5400 325.8000 15.54226500407288"
    ]

    typer.echo("\n[Step 1] Input Golden ISS Sample (Epoch T1 & T2):")
    typer.echo("--- T1 ---")
    typer.echo("\n".join(iss_t1))
    typer.echo("--- T2 ---")
    typer.echo("\n".join(iss_t2))

    typer.echo("\n[Step 2] Performing Strict Validation & Checksum Audit...")
    p1, _ = parse_tle_lines(iss_t1, strict=True)
    p2, _ = parse_tle_lines(iss_t2, strict=True)
    warnings1 = validate_tle_record(p1, strict=True)
    warnings2 = validate_tle_record(p2, strict=True)
    typer.echo(f"  T1 Status: OK (Checksums valid, line lengths 69, bounds verified. Warnings: {len(warnings1)})")
    typer.echo(f"  T2 Status: OK (Checksums valid, line lengths 69, bounds verified. Warnings: {len(warnings2)})")

    typer.echo("\n[Step 3] Performing Format Conversion (TLE -> CCSDS OMM JSON)...")
    omm = convert_to_omm_json(p1)
    typer.echo(json.dumps(omm, indent=2)[:300] + "\n... [truncated for display]")

    typer.echo("\n[Step 4] Performing Two-Epoch Orbital Difference (Diff)...")
    d = diff_two_records(p1, p2)
    rep = format_diff_report([d], format_type="text")
    typer.echo(rep)
    typer.echo("\nDemo sandbox completed successfully!")

if __name__ == "__main__":
    app()
