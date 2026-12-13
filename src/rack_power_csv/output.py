"""Write one run to its own timestamped directory.

This module owns the directory layout, the file names and the run record's
field names. A run directory appears under its final name only once all three
files are complete, and an existing run is never overwritten.
"""

from __future__ import annotations

import csv
import json
import shutil
from collections.abc import Callable, Iterable, Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path

from rack_power_csv.collect import CollectResult
from rack_power_csv.model import SummaryRow
from rack_power_csv.schema import RACK_COLUMNS, SUMMARY_COLUMNS, render
from rack_power_csv.timestamps import compact_utc, iso_utc
from rack_power_csv.topology import Topology

RACKS_FILE = "racks.csv"
SUMMARY_FILE = "summary.csv"
RECORD_FILE = "run.json"


class OutputError(Exception):
    """A run could not be written."""


def run_directory(output_root: Path, run_at: datetime) -> Path:
    """Where the run that started at ``run_at`` belongs: year, month, day, then the run."""
    moment = run_at.astimezone(UTC)
    return output_root / f"{moment:%Y}" / f"{moment:%m}" / f"{moment:%d}" / compact_utc(moment)


def run_record(
    result: CollectResult,
    *,
    program: str,
    settings: Mapping[str, object],
    topology: Topology,
    topology_checksum: str,
) -> dict:
    """What happened in a run, for later diagnosis. Holds no cookies or tokens."""
    return {
        "program": program,
        "started_at": iso_utc(result.run_at),
        "finished_at": iso_utc(result.finished_at),
        "settings": settings,
        "topology": {
            "generated_at": iso_utc(topology.generated_at),
            "sha256": topology_checksum,
            "racks": topology.rack_count,
        },
        "pods": [
            {
                "row": outcome.pod.row,
                "pod": outcome.pod.pod,
                "ok": outcome.ok,
                "received_at": iso_utc(outcome.fetched_at) if outcome.fetched_at else None,
                "attempts": outcome.attempts,
                "seconds": None if outcome.seconds is None else round(outcome.seconds, 3),
                "error": outcome.error,
            }
            for outcome in result.outcomes
        ],
    }


def write_run(
    output_root: Path,
    result: CollectResult,
    summary: Sequence[SummaryRow],
    record: Mapping[str, object],
) -> Path:
    """Write the run's three files and return its directory."""
    final = run_directory(output_root, result.run_at)
    if final.exists():
        raise OutputError(f"{final} already exists; not overwriting it")
    partial = final.with_name(f".{final.name}.partial")
    shutil.rmtree(partial, ignore_errors=True)
    partial.mkdir(parents=True)
    try:
        _write_csv(partial / RACKS_FILE, RACK_COLUMNS, result.rows)
        _write_csv(partial / SUMMARY_FILE, SUMMARY_COLUMNS, summary)
        (partial / RECORD_FILE).write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
        partial.rename(final)
    except BaseException:
        shutil.rmtree(partial, ignore_errors=True)
        raise
    return final


def _write_csv(
    path: Path, columns: Mapping[str, Callable[[object], str]], records: Iterable[object]
) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(columns)
        writer.writerows(render(columns, record) for record in records)
