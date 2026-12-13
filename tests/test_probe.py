from __future__ import annotations

import pytest
from builders import pod_payload, rack_entry

from rack_power_csv.cli import ExitCode
from rack_power_csv.model import PodKey
from rack_power_csv.portal import protocol
from rack_power_csv.portal.errors import LoginRequired, TransientError
from rack_power_csv.probe import run_probe
from rack_power_csv.topology import load_topology

ROWS, PODS = ["91", "92"], ["X", "Y"]
RACKS = {PodKey("91", "X"): ["rack-1", "rack-2"], PodKey("92", "Y"): ["rack-9"]}


def probe(client, fixed_time, messages=None):
    report = (messages if messages is not None else []).append
    return run_probe(client, generator="test", clock=lambda: fixed_time, report=report)


def test_one_page_request_then_one_request_per_advertised_pair_in_page_order(
    client, portal, fixed_time
):
    portal.serve_site(ROWS, PODS, RACKS)

    probe(client, fixed_time)

    assert portal.requests == [
        protocol.page_url(portal.base_url),
        *[portal.url_for(PodKey(row, pod)) for row in ROWS for pod in PODS],
    ]


def test_topology_records_what_the_portal_advertised_and_holds(client, portal, fixed_time):
    portal.serve_site(ROWS, PODS, RACKS)

    topology = probe(client, fixed_time)

    assert topology.advertised.rows == tuple(ROWS)
    assert topology.advertised.pods == tuple(PODS)
    assert topology.base_url == portal.base_url
    assert topology.generated_at == fixed_time
    assert {pod.key: pod.racks for pod in topology.pods} == {
        PodKey("91", "X"): ("rack-1", "rack-2"),
        PodKey("91", "Y"): (),
        PodKey("92", "X"): (),
        PodKey("92", "Y"): ("rack-9",),
    }


def test_progress_is_reported(client, portal, fixed_time):
    portal.serve_site(ROWS, PODS, RACKS)
    messages: list[str] = []

    probe(client, fixed_time, messages)

    assert messages[0].startswith("The portal advertises 2 rows and 2 pods; checking 4 pairs")
    assert "  row 91 pod X: 2 racks" in messages


def test_a_failing_pair_fails_the_whole_probe(client, portal, fixed_time):
    portal.serve_site(ROWS, PODS, RACKS)
    portal.serve_pod(PodKey("92", "X"), ConnectionError("down"))

    with pytest.raises(TransientError):
        probe(client, fixed_time)


def test_expired_login_stops_the_probe_at_once(client, portal, fixed_time):
    portal.serve_site(ROWS, PODS, RACKS)
    portal.serve_pod(PodKey("91", "X"), portal.login_detour())

    with pytest.raises(LoginRequired):
        probe(client, fixed_time)

    assert len(portal.pod_requests()) == 1


class TestProbeCommand:
    def test_writes_the_topology_file(self, run_cli, portal, settings):
        portal.serve_site(ROWS, PODS, RACKS)

        code, out, err = run_cli("probe")

        assert code == ExitCode.OK
        assert "new topology: 4 row and pod pairs, 2 with racks, 3 racks" in out
        assert f"Wrote {settings.paths.topology_file}" in out
        assert "row 92 pod Y: 1 racks" in err
        assert load_topology(settings.paths.topology_file).rack_count == 3

    def test_second_probe_reports_no_changes_and_leaves_the_file_alone(
        self, run_cli, portal, settings
    ):
        portal.serve_site(ROWS, PODS, RACKS)
        run_cli("probe")
        before = settings.paths.topology_file.read_bytes()

        code, out, _ = run_cli("probe")

        assert code == ExitCode.OK
        assert "No changes" in out
        assert settings.paths.topology_file.read_bytes() == before

    def test_changes_are_listed_and_written(self, run_cli, portal, settings):
        portal.serve_site(ROWS, PODS, RACKS)
        run_cli("probe")
        portal.serve_pod(
            PodKey("92", "Y"), pod_payload(rack_entry("rack-9"), rack_entry("rack-10"))
        )

        code, out, _ = run_cli("probe")

        assert code == ExitCode.OK
        assert "row 92 pod Y: rack added: rack-10" in out
        assert load_topology(settings.paths.topology_file).rack_count == 4

    def test_dry_run_writes_nothing(self, run_cli, portal, settings):
        portal.serve_site(ROWS, PODS, RACKS)

        code, out, _ = run_cli("probe", "--dry-run")

        assert code == ExitCode.OK
        assert "Dry run: nothing written" in out
        assert not settings.paths.topology_file.exists()

    def test_failure_leaves_the_existing_file_untouched(self, run_cli, portal, settings):
        portal.serve_site(ROWS, PODS, RACKS)
        run_cli("probe")
        before = settings.paths.topology_file.read_bytes()
        portal.serve_pod(PodKey("92", "Y"), ConnectionError("down"))

        code, out, err = run_cli("probe")

        assert code == ExitCode.PORTAL_FAILED
        assert out == ""
        assert "Could not read the portal after 3 attempt(s)" in err
        assert settings.paths.topology_file.read_bytes() == before

    def test_page_without_selectors_fails_without_writing(self, run_cli, portal, settings):
        portal.serve_page("<html><body>Maintenance</body></html>")

        code, _, err = run_cli("probe")

        assert code == ExitCode.PORTAL_FAILED
        assert "page layout may have changed" in err
        assert not settings.paths.topology_file.exists()

    def test_expired_login(self, run_cli, portal, settings):
        portal.serve_page(portal.login_detour())

        code, _, err = run_cli("probe")

        assert code == ExitCode.LOGIN_REQUIRED
        assert "auth login" in err
        assert not settings.paths.topology_file.exists()

    def test_an_invalid_existing_file_is_replaced(self, run_cli, portal, settings):
        portal.serve_site(ROWS, PODS, RACKS)
        settings.paths.topology_file.write_text("{")

        code, _, err = run_cli("probe")

        assert code == ExitCode.OK
        assert "Ignoring the existing topology file" in err
        assert load_topology(settings.paths.topology_file).rack_count == 3
