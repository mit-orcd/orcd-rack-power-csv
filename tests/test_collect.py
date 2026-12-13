from __future__ import annotations

import csv
import json

import pytest
from builders import make_topology, pod_payload, rack_entry
from run_checks import check_run

from rack_power_csv import output, schema
from rack_power_csv.cli import ExitCode
from rack_power_csv.collect import run_collect
from rack_power_csv.model import PodKey, RackStatus, Side
from rack_power_csv.portal.errors import LoginRequired
from rack_power_csv.topology import save_topology

ROWS, PODS = ["91", "92"], ["X", "Y"]
A, B, C = PodKey("91", "X"), PodKey("91", "Y"), PodKey("92", "X")
EMPTY = PodKey("92", "Y")
RACKS = {A: ["rack-1", "rack-2", "rack-3"], B: ["rack-4"], C: ["rack-5", "rack-6"]}


@pytest.fixture
def topology(settings):
    return make_topology(ROWS, PODS, RACKS, base_url=settings.portal.base_url)


@pytest.fixture
def healthy(portal):
    """Every rack in the topology reports 100 W on bus A and 50 W on bus B."""
    portal.serve_site(ROWS, PODS, RACKS)
    return portal


def collect(client, topology, fixed_time, messages=None):
    report = (messages if messages is not None else []).append
    return run_collect(client, topology, clock=lambda: fixed_time, report=report)


def statuses(result) -> dict[str, RackStatus]:
    return {row.rack: row.status for row in result.rows}


def test_healthy_run(client, healthy, topology, fixed_time):
    result = collect(client, topology, fixed_time)

    assert [row.rack for row in result.rows] == [f"rack-{n}" for n in range(1, 7)]
    assert set(statuses(result).values()) == {RackStatus.OK}
    assert all(row.power_w == 150.0 for row in result.rows)
    assert all(row.run_at == fixed_time and row.fetched_at == fixed_time for row in result.rows)
    assert all(row.side is Side.ODD for row in result.rows)
    assert [(o.pod, o.ok, o.attempts) for o in result.outcomes] == [
        (A, True, 1),
        (B, True, 1),
        (C, True, 1),
    ]
    assert result.failed == ()
    assert result.drifted == ()


def test_pairs_with_no_racks_are_not_fetched(client, healthy, topology, fixed_time):
    collect(client, topology, fixed_time)

    assert healthy.requests == [healthy.url_for(A), healthy.url_for(B), healthy.url_for(C)]
    assert healthy.url_for(EMPTY) not in healthy.requests


def test_each_status(client, healthy, topology, fixed_time):
    healthy.serve_pod(
        A,
        pod_payload(
            rack_entry("rack-1", a=0.0, b=0.0, no_busplugs=True),
            None,
            rack_entry("rack-3", a=None),
            rack_entry("rack-new", side_index=2, a=7.0, b=1.0),
        ),
    )

    result = collect(client, topology, fixed_time)
    rows = {row.rack: row for row in result.rows}

    assert statuses(result) == {
        "rack-1": RackStatus.NO_BUSPLUGS,
        "rack-2": RackStatus.MISSING,
        "rack-3": RackStatus.MISSING,
        "rack-new": RackStatus.UNEXPECTED,
        "rack-4": RackStatus.OK,
        "rack-5": RackStatus.OK,
        "rack-6": RackStatus.OK,
    }
    assert rows["rack-1"].power_w == 0.0
    assert (rows["rack-2"].power_w, rows["rack-2"].side) == (None, None)
    assert (rows["rack-3"].bus_a_w, rows["rack-3"].bus_b_w, rows["rack-3"].power_w) == (
        None,
        50.0,
        None,
    )
    assert (rows["rack-new"].power_w, rows["rack-new"].side) == (8.0, Side.EVEN)
    assert [row.rack for row in result.rows][:4] == ["rack-1", "rack-2", "rack-3", "rack-new"]
    assert {row.rack for row in result.drifted} == {"rack-2", "rack-3", "rack-new"}


def test_a_failed_pod_is_recorded_and_does_not_stop_the_others(
    client, healthy, topology, fixed_time
):
    healthy.serve_pod(A, ConnectionError("down"))
    messages: list[str] = []

    result = collect(client, topology, fixed_time, messages)
    failed_rows = [row for row in result.rows if row.pod == A]

    assert [row.status for row in failed_rows] == [RackStatus.FETCH_FAILED] * 3
    assert all(row.power_w is None and row.fetched_at is None for row in failed_rows)
    assert [row.status for row in result.rows if row.pod != A] == [RackStatus.OK] * 3
    assert [(o.pod, o.attempts, o.fetched_at) for o in result.failed] == [(A, 3, None)]
    assert "ConnectionError" in result.failed[0].error
    assert any("row 91 pod X: failed" in message for message in messages)
    assert result.drifted == ()


def test_expired_login_stops_the_run(client, healthy, topology, fixed_time):
    healthy.serve_pod(B, healthy.login_detour())

    with pytest.raises(LoginRequired):
        collect(client, topology, fixed_time)

    assert healthy.url_for(C) not in healthy.requests


class TestCollectCommand:
    @pytest.fixture
    def probed(self, topology, settings):
        save_topology(topology, settings.paths.topology_file)

    def runs(self, settings) -> list:
        return sorted(settings.paths.output_root.glob("*/*/*/*"))

    def read(self, directory, name) -> list[dict[str, str]]:
        with (directory / name).open(newline="") as handle:
            return list(csv.DictReader(handle))

    def test_writes_one_run(self, run_cli, healthy, probed, settings):
        code, out, err = run_cli("collect")
        (directory,) = self.runs(settings)
        racks = self.read(directory, output.RACKS_FILE)
        summary = self.read(directory, output.SUMMARY_FILE)
        record = json.loads((directory / output.RECORD_FILE).read_text())

        assert code == ExitCode.OK
        assert f"Wrote {directory}" in out
        assert "Total: 0.900 kW from 6 of 6 racks" in out
        assert "Reading 3 pods" in err
        assert sorted(p.name for p in directory.iterdir()) == [
            "racks.csv",
            "run.json",
            "summary.csv",
        ]
        assert list(racks[0]) == list(schema.RACK_COLUMNS)
        assert len(racks) == 6
        assert list(summary[0]) == list(schema.SUMMARY_COLUMNS)
        assert [line["level"] for line in summary] == ["pod"] * 3 + ["row"] * 2 + ["total"]
        assert summary[-1]["power_w"] == "900.0"
        assert summary[-1]["complete"] == "true"
        assert len(record["pods"]) == 3
        assert record["settings"]["portal"]["base_url"] == settings.portal.base_url
        assert len({line["run_at_utc"] for line in (*racks, *summary)}) == 1
        assert check_run(directory) == []

    def test_without_a_topology_says_to_probe(self, run_cli, healthy, settings):
        code, _, err = run_cli("collect")

        assert code == ExitCode.USAGE
        assert "run: rack-power-csv probe" in err
        assert healthy.requests == []
        assert self.runs(settings) == []

    def test_topology_from_another_portal_is_refused(self, run_cli, healthy, settings):
        elsewhere = make_topology(ROWS, PODS, RACKS, base_url="https://old.example.test/pod/")
        save_topology(elsewhere, settings.paths.topology_file)

        code, _, err = run_cli("collect")

        assert code == ExitCode.USAGE
        assert "was probed from https://old.example.test/pod/" in err
        assert healthy.requests == []

    def test_topology_with_no_racks_is_refused(self, run_cli, healthy, settings):
        save_topology(
            make_topology(ROWS, PODS, {}, base_url=settings.portal.base_url),
            settings.paths.topology_file,
        )

        code, _, err = run_cli("collect")

        assert code == ExitCode.USAGE
        assert "holds no racks" in err

    def test_a_failed_pod_still_writes_the_run_and_exits_incomplete(
        self, run_cli, healthy, probed, settings
    ):
        healthy.serve_pod(A, ConnectionError("down"))

        code, out, _ = run_cli("collect")
        (directory,) = self.runs(settings)
        total = self.read(directory, output.SUMMARY_FILE)[-1]

        assert code == ExitCode.INCOMPLETE
        assert "Not read: row 91 pod X" in out
        assert check_run(directory) == []
        assert "Total: 0.450 kW from 3 of 6 racks" in out
        assert (total["racks_expected"], total["racks_reported"], total["complete"]) == (
            "6",
            "3",
            "false",
        )

    def test_nothing_is_written_when_no_pod_can_be_read(self, run_cli, healthy, probed, settings):
        for pod in (A, B, C):
            healthy.serve_pod(pod, ConnectionError("down"))

        code, out, err = run_cli("collect")

        assert code == ExitCode.PORTAL_FAILED
        assert out == ""
        assert "nothing written" in err
        assert self.runs(settings) == []

    def test_expired_login_writes_nothing(self, run_cli, healthy, probed, settings):
        healthy.serve_pod(B, healthy.login_detour())

        code, _, err = run_cli("collect")

        assert code == ExitCode.LOGIN_REQUIRED
        assert "auth login" in err
        assert self.runs(settings) == []
        assert not settings.paths.output_root.exists()

    def test_drift_is_reported_but_is_still_success(self, run_cli, healthy, probed, settings):
        healthy.serve_pod(B, pod_payload(rack_entry("rack-4"), rack_entry("rack-new")))

        code, out, _ = run_cli("collect")
        (directory,) = self.runs(settings)
        total = self.read(directory, output.SUMMARY_FILE)[-1]

        assert code == ExitCode.OK
        assert "1 racks differ from the topology" in out
        assert check_run(directory) == []
        assert "run: rack-power-csv probe" in out
        assert (total["racks_unexpected"], total["complete"], total["power_w"]) == (
            "1",
            "true",
            "1050.0",
        )
