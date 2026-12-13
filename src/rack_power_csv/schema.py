"""The CSV schemas: column names, their order, and how each cell is formatted.

Each schema is an ordered mapping from column name to the function that renders
that cell. Writers and tests use these mappings; column names are written
nowhere else.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import datetime

from rack_power_csv.model import RackRow, SummaryRow
from rack_power_csv.timestamps import iso_utc

WATTS_PER_KILOWATT = 1000.0


def format_watts(value: float | None) -> str:
    return "" if value is None else f"{value:.1f}"


def format_kilowatts(watts: float) -> str:
    return f"{watts / WATTS_PER_KILOWATT:.3f}"


def format_time(moment: datetime | None) -> str:
    return "" if moment is None else iso_utc(moment)


def format_text(value: str | None) -> str:
    return "" if value is None else str(value)


def format_flag(value: bool) -> str:
    return "true" if value else "false"


RACK_COLUMNS: Mapping[str, Callable[[RackRow], str]] = {
    "run_at_utc": lambda r: format_time(r.run_at),
    "fetched_at_utc": lambda r: format_time(r.fetched_at),
    "row": lambda r: r.pod.row,
    "pod": lambda r: r.pod.pod,
    "rack": lambda r: r.rack,
    "side": lambda r: format_text(r.side),
    "bus_a_w": lambda r: format_watts(r.bus_a_w),
    "bus_b_w": lambda r: format_watts(r.bus_b_w),
    "power_w": lambda r: format_watts(r.power_w),
    "status": lambda r: format_text(r.status),
}

SUMMARY_COLUMNS: Mapping[str, Callable[[SummaryRow], str]] = {
    "run_at_utc": lambda s: format_time(s.run_at),
    "level": lambda s: format_text(s.level),
    "row": lambda s: format_text(s.row),
    "pod": lambda s: format_text(s.pod),
    "power_w": lambda s: format_watts(s.power_w),
    "power_kw": lambda s: format_kilowatts(s.power_w),
    "racks_expected": lambda s: str(s.racks_expected),
    "racks_reported": lambda s: str(s.racks_reported),
    "racks_unexpected": lambda s: str(s.racks_unexpected),
    "complete": lambda s: format_flag(s.complete),
}


def render(columns: Mapping[str, Callable[[object], str]], record: object) -> list[str]:
    """One CSV line for ``record`` under the given schema."""
    return [cell(record) for cell in columns.values()]
