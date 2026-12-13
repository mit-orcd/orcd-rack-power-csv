"""Summarise one run by pod, by row and in total.

The summary is computed from the rack rows and from nothing else, so the two
output files cannot disagree.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from datetime import datetime

from rack_power_csv.model import PodKey, RackRow, RackStatus, SummaryLevel, SummaryRow


def summarise(run_at: datetime, rows: Sequence[RackRow]) -> tuple[SummaryRow, ...]:
    """Pod lines, then row lines, then the total, each in order of first appearance."""
    by_pod: dict[PodKey, list[RackRow]] = {}
    by_row: dict[str, list[RackRow]] = {}
    for row in rows:
        by_pod.setdefault(row.pod, []).append(row)
        by_row.setdefault(row.pod.row, []).append(row)
    return (
        *(
            _line(run_at, SummaryLevel.POD, key.row, key.pod, racks)
            for key, racks in by_pod.items()
        ),
        *(_line(run_at, SummaryLevel.ROW, name, None, racks) for name, racks in by_row.items()),
        _line(run_at, SummaryLevel.TOTAL, None, None, rows),
    )


def _line(
    run_at: datetime,
    level: SummaryLevel,
    row: str | None,
    pod: str | None,
    racks: Sequence[RackRow],
) -> SummaryRow:
    expected = [rack for rack in racks if rack.status is not RackStatus.UNEXPECTED]
    return SummaryRow(
        run_at=run_at,
        level=level,
        row=row,
        pod=pod,
        power_w=math.fsum(rack.power_w for rack in racks if rack.power_w is not None),
        racks_expected=len(expected),
        racks_reported=sum(1 for rack in expected if rack.power_w is not None),
        racks_unexpected=len(racks) - len(expected),
    )
