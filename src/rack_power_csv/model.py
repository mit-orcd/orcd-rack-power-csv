"""Plain data passed between modules. No behaviour beyond derived values."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


class Side(StrEnum):
    ODD = "odd"
    EVEN = "even"


class RackStatus(StrEnum):
    OK = "ok"
    NO_BUSPLUGS = "no_busplugs"
    MISSING = "missing"
    UNEXPECTED = "unexpected"
    FETCH_FAILED = "fetch_failed"


class SummaryLevel(StrEnum):
    POD = "pod"
    ROW = "row"
    TOTAL = "total"


@dataclass(frozen=True, slots=True)
class PodKey:
    """One row and pod pair. Both values are opaque text taken from the portal."""

    row: str
    pod: str

    def __str__(self) -> str:
        return f"row {self.row} pod {self.pod}"


@dataclass(frozen=True, slots=True)
class RackReading:
    """What one rack entry in a portal response says."""

    rack: str
    side: Side | None
    bus_a_w: float | None
    bus_b_w: float | None
    no_busplugs: bool

    @property
    def power_w(self) -> float | None:
        if self.bus_a_w is None or self.bus_b_w is None:
            return None
        return self.bus_a_w + self.bus_b_w


@dataclass(frozen=True, slots=True)
class RackRow:
    """One line of the rack CSV."""

    run_at: datetime
    fetched_at: datetime | None
    pod: PodKey
    rack: str
    side: Side | None
    bus_a_w: float | None
    bus_b_w: float | None
    power_w: float | None
    status: RackStatus


@dataclass(frozen=True, slots=True)
class SummaryRow:
    """One line of the summary CSV."""

    run_at: datetime
    level: SummaryLevel
    row: str | None
    pod: str | None
    power_w: float
    racks_expected: int
    racks_reported: int
    racks_unexpected: int

    @property
    def complete(self) -> bool:
        return self.racks_reported == self.racks_expected


@dataclass(frozen=True, slots=True)
class PodOutcome:
    """How fetching one pod went, for the run record."""

    pod: PodKey
    fetched_at: datetime | None
    attempts: int
    seconds: float | None
    error: str | None

    @property
    def ok(self) -> bool:
        return self.error is None
