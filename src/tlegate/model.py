"""
tlegate core models and exception definitions.
"""
from typing import Any

from pydantic import BaseModel, Field


class TLEError(Exception):
    """Structured error for TLE parsing, validation or conversion."""
    def __init__(
        self,
        code: str,
        message: str,
        file: str | None = None,
        line: int | None = None,
        column: int | None = None,
        field: str | None = None,
        expected: Any | None = None,
        actual: Any | None = None,
        fix_hint: str | None = None
    ):
        super().__init__(message)
        self.code = code
        self.message = message
        self.file = file
        self.line = line
        self.column = column
        self.field = field
        self.expected = expected
        self.actual = actual
        self.fix_hint = fix_hint

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "message": self.message,
            "file": self.file,
            "line": self.line,
            "column": self.column,
            "field": self.field,
            "expected": self.expected,
            "actual": self.actual,
            "fix_hint": self.fix_hint,
        }

class ParsedTLE(BaseModel):
    name: str | None = None
    catalog_number: int
    classification: str = "U"
    international_designator: str = ""
    epoch_year: int
    epoch_day: float
    ndot: float = 0.0
    nddot: float = 0.0
    bstar: float = 0.0
    ephemeris_type: int = 0
    element_set_number: int
    checksum1: int

    inclination: float
    right_ascension: float
    eccentricity: float
    arg_of_perigee: float
    mean_anomaly: float
    mean_motion: float
    revolution_number: int = 0
    checksum2: int

    raw_lines: list[str] = Field(default_factory=list)
    warnings: list[dict[str, Any]] = Field(default_factory=list)

class AuditResult(BaseModel):
    status: str  # "OK", "WARN", "ERROR"
    record_index: int
    satellite_name: str | None = None
    catalog_number: int | None = None
    errors: list[dict[str, Any]] = Field(default_factory=list)
    warnings: list[dict[str, Any]] = Field(default_factory=list)
    lossy_fields: list[str] = Field(default_factory=list)
