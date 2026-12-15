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
from mcp.types import CallToolResult, ListToolsResult, TextContent, Tool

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


async def handle_list_tools(context, params) -> ListToolsResult:
    return ListToolsResult(
        tools=[
            Tool(
                name="validate_tles",
                description="Strictly validate TLE records in text content, returning structured audit report, error codes, and fix hints.",
                input_schema={
                    "type": "object",
                    "properties": {
                        "content": {"type": "string", "description": "Raw TLE file content"},
                        "strict": {"type": "boolean", "description": "Enforce strict rules", "default": True}
                    },
                    "required": ["content"]
                }
            ),
            Tool(
                name="convert_tles",
                description="Convert TLE records to target format (omm-json, omm-csv, tle).",
                input_schema={
                    "type": "object",
                    "properties": {
                        "content": {"type": "string"},
                        "target_format": {"type": "string", "enum": ["omm-json", "omm-csv", "tle"], "default": "omm-json"},
                        "strict": {"type": "boolean", "default": True},
                        "allow_lossy": {"type": "boolean", "default": False}
                    },
                    "required": ["content", "target_format"]
                }
            ),
            Tool(
                name="diff_tles",
                description="Compare two TLE sets (old and new) and compute orbital element drifts.",
                input_schema={
                    "type": "object",
                    "properties": {
                        "old_content": {"type": "string"},
                        "new_content": {"type": "string"},
                        "format_type": {"type": "string", "default": "json"}
                    },
                    "required": ["old_content", "new_content"]
                }
            )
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

server = Server(
    "tlegate-mcp-server",
    on_list_tools=handle_list_tools,
    on_call_tool=handle_call_tool
)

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
