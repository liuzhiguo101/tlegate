# tlegate

> Offline-first, strictly-validated, batch-capable, diffable satellite TLE / OMM conversion and audit engine (CLI + MCP).

[![License: Apache-2.0](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](https://opensource.org/licenses/Apache-2.0)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%28%2B%29-blue.svg)](https://www.python.org/)
[![Pytest CI](https://img.shields.io/badge/pytest-passing-green.svg)](https://pytest.org/)
[![tlegate MCP server – quality and maintenance score on Glama](https://glama.ai/mcp/servers/liuzhiguo101/tlegate/badges/score.svg)](https://glama.ai/mcp/servers/liuzhiguo101/tlegate)
---

## Core Pain Points & Architectural Superiority

Legacy orbital mechanics workflows often rely on implicit error tolerance (silently accepting corrupted TLE checksums or malformed fixed-width columns), heavy GPL-licensed core dependencies (like SGP4/Skyfield), and lack structural traceability or batch differential auditing.

`tlegate` is built from scratch as a **clean-room, pure Python implementation**:
1. **Strict Validation Engine**: Zero silent failures. Any line length error, checksum corruption (`E_CHECKSUM`), or field range violation throws structured error codes with exact file paths, 1-based line numbers, columns, and human-readable fix hints.
2. **Offline-First & Air-Gapped**: Zero network telemetry or external orbital servers required.
3. **High-Volume & Deterministic**: Benchmarked to process 5,000+ satellite records in seconds with deterministic output ordering.
4. **Multi-Format Interoperability**: Seamlessly converts between Classic TLE (2LE/3LE), CCSDS Orbit Mean-Elements Message (OMM) JSON, and OMM CSV.
5. **Model Context Protocol (MCP) Ready**: Exposes tools for LLM agents (Claude Desktop, Cursor, Claude Code, Hermes) to audit and convert TLE/OMM data securely.

---

## Installation

```bash
pip install tlegate
```
Or for development with dev dependencies:
```bash
pip install -e ".[dev]"
```

---

## Quick Start

### 1. Validate a TLE File
```bash
python -m tlegate.cli validate tests/fixtures/golden_30.json --strict
```

### 2. Convert TLE to OMM JSON
```bash
python -m tlegate.cli convert input.tle --to omm-json --out omm.json
```


### 3. Compute Differential (Diff) between Two TLE Versions
```bash
python -m tlegate.cli diff old.tle new.tle --format json
```

---

## Complete CLI Command Manual

### `validate`
Validates TLE or OMM records with strict compliance checks (Exit codes: `0` OK, `2` WARN, `3` ERROR).
- **Syntax**: `tlegate validate <file> [OPTIONS]`
- **Options**:
  - `--strict / --no-strict`: Enforce strict rule checks (default: `strict`).
  - `--report <path>`: Output structured audit report JSON/markdown/text.
  - `--report-format <format>`: `json`, `markdown`, or `text` (default: `json`).

### `convert`
Converts orbital data between TLE and OMM formats.
- **Syntax**: `tlegate convert <file> [OPTIONS]`
- **Options**:
    - `--to <format>`: Target format (`omm-json`, `omm-csv`, `tle`, default: `omm-json`).
    - `--strict / --no-strict`: Enforce strict validation rules (default: `strict`).
    - `--allow-lossy / --no-allow-lossy`: Permit truncation for NORAD catalog numbers > 99,999 in classic TLE format.
    - `--out <path>`: Output file path.
    - `--report <path>`: Path to output audit report.
    - `--report-format <format>`: Report format (`json`, `markdown`, `text`, default: `json`).

### `diff`
Computes differential changes across two TLE/OMM snapshots.
- **Syntax**: `tlegate diff <old_file> <new_file> [OPTIONS]`
- **Options**:
  - `--format <format>`: Output format (`json`, `markdown`, or `text`, default: `text`).


### `mcp`
Starts the Model Context Protocol (MCP) server over stdio.
- **Syntax**: `tlegate mcp`

### `demo`
Runs built-in verification sandbox and demo routines.
- **Syntax**: `tlegate demo`

---

## Lossy Audit & Orbital Drift Disclaimer

> **IMPORTANT DISCLAIMER**:
> 1. **Classic TLE 5-Digit Limitation**: Classic Two-Line Element sets allocate exactly 5 characters for satellite catalog numbers (00001 to 99999). When processing constellations exceeding 100,000 objects, converting to classic TLE format is inherently lossy. `tlegate` enforces an explicit `--allow-lossy` flag and logs warnings for any catalog number truncation. Use CCSDS OMM JSON/CSV for modern mega-constellations.
> 2. **Orbital Perturbations**: `tlegate` provides syntax auditing, mean-elements conversion, and differential tracking. It does not replace high-fidelity SGP4/SDP4 numerical propagation for conjunction assessment or collision avoidance maneuvers.

---

## MCP Server Integration Configuration

To connect `tlegate`'s MCP server to AI clients (Claude Desktop, Cursor, Claude Code, Hermes), add the following entry to your `mcpServers` configuration file:

```json
{
  "mcpServers": {
    "tlegate": {
      "command": "python",
      "args": [
        "-m",
        "tlegate.mcp"
      ]
    }
  }
}
```

---

## License

Distributed under the **Apache-2.0 License**. See `LICENSE` for more information.


## Use Cases & FAQ

### How to convert CCSDS OMM JSON to TLE without losing precision?
CCSDS OMM uses floating-point fields while NORAD TLE enforces fixed-width decimal truncation (e.g., 7 decimal places for eccentricity). `tlegate convert input.json --to tle` explicitly audits and warns about every lossy field truncation before outputting TLE lines.

### How to validate NORAD TLE checksums and line lengths in Python or CLI?
Run `tlegate validate data.tle --strict` via CLI, or invoke the `validate_tles` tool via the built-in MCP server to verify 69-character line lengths, Modulo-10 checksums, and orbital parameter bounds offline.

### How to detect satellite orbit drift between two TLE epochs?
Run `tlegate diff old.tle new.tle` (or call `diff_tles` via MCP) to compute epoch time spans and element deltas (semi-major axis, eccentricity, inclination, RAAN, argument of perigee, mean anomaly, and mean motion).

## Enterprise & Commercial Support

Looking for **high-volume constellation monitoring (10,000+ objects)**, **automated maneuver confidence scoring**, **CCSDS compliance audit reports**, or **private on-premise deployment**?
- Open an issue using our [Feature Request / Enterprise Inquiry](.github/ISSUE_TEMPLATE/feature_request.md) template.
- For commercial licensing and custom engineering support, contact: `irontechmark@gmail.com`.

<!-- mcp-name: io.github.liuzhiguo101/tlegate -->
