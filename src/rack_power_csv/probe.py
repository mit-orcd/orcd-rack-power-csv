"""Probe: find out which rows, pods and racks the portal has.

The rows and pods come from the selectors on the portal page, and from nowhere
else. Each advertised pair is then asked once for its racks. Nothing is guessed
and nothing beyond what the page advertises is requested.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime

from rack_power_csv.model import PodKey
from rack_power_csv.portal.client import PortalClient
from rack_power_csv.topology import PodTopology, Topology


def run_probe(
    client: PortalClient,
    *,
    generator: str,
    clock: Callable[[], datetime],
    report: Callable[[str], None],
) -> Topology:
    """One page request, then one request per advertised pair.

    Any failure propagates, so a topology is either complete or not produced.
    """
    advertised = client.fetch_advertised().value
    report(
        f"The portal advertises {len(advertised.rows)} rows and {len(advertised.pods)} pods; "
        f"checking {len(advertised.rows) * len(advertised.pods)} pairs."
    )
    pods = []
    for row in advertised.rows:
        for pod in advertised.pods:
            key = PodKey(row, pod)
            racks = tuple(reading.rack for reading in client.fetch_pod(key).value)
            report(f"  {key}: {len(racks)} racks")
            pods.append(PodTopology(key, racks))
    return Topology(
        generated_at=clock(),
        generator=generator,
        base_url=client.base_url,
        advertised=advertised,
        pods=tuple(pods),
    )
