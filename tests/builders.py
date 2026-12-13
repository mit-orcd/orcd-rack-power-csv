"""Builders for synthetic portal responses and a fake portal to serve them.

The response shapes mirror what the live portal returned on 2026-12-13 (see
docs/portal-recon-20261213.md). All rows, pods and rack names are invented.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime

from rack_power_csv.model import PodKey
from rack_power_csv.portal import protocol
from rack_power_csv.portal.client import FetchResponse
from rack_power_csv.portal.selectors import Advertised
from rack_power_csv.topology import PodTopology, Topology

LOGIN_URL = "https://login.example.test/authorize"


def to_toml(tables: dict[str, dict[str, object]]) -> str:
    lines: list[str] = []
    for table, body in tables.items():
        lines.append(f"[{table}]")
        for key, value in body.items():
            rendered = f'"{value}"' if isinstance(value, str) else str(value).lower()
            lines.append(f"{key} = {rendered}")
    return "\n".join(lines) + "\n"


def rack_entry(
    name: str,
    *,
    side_index: object = 1,
    a: object = 100.0,
    b: object = 50.0,
    no_busplugs: bool = False,
    alerts: bool = False,
) -> dict:
    def bus(label: str, power: object) -> dict:
        return {
            "name": label,
            "active_power": power,
            "current_l1_hires": 1.0,
            "current_l2_hires": 1.0,
            "current_l3_hires": 1.0,
        }

    entry = {
        "name": name,
        "type": "cabinet",
        "no_busplugs": no_busplugs,
        "data": {"bus_side_idx": side_index, "A": bus("A", a), "B": bus("B", b)},
    }
    if alerts:
        entry["alert_list"] = [{"rule": "some_rule", "message": "<div>ALERT</div>"}]
    return entry


def pod_payload(*positions: dict | None) -> dict:
    return {"cabinet": list(positions)}


def page_html(rows: Sequence[str | None], pods: Sequence[str | None]) -> str:
    def radios(name: str, values: Sequence[str | None]) -> str:
        return "".join(
            f'<label><input type="radio" name="{name}"'
            + (f' value="{value}"' if value is not None else "")
            + f">{value}</label>"
            for value in values
        )

    return (
        '<html><body><form id="podselect">'
        + radios(protocol.ROW_PARAM, rows)
        + radios(protocol.POD_PARAM, pods)
        + "</form></body></html>"
    )


class FakePortal:
    """A ``request_get`` that serves prepared answers and records what was asked.

    Each URL has a queue of outcomes; the last one repeats. An outcome is a
    ``FetchResponse`` to return or an exception to raise.
    """

    def __init__(self, base_url: str) -> None:
        self.base_url = base_url
        self.requests: list[str] = []
        self._outcomes: dict[str, list[FetchResponse | Exception]] = {}

    def __call__(self, url: str) -> FetchResponse:
        self.requests.append(url)
        queue = self._outcomes[url]
        outcome = queue.pop(0) if len(queue) > 1 else queue[0]
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    def serve_page(self, *outcomes: str | FetchResponse | Exception) -> None:
        url = protocol.page_url(self.base_url)
        self._outcomes[url] = [
            self.response(url, "text/html; charset=utf-8", o) if isinstance(o, str) else o
            for o in outcomes
        ]

    def serve_pod(self, pod: PodKey, *outcomes: dict | FetchResponse | Exception) -> None:
        url = protocol.pod_json_url(self.base_url, pod)
        self._outcomes[url] = [
            self.response(url, "application/json", json.dumps(o)) if isinstance(o, dict) else o
            for o in outcomes
        ]

    def response(self, url: str, content_type: str, text: str, status: int = 200) -> FetchResponse:
        return FetchResponse(status=status, content_type=content_type, url=url, text=text)

    def login_detour(self) -> FetchResponse:
        return FetchResponse(200, "text/html; charset=UTF-8", LOGIN_URL, "<html>log in</html>")

    def pod_requests(self) -> list[str]:
        page = protocol.page_url(self.base_url)
        return [url for url in self.requests if url != page]

    def url_for(self, pod: PodKey) -> str:
        return protocol.pod_json_url(self.base_url, pod)

    def serve_site(
        self,
        rows: Sequence[str],
        pods: Sequence[str],
        racks: Mapping[PodKey, Sequence[str]],
    ) -> None:
        """Serve the page and every advertised pair; pairs not in ``racks`` are empty."""
        self.serve_page(page_html(rows, pods))
        for row in rows:
            for pod in pods:
                key = PodKey(row, pod)
                names = racks.get(key, ())
                self.serve_pod(key, pod_payload(*[rack_entry(name) for name in names], None))


def make_topology(
    rows: Sequence[str],
    pods: Sequence[str],
    racks: Mapping[PodKey, Sequence[str]],
    *,
    base_url: str = "https://portal.example.test/energy/pod/",
    generated_at: datetime = datetime(2026, 12, 1, 8, 0, 0, tzinfo=UTC),
) -> Topology:
    return Topology(
        generated_at=generated_at,
        generator="test",
        base_url=base_url,
        advertised=Advertised(tuple(rows), tuple(pods)),
        pods=tuple(
            PodTopology(PodKey(row, pod), tuple(racks.get(PodKey(row, pod), ())))
            for row in rows
            for pod in pods
        ),
    )
