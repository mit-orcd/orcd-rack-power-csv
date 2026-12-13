"""Shared test helpers. Every row, pod and rack value used in tests is invented."""

from __future__ import annotations

import copy
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

import pytest
from builders import FakePortal, to_toml

from rack_power_csv.cli import main
from rack_power_csv.portal.client import PortalClient
from rack_power_csv.settings import Settings, load_settings

REPO = Path(__file__).resolve().parents[1]
SOURCE = REPO / "src" / "rack_power_csv"
FIXTURES = Path(__file__).resolve().parent / "fixtures"

VALID_SETTINGS: dict[str, dict[str, object]] = {
    "portal": {
        "base_url": "https://portal.example.test/energy/pod/",
        "request_pause_seconds": 0.5,
        "request_timeout_seconds": 10,
        "max_attempts": 3,
        "retry_backoff_seconds": 2,
    },
    "auth": {"state_dir": "state", "login_timeout_seconds": 60},
    "paths": {"topology_file": "topology.json", "output_root": "../data"},
}


@pytest.fixture
def settings_tables() -> dict[str, dict[str, object]]:
    return copy.deepcopy(VALID_SETTINGS)


@pytest.fixture
def write_settings(tmp_path: Path):
    def write(tables: dict[str, dict[str, object]]) -> Path:
        path = tmp_path / "config" / "settings.toml"
        path.parent.mkdir(exist_ok=True)
        path.write_text(to_toml(tables))
        return path

    return write


@pytest.fixture
def settings(write_settings, settings_tables) -> Settings:
    return load_settings(write_settings(settings_tables))


@pytest.fixture
def fixed_time() -> datetime:
    return datetime(2026, 12, 13, 14, 25, 1, tzinfo=UTC)


@pytest.fixture
def portal(settings) -> FakePortal:
    return FakePortal(settings.portal.base_url)


@pytest.fixture
def sleeps() -> list[float]:
    return []


@pytest.fixture
def client(portal, settings, sleeps, fixed_time) -> PortalClient:
    return PortalClient(
        portal, settings.portal, clock=lambda: fixed_time, sleep=sleeps.append, timer=lambda: 0.0
    )


class FakeSession:
    """Stands in for the browser session: records how it was opened and any login."""

    def __init__(self) -> None:
        self.opened_visible: list[bool] = []
        self.logins: list[dict] = []

    def login(self, url: str, *, arrived, timeout_seconds: float) -> None:
        self.logins.append({"url": url, "arrived": arrived, "timeout_seconds": timeout_seconds})


@pytest.fixture
def run_cli(portal, settings, sleeps, write_settings, settings_tables, capsys):
    """Run the command line against the fake portal. Returns (exit code, stdout, stderr).

    The client here keeps real time, as the command line does, so that the
    times in a written run are consistent with each other.
    """
    settings_path = write_settings(settings_tables)
    client = PortalClient(portal, settings.portal, sleep=sleeps.append, timer=lambda: 0.0)

    session = FakeSession()

    @contextmanager
    def fake_connect(settings, *, visible=False):
        session.opened_visible.append(visible)
        yield client, session

    def run(*argv: str) -> tuple[int, str, str]:
        code = main(["--settings", str(settings_path), *argv], connect=fake_connect)
        captured = capsys.readouterr()
        return code, captured.out, captured.err

    run.session = session
    return run
