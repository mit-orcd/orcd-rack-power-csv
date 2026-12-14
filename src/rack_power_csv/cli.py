"""Write the current power use of every rack on the MGHPCC energy portal to CSV.

Three steps, each a subcommand: ``auth`` (log in once), ``probe`` (record which
rows, pods and racks the portal has) and ``collect`` (write one timestamped run).

This is the wiring layer. It is the only place that loads the settings and
topology files and the only place that opens a browser session; everything else
is handed what it needs.
"""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager
from enum import IntEnum
from pathlib import Path

from rack_power_csv import DISTRIBUTION, PROGRAM
from rack_power_csv.collect import run_collect
from rack_power_csv.output import OutputError, run_record, write_run
from rack_power_csv.portal import protocol
from rack_power_csv.portal.client import PortalClient
from rack_power_csv.portal.errors import LoginRequired, PortalError, SessionStateError
from rack_power_csv.portal.session import BrowserSession
from rack_power_csv.probe import run_probe
from rack_power_csv.schema import format_kilowatts
from rack_power_csv.settings import Settings, SettingsError, describe, load_settings
from rack_power_csv.summary import summarise
from rack_power_csv.timestamps import iso_utc, utc_now
from rack_power_csv.topology import (
    Topology,
    TopologyError,
    TopologyNotFound,
    checksum,
    describe_changes,
    load_topology,
    save_topology,
)

SETTINGS_ENVIRONMENT_VARIABLE = "RACK_POWER_CSV_SETTINGS"
DEFAULT_SETTINGS_FILE = Path("config") / "settings.toml"


def default_settings_file() -> Path:
    """The settings file used when none is named: the environment's choice, else the shipped one."""
    return Path(os.environ.get(SETTINGS_ENVIRONMENT_VARIABLE, DEFAULT_SETTINGS_FILE))


class ExitCode(IntEnum):
    OK = 0
    USAGE = 1
    LOGIN_REQUIRED = 2
    PORTAL_FAILED = 3
    INCOMPLETE = 4


Connect = Callable[..., AbstractContextManager[tuple[PortalClient, BrowserSession]]]
Handler = Callable[[Settings, argparse.Namespace, Connect], ExitCode]


@contextmanager
def connect(
    settings: Settings, *, visible: bool = False
) -> Iterator[tuple[PortalClient, BrowserSession]]:
    """Open the saved browser session and a portal client that uses it."""
    with BrowserSession(settings.auth, settings.portal.base_url, visible=visible) as session:
        request_get = session.request_get(settings.portal.request_timeout_seconds)
        yield PortalClient(request_get, settings.portal), session


def progress(message: str) -> None:
    print(message, file=sys.stderr, flush=True)


def auth_login(settings: Settings, args: argparse.Namespace, connect: Connect) -> ExitCode:
    base_url = settings.portal.base_url
    with connect(settings, visible=True) as (_, session):
        progress(
            f"Opening {protocol.redacted(base_url)} in a browser window. Complete the login "
            f"there within {settings.auth.login_timeout_seconds:.0f} seconds; "
            "the window closes by itself."
        )
        session.login(
            protocol.page_url(base_url),
            arrived=lambda url: protocol.is_portal_page(url, base_url),
            timeout_seconds=settings.auth.login_timeout_seconds,
        )
    # The login browser still holds every cookie from the sign-in. Check from a fresh
    # session, which has only what was saved, that what was saved is enough.
    with connect(settings) as (client, _):
        client.check_session()
    print(f"Logged in. Session saved in {settings.auth.state_dir}")
    return ExitCode.OK


def auth_status(settings: Settings, args: argparse.Namespace, connect: Connect) -> ExitCode:
    with connect(settings) as (client, _):
        client.check_session()
    print("Session is valid.")
    return ExitCode.OK


def probe(settings: Settings, args: argparse.Namespace, connect: Connect) -> ExitCode:
    path = settings.paths.topology_file
    previous = _previous_topology(path)
    with connect(settings) as (client, _):
        found = run_probe(client, generator=PROGRAM, clock=utc_now, report=progress)

    changes = describe_changes(previous, found)
    if not changes:
        print(f"No changes since the probe of {iso_utc(previous.generated_at)}; {path} kept as is.")
        return ExitCode.OK
    print("Changes:")
    for change in changes:
        print(f"  {change}")
    if args.dry_run:
        print("Dry run: nothing written.")
    else:
        save_topology(found, path)
        print(f"Wrote {path}")
    return ExitCode.OK


def _previous_topology(path: Path) -> Topology | None:
    try:
        return load_topology(path)
    except TopologyNotFound:
        return None
    except TopologyError as exc:
        progress(f"Ignoring the existing topology file: {exc}")
        return None


def collect(settings: Settings, args: argparse.Namespace, connect: Connect) -> ExitCode:
    topology = _topology_for_collect(settings)
    with connect(settings) as (client, _):
        progress(f"Reading {len(topology.populated)} pods.")
        result = run_collect(client, topology, clock=utc_now, report=progress)
    if len(result.failed) == len(result.outcomes):
        progress("Could not read any pod; nothing written.")
        return ExitCode.PORTAL_FAILED

    summary = summarise(result.run_at, result.rows)
    record = run_record(
        result,
        program=PROGRAM,
        settings=describe(settings),
        topology=topology,
        topology_checksum=checksum(settings.paths.topology_file),
    )
    directory = write_run(settings.paths.output_root, result, summary, record)

    total = summary[-1]
    print(f"Wrote {directory}")
    print(
        f"Total: {format_kilowatts(total.power_w)} kW from {total.racks_reported} "
        f"of {total.racks_expected} racks"
    )
    for outcome in result.failed:
        print(f"Not read: {outcome.pod}: {outcome.error}")
    if result.drifted:
        print(
            f"{len(result.drifted)} racks differ from the topology "
            f"(see the status column); run: {DISTRIBUTION} probe"
        )
    return ExitCode.INCOMPLETE if result.failed else ExitCode.OK


def _topology_for_collect(settings: Settings) -> Topology:
    try:
        topology = load_topology(settings.paths.topology_file)
    except TopologyNotFound as exc:
        raise TopologyError(f"{exc}; run: {DISTRIBUTION} probe") from None
    if topology.base_url != settings.portal.base_url:
        raise TopologyError(
            f"the topology was probed from {topology.base_url} but the settings point at "
            f"{settings.portal.base_url}; run: {DISTRIBUTION} probe"
        )
    if not topology.populated:
        raise TopologyError(f"the topology holds no racks; run: {DISTRIBUTION} probe")
    return topology


class _Parser(argparse.ArgumentParser):
    """Exits with the usage code, leaving argparse's default of 2 for login required."""

    def error(self, message: str) -> None:
        self.print_usage(sys.stderr)
        self.exit(ExitCode.USAGE, f"{self.prog}: error: {message}\n")


def build_parser() -> argparse.ArgumentParser:
    parser = _Parser(prog=DISTRIBUTION, description=__doc__.split("\n\n")[0])
    parser.add_argument(
        "--settings",
        type=Path,
        default=default_settings_file(),
        help=f"settings file; default ${SETTINGS_ENVIRONMENT_VARIABLE} or {DEFAULT_SETTINGS_FILE}",
    )
    parser.add_argument("--version", action="version", version=PROGRAM)
    commands = parser.add_subparsers(dest="command", required=True, parser_class=_Parser)

    auth = commands.add_parser("auth", help="manage the portal login")
    actions = auth.add_subparsers(dest="action", required=True, parser_class=_Parser)
    _add(actions, "login", auth_login, "log in through a browser window and save the session")
    _add(actions, "status", auth_status, "check whether the saved session is still valid")

    probing = _add(commands, "probe", probe, "record which rows, pods and racks the portal has")
    probing.add_argument(
        "--dry-run", action="store_true", help="show what changed without writing the file"
    )
    _add(commands, "collect", collect, "write the current power of every rack as one run")
    return parser


def _add(commands, name: str, handler: Handler, help_text: str) -> argparse.ArgumentParser:
    command = commands.add_parser(name, help=help_text, description=help_text)
    command.set_defaults(handler=handler)
    return command


def main(argv: list[str] | None = None, *, connect: Connect = connect) -> int:
    args = build_parser().parse_args(argv)
    try:
        settings = load_settings(args.settings)
        return int(args.handler(settings, args, connect))
    except LoginRequired as exc:
        progress(f"Login required: {exc}")
        progress(f"Run: {DISTRIBUTION} auth login")
        return int(ExitCode.LOGIN_REQUIRED)
    except PortalError as exc:
        progress(f"Could not read the portal after {exc.attempts} attempt(s): {exc}")
        return int(ExitCode.PORTAL_FAILED)
    except (SettingsError, TopologyError, OutputError, SessionStateError) as exc:
        progress(f"Error: {exc}")
        return int(ExitCode.USAGE)


if __name__ == "__main__":
    sys.exit(main())
