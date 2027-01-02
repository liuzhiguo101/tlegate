"""
Standard MCP Server module for tlegate (src/tlegate/mcp.py).
Exposes 3 core tools via Model Context Protocol (MCP) using stdio transport:
1. validate_tles
2. convert_tles
3. diff_tles
Strictly offline-first, pure Python, structured error responses with fix hints.
"""
import json

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import (
    CallToolResult,
    ListToolsResult,
    TextContent,
    Tool,
    ToolAnnotations,
)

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
from tlegate.model import AuditResult, TLEError
from tlegate.parse_tle import parse_tle_lines
from tlegate.rules import validate_tle_record

READ_ONLY_ANNOTATIONS = ToolAnnotations(
    readOnlyHint=True,
    destructiveHint=False,
    idempotentHint=True,
    openWorldHint=False,
)


async def handle_list_tools(context, params) -> ListToolsResult:
    return ListToolsResult(
        tools=[
            Tool(
                name="validate_tles",
                description=(
                    "Strictly validate raw Two-Line Element (TLE) records in text content for format compliance, "
                    "NORAD checksums, and orbital parameter bounds as a stateless, read-only check. "
                    "Use this tool first when input TLE quality is uncertain or to diagnose syntax errors; "
                    "use `convert_tles` instead to transform valid TLEs into OMM-JSON, OMM-CSV, or normalized TLE, "
                    "or use `diff_tles` to compare orbital drift between two epochs. "
                    "Returns a structured JSON audit report containing per-record status ('OK', 'WARN', or 'ERROR'), "
                    "error codes, line numbers, and actionable fix hints."
                ),
                annotations=READ_ONLY_ANNOTATIONS,
                inputSchema={
                    "type": "object",
                    "properties": {
                        "content": {
                            "type": "string",
                            "description": "Raw TLE text content containing one or more 2-line or 3-line (with satellite name header) TLE records.",
                        },
                        "strict": {
                            "type": "boolean",
                            "description": "If True (default), enforce strict NORAD checksum and column-alignment rules; if False, allow minor formatting tolerances and emit warnings instead of hard failures where applicable.",
                            "default": True,
                        },
                    },
                    "required": ["content"],
                },
            ),
            Tool(
                name="convert_tles",
                description=(
                    "Convert raw Two-Line Element (TLE) records into `omm-json`, `omm-csv`, or normalized `tle` "
                    "formats in a stateless, read-only transformation. "
                    "Use this tool when downstream workflows require CCSDS OMM JSON/CSV or cleaned TLE text; "
                    "use `validate_tles` first to inspect malformed TLEs, or `diff_tles` to compare two TLE sets. "
                    "Returns a formatted JSON array string (`omm-json`), headered CSV text (`omm-csv`), or newline-joined TLE text (`tle`); "
                    "returns a structured JSON error payload with fix hints if parsing fails, "
                    "and permits lossy field truncation/omission when serializing to `tle` only if `allow_lossy=True`."
                ),
                annotations=READ_ONLY_ANNOTATIONS,
                inputSchema={
                    "type": "object",
                    "properties": {
                        "content": {
                            "type": "string",
                            "description": "Raw TLE text content containing one or more 2-line or 3-line TLE records to convert.",
                        },
                        "target_format": {
                            "type": "string",
                            "enum": ["omm-json", "omm-csv", "tle"],
                            "default": "omm-json",
                            "description": "Target output format: 'omm-json' (CCSDS OMM JSON array string), 'omm-csv' (CSV text with header row), or 'tle' (normalized 2-line/3-line TLE text).",
                        },
                        "strict": {
                            "type": "boolean",
                            "default": True,
                            "description": "If True (default), enforce strict TLE parsing rules and fail with structured error details on invalid records; if False, attempt lenient parsing.",
                        },
                        "allow_lossy": {
                            "type": "boolean",
                            "default": False,
                            "description": "If False (default), reject conversions to `tle` when extended fields would be lost or truncated; if True, allow lossy serialization by omitting or truncating unrepresentable fields.",
                        },
                    },
                    "required": ["content", "target_format"],
                },
            ),
            Tool(
                name="diff_tles",
                description=(
                    "Compare two TLE sets (`old_content` vs `new_content`) pairwise in record order to compute "
                    "epoch time delta and orbital element drifts in a stateless, read-only operation. "
                    "Use this tool to track orbital decay or maneuver changes between baseline and updated TLEs; "
                    "use `validate_tles` to check single-set syntax, or `convert_tles` to export OMM/TLE formats. "
                    "Returns a structured drift report formatted per `format_type` (JSON array/object by default); "
                    "returns a structured JSON error payload if either input cannot be parsed."
                ),
                annotations=READ_ONLY_ANNOTATIONS,
                inputSchema={
                    "type": "object",
                    "properties": {
                        "old_content": {
                            "type": "string",
                            "description": "Baseline (earlier epoch) raw TLE text content containing one or more 2-line or 3-line TLE records.",
                        },
                        "new_content": {
                            "type": "string",
                            "description": "Target (later epoch) raw TLE text content containing corresponding 2-line or 3-line TLE records paired in order with `old_content`.",
                        },
                        "format_type": {
                            "type": "string",
                            "default": "json",
                            "description": "Output report serialization format: 'json' (default, returns structured JSON drift metrics) or human-readable text format (e.g., 'text' or 'markdown', if supported by the formatter).",
                        },
                    },
                    "required": ["old_content", "new_content"],
                },
            ),
        ]
    )


async def handle_call_tool(context, params) -> CallToolResult:
    name = params.name
    args = params.arguments or {}
    try:
        if name == "validate_tles":
            content = args.get("content", "")
            strict = args.get("strict", True)
            lines = content.splitlines()
            audit_results = []
            i = 0
            record_idx = 1
            while i < len(lines):
                if not lines[i].strip():
                    i += 1
                    continue
                sub = lines[i:i+3]
                try:
                    parsed, consumed = parse_tle_lines(sub, start_line_num=i+1, strict=strict)
                    warnings = validate_tle_record(parsed, strict=strict)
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
                    audit_results.append(AuditResult(status="ERROR", record_index=record_idx, errors=[e.to_dict()]))
                    i += 2
                    record_idx += 1

            report_str = generate_audit_report(audit_results, format_type="json")
            return CallToolResult(content=[TextContent(type="text", text=report_str)])

        elif name == "convert_tles":
            content = args.get("content", "")
            target_format = args.get("target_format", "omm-json")
            strict = args.get("strict", True)
            allow_lossy = args.get("allow_lossy", False)

            parsed_records = parse_records_from_content(content)
            if target_format == "omm-json":
                objs = [convert_to_omm_json(p) for p in parsed_records]
                return CallToolResult(content=[TextContent(type="text", text=json.dumps(objs, indent=2))])
            elif target_format == "omm-csv":
                csv_txt = convert_to_omm_csv_rows(parsed_records)
                return CallToolResult(content=[TextContent(type="text", text=csv_txt)])
            elif target_format == "tle":
                tle_strings, _ = convert_to_tle(parsed_records, allow_lossy=allow_lossy)
                return CallToolResult(content=[TextContent(type="text", text="\n".join(tle_strings))])
            else:
                raise ValueError(f"Unknown target format: {target_format}")

        elif name == "diff_tles":
            old_content = args.get("old_content", "")
            new_content = args.get("new_content", "")
            format_type = args.get("format_type", "json")

            old_recs = parse_records_from_content(old_content)
            new_recs = parse_records_from_content(new_content)

            diffs = []
            for o, n in zip(old_recs, new_recs):
                d = diff_two_records(o, n)
                diffs.append(d)

            rep = format_diff_report(diffs, format_type=format_type)
            return CallToolResult(content=[TextContent(type="text", text=rep)])

        else:
            raise ValueError(f"Unknown tool: {name}")

    except TLEError as err:
        return CallToolResult(content=[TextContent(type="text", text=json.dumps({"error": err.to_dict()}, indent=2))])
    except Exception as ex:
        return CallToolResult(content=[TextContent(type="text", text=json.dumps({"error": {"code": "E_INTERNAL", "message": str(ex)}}, indent=2))])

server = Server("tlegate-mcp-server")

@server.list_tools()
async def list_tools() -> list[Tool]:
    res = await handle_list_tools(None, None)
    return res.tools

@server.call_tool()
async def call_tool(name: str, arguments: dict) -> list[TextContent]:
    class DummyParams:
        def __init__(self, name, arguments):
            self.name = name
            self.arguments = arguments
    res = await handle_call_tool(None, DummyParams(name, arguments))
    return [c for c in res.content if isinstance(c, TextContent)]

async def main():
    async with stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            server.create_initialization_options()
        )

def run_mcp_server():
    import asyncio
    asyncio.run(main())

if __name__ == "__main__":
    run_mcp_server()
