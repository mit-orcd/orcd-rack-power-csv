"""Checks against the live portal. They need a valid login and are run on purpose:

    uv run pytest evals

They are not part of ``uv run pytest``. They make about as many requests as one
``collect`` plus three, paced as usual, and write only to a temporary directory.

A failure here means one of three things, and the message says which: the login
has expired, the portal has changed in a way the program does not expect, or the
program has regressed. See docs/testing.md. One further check makes no request:
it judges what the saved login holds.
"""

from __future__ import annotations

from urllib.parse import urlsplit

import pytest
from builders import to_toml
from run_checks import check_run
from state_checks import check_state

from rack_power_csv.cli import ExitCode, connect, default_settings_file, main
from rack_power_csv.settings import describe, load_settings
from rack_power_csv.topology import TopologyNotFound, load_topology

PROBE_ADVICE = "the topology file is out of date; run: uv run rack-power-csv probe"


@pytest.fixture(scope="module")
def settings_file():
    """The settings file the command line would use, so the evals read the same portal."""
    return default_settings_file()


@pytest.fixture(scope="module")
def settings(settings_file):
    return load_settings(settings_file)


@pytest.fixture(scope="module")
def topology(settings):
    try:
        return load_topology(settings.paths.topology_file)
    except TopologyNotFound:
        pytest.exit("No topology file. Run: uv run rack-power-csv probe", returncode=2)


@pytest.fixture(scope="module", autouse=True)
def logged_in(settings_file):
    code = main(["--settings", str(settings_file), "auth", "status"])
    if code == ExitCode.LOGIN_REQUIRED:
        pytest.exit("No valid portal login. Run: uv run rack-power-csv auth login", returncode=2)
    if code != ExitCode.OK:
        pytest.exit(
            f"Could not reach the portal named in {settings_file}. "
            "Is portal.base_url set? See docs/howto/use-install.md",
            returncode=2,
        )


def test_portal_page_still_advertises_its_rows_and_pods(settings, topology):
    with connect(settings) as (client, _):
        advertised = client.fetch_advertised().value

    assert advertised.rows, "no rows read from the portal page"
    assert advertised.pods, "no pods read from the portal page"
    assert advertised == topology.advertised, PROBE_ADVICE


def test_one_pod_still_parses_into_complete_readings(settings, topology):
    pod = topology.populated[0]
    with connect(settings) as (client, _):
        readings = client.fetch_pod(pod.key).value

    assert readings, f"{pod.key} returned no racks"
    assert {reading.rack for reading in readings} == set(pod.racks), PROBE_ADVICE
    assert all(reading.side is not None for reading in readings), "a rack has no known side"
    assert all(reading.power_w is not None for reading in readings), "a rack has no power value"


def test_collect_writes_a_run_that_conforms_to_the_contract(settings, topology, tmp_path):
    tables = describe(settings)
    tables["paths"]["output_root"] = str(tmp_path / "data")
    settings_file = tmp_path / "settings.toml"
    settings_file.write_text(to_toml(tables))

    code = main(["--settings", str(settings_file), "collect"])
    runs = list((tmp_path / "data").glob("*/*/*/*"))

    assert code == ExitCode.OK, f"collect exited with {ExitCode(code).name}"
    assert len(runs) == 1
    assert check_run(runs[0]) == []
    racks = (runs[0] / "racks.csv").read_text().splitlines()[1:]
    assert len(racks) >= topology.rack_count


def test_saved_login_holds_only_what_the_portal_needs(settings):
    """Makes no request: it reads the state directory and judges what is there."""
    host = urlsplit(settings.portal.base_url).hostname

    assert check_state(settings.auth.state_dir, host) == []
