from __future__ import annotations

import csv
import json
import math
from datetime import UTC, datetime, timedelta, timezone

import pytest
from builders import make_topology

from rack_power_csv import output, schema
from rack_power_csv.collect import CollectResult
from rack_power_csv.model import PodKey, PodOutcome, RackRow, RackStatus, Side, SummaryLevel
from rack_power_csv.summary import summarise

RUN_AT = datetime(2026, 12, 13, 14, 25, 1, tzinfo=UTC)


def rack(row: str, pod: str, name: str, power: float | None, status=RackStatus.OK) -> RackRow:
    half = None if power is None else power / 2
    return RackRow(RUN_AT, RUN_AT, PodKey(row, pod), name, Side.ODD, half, half, power, status)


ROWS = [
    rack("91", "X", "rack-1", 1000.25),
    rack("91", "X", "rack-2", None, RackStatus.MISSING),
    rack("91", "X", "rack-new", 10.0, RackStatus.UNEXPECTED),
    rack("91", "Y", "rack-3", 0.0, RackStatus.NO_BUSPLUGS),
    rack("92", "X", "rack-4", 2000.5),
    rack("92", "X", "rack-5", None, RackStatus.FETCH_FAILED),
]


def lines(level: SummaryLevel, rows=ROWS):
    return [line for line in summarise(RUN_AT, rows) if line.level is level]


class TestSummary:
    def test_pod_lines_then_row_lines_then_total_in_order_of_appearance(self):
        summary = summarise(RUN_AT, ROWS)

        assert [(s.level, s.row, s.pod) for s in summary] == [
            (SummaryLevel.POD, "91", "X"),
            (SummaryLevel.POD, "91", "Y"),
            (SummaryLevel.POD, "92", "X"),
            (SummaryLevel.ROW, "91", None),
            (SummaryLevel.ROW, "92", None),
            (SummaryLevel.TOTAL, None, None),
        ]

    def test_counts_and_completeness(self):
        first, second, third = lines(SummaryLevel.POD)

        assert (first.power_w, first.racks_expected, first.racks_reported) == (1010.25, 2, 1)
        assert (first.racks_unexpected, first.complete) == (1, False)
        assert (second.power_w, second.racks_expected, second.racks_reported) == (0.0, 1, 1)
        assert second.complete
        assert (third.racks_expected, third.racks_reported, third.complete) == (2, 1, False)

    def test_pods_add_up_to_rows_and_rows_to_the_total(self):
        pods, rows, (total,) = (lines(level) for level in SummaryLevel)

        for row in rows:
            members = [pod for pod in pods if pod.row == row.row]
            assert row.power_w == pytest.approx(math.fsum(pod.power_w for pod in members))
            assert row.racks_expected == sum(pod.racks_expected for pod in members)
            assert row.racks_reported == sum(pod.racks_reported for pod in members)
        assert total.power_w == pytest.approx(math.fsum(row.power_w for row in rows))
        assert total.racks_expected == sum(row.racks_expected for row in rows) == 5
        assert total.racks_unexpected == 1

    def test_total_equals_a_recomputation_from_the_rack_rows(self):
        (total,) = lines(SummaryLevel.TOTAL)

        assert total.power_w == pytest.approx(1000.25 + 10.0 + 0.0 + 2000.5)
        assert not total.complete

    def test_no_rows_gives_only_an_empty_total(self):
        (total,) = summarise(RUN_AT, [])

        assert (total.level, total.power_w, total.racks_expected) == (SummaryLevel.TOTAL, 0.0, 0)


class TestOutput:
    @pytest.fixture
    def result(self):
        outcomes = (
            PodOutcome(PodKey("91", "X"), RUN_AT, 1, 1.23456, None),
            PodOutcome(PodKey("92", "X"), None, 3, None, "the portal returned status 503"),
        )
        return CollectResult(RUN_AT, RUN_AT + timedelta(seconds=90), tuple(ROWS), outcomes)

    def write(self, root, result):
        return output.write_run(root, result, summarise(RUN_AT, result.rows), {"program": "test"})

    def test_directory_is_year_month_day_then_the_run_time_in_utc(self, tmp_path):
        local = RUN_AT.astimezone(timezone(timedelta(hours=-5)))

        assert output.run_directory(tmp_path, RUN_AT) == (
            tmp_path / "2026" / "12" / "13" / "20261213T142501Z"
        )
        assert output.run_directory(tmp_path, local) == output.run_directory(tmp_path, RUN_AT)

    def test_the_three_files_are_written_with_their_schemas(self, tmp_path, result):
        directory = self.write(tmp_path, result)

        with (directory / output.RACKS_FILE).open(newline="") as handle:
            racks = list(csv.reader(handle))
        with (directory / output.SUMMARY_FILE).open(newline="") as handle:
            summary = list(csv.reader(handle))

        assert directory == output.run_directory(tmp_path, RUN_AT)
        assert racks[0] == list(schema.RACK_COLUMNS)
        assert racks[1] == [
            "2026-12-13T14:25:01Z",
            "2026-12-13T14:25:01Z",
            "91",
            "X",
            "rack-1",
            "odd",
            "500.1",
            "500.1",
            "1000.2",
            "ok",
        ]
        assert racks[2][6:] == ["", "", "", "missing"]
        assert len(racks) == 1 + len(ROWS)
        assert summary[0] == list(schema.SUMMARY_COLUMNS)
        assert summary[-1] == [
            "2026-12-13T14:25:01Z",
            "total",
            "",
            "",
            "3010.8",
            "3.011",
            "5",
            "3",
            "1",
            "false",
        ]
        assert json.loads((directory / output.RECORD_FILE).read_text()) == {"program": "test"}

    def test_nothing_is_left_under_a_temporary_name(self, tmp_path, result):
        directory = self.write(tmp_path, result)

        assert [p.name for p in directory.parent.iterdir()] == [directory.name]

    def test_an_existing_run_is_never_overwritten(self, tmp_path, result):
        directory = self.write(tmp_path, result)
        before = (directory / output.RACKS_FILE).read_bytes()

        with pytest.raises(output.OutputError, match="already exists"):
            self.write(tmp_path, result)

        assert (directory / output.RACKS_FILE).read_bytes() == before

    def test_a_failed_write_leaves_nothing_behind(self, tmp_path, result):
        with pytest.raises(TypeError):
            output.write_run(tmp_path, result, summarise(RUN_AT, ROWS), {"bad": object()})

        day = output.run_directory(tmp_path, RUN_AT).parent
        assert list(day.iterdir()) == []

    def test_run_record(self, result):
        topology = make_topology(["91", "92"], ["X"], {PodKey("91", "X"): ["rack-1"]})

        record = output.run_record(
            result,
            program="test 1.0",
            settings={"portal": {"max_attempts": 3}},
            topology=topology,
            topology_checksum="abc",
        )

        assert record["program"] == "test 1.0"
        assert (record["started_at"], record["finished_at"]) == (
            "2026-12-13T14:25:01Z",
            "2026-12-13T14:26:31Z",
        )
        assert record["topology"] == {
            "generated_at": "2026-12-01T08:00:00Z",
            "sha256": "abc",
            "racks": 1,
        }
        assert record["pods"] == [
            {
                "row": "91",
                "pod": "X",
                "ok": True,
                "received_at": "2026-12-13T14:25:01Z",
                "attempts": 1,
                "seconds": 1.235,
                "error": None,
            },
            {
                "row": "92",
                "pod": "X",
                "ok": False,
                "received_at": None,
                "attempts": 3,
                "seconds": None,
                "error": "the portal returned status 503",
            },
        ]
        json.dumps(record)
