"""Collect: read the current power of every rack in the topology, once.

Each pod that has racks is fetched once. Every rack in the topology gets a row
with a status, so a rack that did not report is visible as such and is never
written as zero. The topology is read and never changed.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import datetime

from rack_power_csv.model import PodKey, PodOutcome, RackReading, RackRow, RackStatus
from rack_power_csv.portal.client import PortalClient
from rack_power_csv.portal.errors import LoginRequired, PortalError
from rack_power_csv.topology import PodTopology, Topology

_DRIFT = (RackStatus.MISSING, RackStatus.UNEXPECTED)


@dataclass(frozen=True, slots=True)
class CollectResult:
    run_at: datetime
    finished_at: datetime
    rows: tuple[RackRow, ...]
    outcomes: tuple[PodOutcome, ...]

    @property
    def failed(self) -> tuple[PodOutcome, ...]:
        """The pods that could not be fetched."""
        return tuple(outcome for outcome in self.outcomes if not outcome.ok)

    @property
    def drifted(self) -> tuple[RackRow, ...]:
        """Racks that have appeared or gone missing since the topology was probed."""
        return tuple(row for row in self.rows if row.status in _DRIFT)


def run_collect(
    client: PortalClient,
    topology: Topology,
    *,
    clock: Callable[[], datetime],
    report: Callable[[str], None],
) -> CollectResult:
    """One request per populated pod. An expired login stops the run at once."""
    run_at = clock()
    rows: list[RackRow] = []
    outcomes: list[PodOutcome] = []
    for pod in topology.populated:
        try:
            fetched = client.fetch_pod(pod.key)
        except LoginRequired:
            raise
        except PortalError as exc:
            outcomes.append(PodOutcome(pod.key, None, exc.attempts, None, str(exc)))
            rows += [
                _row(run_at, None, pod.key, rack, None, RackStatus.FETCH_FAILED)
                for rack in pod.racks
            ]
            report(f"  {pod.key}: failed: {exc}")
        else:
            outcomes.append(
                PodOutcome(pod.key, fetched.received_at, fetched.attempts, fetched.seconds, None)
            )
            rows += classify(run_at, fetched.received_at, pod, fetched.value)
            report(f"  {pod.key}: {len(fetched.value)} racks")
    return CollectResult(run_at, clock(), tuple(rows), tuple(outcomes))


def classify(
    run_at: datetime,
    fetched_at: datetime,
    pod: PodTopology,
    readings: Iterable[RackReading],
) -> list[RackRow]:
    """One row per rack in the topology, in topology order, then any unexpected racks."""
    reported = {reading.rack: reading for reading in readings}
    expected = set(pod.racks)
    rows = [
        _row(
            run_at,
            fetched_at,
            pod.key,
            rack,
            reported.get(rack),
            _expected_status(reported.get(rack)),
        )
        for rack in pod.racks
    ]
    rows += [
        _row(run_at, fetched_at, pod.key, rack, reading, RackStatus.UNEXPECTED)
        for rack, reading in reported.items()
        if rack not in expected
    ]
    return rows


def _expected_status(reading: RackReading | None) -> RackStatus:
    if reading is None or reading.power_w is None:
        return RackStatus.MISSING
    return RackStatus.NO_BUSPLUGS if reading.no_busplugs else RackStatus.OK


def _row(
    run_at: datetime,
    fetched_at: datetime | None,
    pod: PodKey,
    rack: str,
    reading: RackReading | None,
    status: RackStatus,
) -> RackRow:
    return RackRow(
        run_at=run_at,
        fetched_at=fetched_at,
        pod=pod,
        rack=rack,
        side=reading.side if reading else None,
        bus_a_w=reading.bus_a_w if reading else None,
        bus_b_w=reading.bus_b_w if reading else None,
        power_w=reading.power_w if reading else None,
        status=status,
    )
