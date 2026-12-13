"""Turn one pod's JSON response into rack readings.

This is the only module that knows the response's field names and how the
portal numbers the two sides of a pod.
"""

from __future__ import annotations

import math

from rack_power_csv.model import RackReading, Side
from rack_power_csv.portal.errors import MalformedResponse

_ERROR = "error"
_POSITIONS = "cabinet"
_NAME = "name"
_NO_BUSPLUGS = "no_busplugs"
_DATA = "data"
_SIDE_INDEX = "bus_side_idx"
_BUS_A = "A"
_BUS_B = "B"
_ACTIVE_POWER = "active_power"

_SIDE_BY_INDEX = {1: Side.ODD, 2: Side.EVEN}


def parse_pod_response(payload: object) -> tuple[RackReading, ...]:
    """The racks present in a pod response, in the order the portal lists them.

    A position with no rack is ``null`` in the response and is skipped.
    """
    if not isinstance(payload, dict):
        raise MalformedResponse(f"expected a JSON object, got {type(payload).__name__}")
    if payload.get(_ERROR):
        raise MalformedResponse(f"the portal reported an error: {payload[_ERROR]!r}")
    positions = payload.get(_POSITIONS)
    if not isinstance(positions, list):
        raise MalformedResponse(f"the response has no {_POSITIONS!r} list")

    readings = tuple(_reading(entry) for entry in positions if entry is not None)
    names = [reading.rack for reading in readings]
    if len(set(names)) != len(names):
        raise MalformedResponse("the response lists the same rack more than once")
    return readings


def _reading(entry: object) -> RackReading:
    if not isinstance(entry, dict) or not isinstance(entry.get(_NAME), str) or not entry[_NAME]:
        raise MalformedResponse(f"a rack entry has no name: {str(entry)[:80]!r}")
    data = _mapping(entry.get(_DATA))
    return RackReading(
        rack=entry[_NAME],
        side=_SIDE_BY_INDEX.get(data.get(_SIDE_INDEX)),
        bus_a_w=_watts(_mapping(data.get(_BUS_A)).get(_ACTIVE_POWER)),
        bus_b_w=_watts(_mapping(data.get(_BUS_B)).get(_ACTIVE_POWER)),
        no_busplugs=entry.get(_NO_BUSPLUGS) is True,
    )


def _mapping(value: object) -> dict:
    return value if isinstance(value, dict) else {}


def _watts(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, int | float) or not math.isfinite(value):
        return None
    return float(value)
