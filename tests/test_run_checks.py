"""The run checker must pass a good run and catch each kind of damage.

The checker lives in evals/run_checks.py. It is what the live evals use to
judge a real run, so it is tested here against a synthetic run that contains
every rack status.
"""

from __future__ import annotations

import csv
import json
import shutil
from pathlib import Path

import pytest
from builders import make_topology, pod_payload, rack_entry
from run_checks import check_run
from run_checks import main as check_main

from rack_power_csv.cli import ExitCode
from rack_power_csv.model import PodKey
from rack_power_csv.topology import save_topology

ROWS, PODS = ["91", "92"], ["X", "Y"]
A, B, C = PodKey("91", "X"), PodKey("91", "Y"), PodKey("92", "X")
RACKS = {A: ["rack-1", "rack-2", "rack-3"], B: ["rack-4"], C: ["rack-5", "rack-6"]}


@pytest.fixture
def run(run_cli, portal, settings) -> Path:
    """A run holding every status: ok, missing, no_busplugs, unexpected and fetch_failed."""
    topology = make_topology(ROWS, PODS, RACKS, base_url=settings.portal.base_url)
    save_topology(topology, settings.paths.topology_file)
    portal.serve_site(ROWS, PODS, RACKS)
    portal.serve_pod(
        A,
        pod_payload(
            rack_entry("rack-1", a=1234.56, b=789.01),
            None,
            rack_entry("rack-3", a=0.0, b=0.0, no_busplugs=True),
            rack_entry("rack-new", side_index=2, a=7.0, b=1.0),
        ),
    )
    portal.serve_pod(B, ConnectionError("down"))

    code, _, _ = run_cli("collect")
    (directory,) = settings.paths.output_root.glob("*/*/*/*")

    assert code == ExitCode.INCOMPLETE
    return directory


def edit_csv(path: Path, change) -> None:
    with path.open(newline="") as handle:
        lines = list(csv.reader(handle))
    change(lines)
    with path.open("w", newline="") as handle:
        csv.writer(handle, lineterminator="\n").writerows(lines)


def cell(lines: list[list[str]], column: str, **where: str) -> tuple[list[str], int]:
    """The line matching ``where`` and the index of ``column`` in it."""
    header = lines[0]
    for line in lines[1:]:
        if all(line[header.index(name)] == value for name, value in where.items()):
            return line, header.index(column)
    raise AssertionError(f"no line where {where}")


def set_cell(name: str, column: str, value: str, **where: str):
    def damage(directory: Path) -> None:
        def change(lines: list[list[str]]) -> None:
            line, index = cell(lines, column, **where)
            line[index] = value

        edit_csv(directory / name, change)

    return damage


def drop_line(name: str, **where: str):
    def damage(directory: Path) -> None:
        edit_csv(directory / name, lambda lines: lines.remove(cell(lines, "row", **where)[0]))

    return damage


def total_first(directory: Path) -> None:
    edit_csv(directory / "summary.csv", lambda lines: lines.insert(1, lines.pop()))


def rename_column(directory: Path) -> None:
    edit_csv(directory / "racks.csv", lambda lines: lines[0].__setitem__(8, "watts"))


def forget_failed_pod(directory: Path) -> None:
    record = json.loads((directory / "run.json").read_text())
    for pod in record["pods"]:
        pod["ok"] = True
    (directory / "run.json").write_text(json.dumps(record))


def test_a_run_with_every_status_conforms(run):
    with (run / "racks.csv").open(newline="") as handle:
        statuses = {line["status"] for line in csv.DictReader(handle)}

    assert statuses == {"ok", "missing", "no_busplugs", "unexpected", "fetch_failed"}
    assert check_run(run) == []


@pytest.mark.parametrize(
    ("damage", "expected"),
    [
        (lambda d: (d / "run.json").unlink(), "expected exactly"),
        (lambda d: (d / "notes.txt").write_text("extra"), "expected exactly"),
        (rename_column, "racks.csv header is"),
        (set_cell("racks.csv", "power_w", "9999.0", rack="rack-1"), "is not power_w 9999.0"),
        (set_cell("racks.csv", "power_w", "9999.0", rack="rack-1"), "91 X: power_w is"),
        (set_cell("racks.csv", "power_w", "0.0", rack="rack-2"), "status missing but power_w"),
        (set_cell("racks.csv", "bus_a_w", "", rack="rack-5"), "a power cell is empty"),
        (set_cell("racks.csv", "status", "fine", rack="rack-5"), "unknown status 'fine'"),
        (set_cell("racks.csv", "side", "left", rack="rack-5"), "unknown side 'left'"),
        (set_cell("racks.csv", "fetched_at_utc", "", rack="rack-5"), "no fetch time"),
        (set_cell("racks.csv", "side", "odd", rack="rack-4"), "fetch_failed but some cells"),
        (
            set_cell("racks.csv", "run_at_utc", "2020-01-01T00:00:00Z", rack="rack-5"),
            "one run time",
        ),
        (drop_line("racks.csv", rack="rack-6"), "racks_expected is 2, recomputed 1"),
        (set_cell("summary.csv", "power_w", "1.0", level="total"), "total: power_w is 1.0"),
        (set_cell("summary.csv", "power_kw", "9.999", level="total"), "power_kw 9.999 is not"),
        (set_cell("summary.csv", "complete", "true", level="total"), "complete is true"),
        (set_cell("summary.csv", "racks_reported", "9", level="row", row="92"), "recomputed 2"),
        (drop_line("summary.csv", level="pod", pod="Y"), "do not match the pods and rows"),
        (set_cell("summary.csv", "level", "site", level="total"), "unknown summary level"),
        (total_first, "not in the order pod, row, total"),
        (forget_failed_pod, "disagree about which pods failed"),
        (lambda d: (d / "run.json").write_text("{"), "run.json is not valid JSON"),
    ],
)
def test_each_kind_of_damage_is_caught(run, damage, expected):
    damage(run)

    assert any(expected in problem for problem in check_run(run)), check_run(run)


def test_a_run_in_the_wrong_directory_is_caught(run):
    moved = run.with_name("20200101T000000Z")
    shutil.move(run, moved)

    assert any("directory should end in" in problem for problem in check_run(moved))


def test_command_line_reports_and_sets_the_exit_code(run, capsys):
    assert check_main([str(run)]) == 0
    assert capsys.readouterr().out == f"{run}: OK\n"

    (run / "run.json").unlink()

    assert check_main([str(run)]) == 1
    assert "1 problem(s)" in capsys.readouterr().out
    assert check_main([]) == 2
