"""Check a run directory against the documented output contract.

    uv run python evals/run_checks.py <run directory> [<run directory> ...]

Prints the problems found in each run and exits non-zero if there are any.

This is deliberately independent of the code that writes a run: it reads the
files as plain CSV and JSON, states the contract itself (file names, headers,
status words), and recomputes every derived number. If the program and this
check ever disagree, one of them has regressed. The contract is described in
docs/reference.md.
"""

from __future__ import annotations

import csv
import json
import math
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

FILES = {"racks.csv", "summary.csv", "run.json"}
RACK_HEADER = [
    "run_at_utc",
    "fetched_at_utc",
    "row",
    "pod",
    "rack",
    "side",
    "bus_a_w",
    "bus_b_w",
    "power_w",
    "status",
]
SUMMARY_HEADER = [
    "run_at_utc",
    "level",
    "row",
    "pod",
    "power_w",
    "power_kw",
    "racks_expected",
    "racks_reported",
    "racks_unexpected",
    "complete",
]
WITH_VALUES = {"ok", "no_busplugs"}
WITHOUT_TOTAL = {"missing", "fetch_failed"}
STATUSES = WITH_VALUES | WITHOUT_TOTAL | {"unexpected"}
SIDES = {"odd", "even", ""}
LEVELS = ["pod", "row", "total"]
RECORD_KEYS = {"program", "started_at", "finished_at", "settings", "topology", "pods"}

TIME_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
DIRECTORY_FORMAT = "%Y%m%dT%H%M%SZ"
ROUNDING_W = 0.05  # each watt cell is written to one decimal place


def check_run(directory: Path) -> list[str]:
    """Every way ``directory`` departs from the contract. Empty means it conforms."""
    present = {path.name for path in directory.iterdir()} if directory.is_dir() else set()
    if present != FILES:
        return [f"expected exactly {sorted(FILES)}, found {sorted(present)}"]

    racks_header, racks = _read(directory / "racks.csv")
    summary_header, summary = _read(directory / "summary.csv")
    problems = []
    if racks_header != RACK_HEADER:
        problems.append(f"racks.csv header is {racks_header}")
    if summary_header != SUMMARY_HEADER:
        problems.append(f"summary.csv header is {summary_header}")
    if problems:
        return problems

    problems += _check_times(directory, racks, summary)
    problems += _check_racks(racks)
    problems += _check_summary(racks, summary)
    problems += _check_record(directory / "run.json", racks)
    return problems


def _read(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        rows = list(reader)
        return list(reader.fieldnames or []), rows


def _check_times(directory: Path, racks: list[dict], summary: list[dict]) -> list[str]:
    problems = []
    run_times = {line["run_at_utc"] for line in (*racks, *summary)}
    if len(run_times) != 1:
        return [f"expected one run time across both files, found {sorted(run_times)}"]
    try:
        run_at = datetime.strptime(run_times.pop(), TIME_FORMAT)
    except ValueError as exc:
        return [f"run time is not in the documented form: {exc}"]
    expected_path = [
        f"{run_at:%Y}",
        f"{run_at:%m}",
        f"{run_at:%d}",
        run_at.strftime(DIRECTORY_FORMAT),
    ]
    if list(directory.resolve().parts[-4:]) != expected_path:
        problems.append(f"directory should end in {'/'.join(expected_path)}")
    for rack in racks:
        fetched = rack["fetched_at_utc"]
        if fetched and datetime.strptime(fetched, TIME_FORMAT) < run_at:
            problems.append(f"{rack['rack']}: fetched before the run started")
    return problems


def _check_racks(racks: list[dict]) -> list[str]:
    problems = []
    seen = set()
    for rack in racks:
        name, status = rack["rack"], rack["status"]
        key = (rack["row"], rack["pod"], name)
        if key in seen:
            problems.append(f"{name}: listed more than once in its pod")
        seen.add(key)
        if not (rack["row"] and rack["pod"] and name):
            problems.append(f"a rack row lacks its row, pod or name: {rack}")
        if status not in STATUSES:
            problems.append(f"{name}: unknown status {status!r}")
        if rack["side"] not in SIDES:
            problems.append(f"{name}: unknown side {rack['side']!r}")

        a, b, total = (_number(rack[column]) for column in ("bus_a_w", "bus_b_w", "power_w"))
        if status in WITH_VALUES and None in (a, b, total):
            problems.append(f"{name}: status {status} but a power cell is empty")
        if status in WITHOUT_TOTAL and total is not None:
            problems.append(f"{name}: status {status} but power_w has a value")
        if status == "fetch_failed" and (a, b, rack["fetched_at_utc"], rack["side"]) != (
            None,
            None,
            "",
            "",
        ):
            problems.append(f"{name}: fetch_failed but some cells are filled")
        if status != "fetch_failed" and not rack["fetched_at_utc"]:
            problems.append(f"{name}: no fetch time")
        if None not in (a, b, total) and abs(a + b - total) > 3 * ROUNDING_W + 1e-9:
            problems.append(f"{name}: bus A {a} plus bus B {b} is not power_w {total}")
        if (a is None or b is None) and total is not None:
            problems.append(f"{name}: power_w given without both buses")
    return problems


def _check_summary(racks: list[dict], summary: list[dict]) -> list[str]:
    problems = []
    levels = [line["level"] for line in summary]
    if not set(levels) <= set(LEVELS):
        return [f"unknown summary level among {sorted(set(levels))}"]
    if levels != sorted(levels, key=LEVELS.index):
        problems.append("summary lines are not in the order pod, row, total")
    if levels.count("total") != 1:
        return [*problems, f"expected one total line, found {levels.count('total')}"]

    groups: dict[tuple[str, str, str], list[dict]] = defaultdict(list)
    for rack in racks:
        groups[("pod", rack["row"], rack["pod"])].append(rack)
        groups[("row", rack["row"], "")].append(rack)
        groups[("total", "", "")].append(rack)

    written = {(line["level"], line["row"], line["pod"]): line for line in summary}
    if len(written) != len(summary):
        problems.append("a summary line appears more than once")
    if set(written) != set(groups):
        problems.append(
            f"summary lines do not match the pods and rows in racks.csv: "
            f"{sorted(set(written) ^ set(groups))}"
        )
    for key in sorted(set(written) & set(groups)):
        problems += _check_summary_line(key, written[key], groups[key])

    pods = [line for line in summary if line["level"] == "pod"]
    rows = [line for line in summary if line["level"] == "row"]
    total = written.get(("total", "", ""))
    for row in rows:
        members = [pod for pod in pods if pod["row"] == row["row"]]
        problems += _check_adds_up(f"row {row['row']}", row, members)
    if total:
        problems += _check_adds_up("total", total, rows)
    return problems


def _check_summary_line(key: tuple[str, str, str], line: dict, members: list[dict]) -> list[str]:
    label = " ".join(part for part in key if part)
    expected = [rack for rack in members if rack["status"] != "unexpected"]
    reported = [rack for rack in expected if rack["power_w"]]
    power = math.fsum(float(rack["power_w"]) for rack in members if rack["power_w"])
    want = {
        "racks_expected": str(len(expected)),
        "racks_reported": str(len(reported)),
        "racks_unexpected": str(len(members) - len(expected)),
        "complete": "true" if len(reported) == len(expected) else "false",
    }
    problems = [
        f"{label}: {column} is {line[column]}, recomputed {value}"
        for column, value in want.items()
        if line[column] != value
    ]
    if abs(float(line["power_w"]) - power) > ROUNDING_W * (len(members) + 1):
        problems.append(f"{label}: power_w is {line['power_w']}, recomputed {power:.1f}")
    if abs(float(line["power_kw"]) * 1000 - float(line["power_w"])) > 0.5 + ROUNDING_W:
        problems.append(f"{label}: power_kw {line['power_kw']} is not power_w {line['power_w']}")
    return problems


def _check_adds_up(label: str, whole: dict, parts: list[dict]) -> list[str]:
    problems = []
    for column in ("racks_expected", "racks_reported", "racks_unexpected"):
        if int(whole[column]) != sum(int(part[column]) for part in parts):
            problems.append(f"{label}: {column} is not the sum of its parts")
    difference = abs(float(whole["power_w"]) - math.fsum(float(part["power_w"]) for part in parts))
    if difference > ROUNDING_W * (len(parts) + 1):
        problems.append(f"{label}: power_w differs from the sum of its parts by {difference:.1f} W")
    return problems


def _check_record(path: Path, racks: list[dict]) -> list[str]:
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return [f"run.json is not valid JSON: {exc}"]
    if not isinstance(record, dict) or set(record) != RECORD_KEYS:
        return [f"run.json should have the keys {sorted(RECORD_KEYS)}"]
    problems = []
    recorded = {(pod["row"], pod["pod"]): pod for pod in record["pods"]}
    in_file = {(rack["row"], rack["pod"]) for rack in racks}
    if set(recorded) != in_file:
        problems.append("run.json lists different pods from racks.csv")
    failed_in_record = {key for key, pod in recorded.items() if not pod["ok"]}
    failed_in_file = {(r["row"], r["pod"]) for r in racks if r["status"] == "fetch_failed"}
    if failed_in_record != failed_in_file:
        problems.append("run.json and racks.csv disagree about which pods failed")
    if any(word in path.read_text(encoding="utf-8").lower() for word in ("cookie", "token")):
        problems.append("run.json mentions cookies or tokens")
    return problems


def _number(cell: str) -> float | None:
    return float(cell) if cell else None


def main(arguments: list[str]) -> int:
    if not arguments:
        print(__doc__.strip().splitlines()[2].strip(), file=sys.stderr)
        return 2
    failures = 0
    for argument in arguments:
        problems = check_run(Path(argument))
        failures += bool(problems)
        print(f"{argument}: {'OK' if not problems else f'{len(problems)} problem(s)'}")
        for problem in problems:
            print(f"  - {problem}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
