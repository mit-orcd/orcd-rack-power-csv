from __future__ import annotations

from rack_power_csv import schema
from rack_power_csv.model import PodKey, RackRow, RackStatus, Side, SummaryLevel, SummaryRow
from rack_power_csv.timestamps import compact_utc, iso_utc


def test_timestamp_formats(fixed_time):
    assert iso_utc(fixed_time) == "2026-12-13T14:25:01Z"
    assert compact_utc(fixed_time) == "20261213T142501Z"


def test_number_formats():
    assert schema.format_watts(3742.992) == "3743.0"
    assert schema.format_watts(0.0) == "0.0"
    assert schema.format_watts(None) == ""
    assert schema.format_kilowatts(6557.054) == "6.557"


def test_rack_row_renders_in_column_order(fixed_time):
    row = RackRow(
        run_at=fixed_time,
        fetched_at=fixed_time.replace(second=3),
        pod=PodKey("91", "X"),
        rack="rack-one",
        side=Side.ODD,
        bus_a_w=3742.992,
        bus_b_w=2814.062,
        power_w=6557.054,
        status=RackStatus.OK,
    )

    assert dict(zip(schema.RACK_COLUMNS, schema.render(schema.RACK_COLUMNS, row), strict=True)) == {
        "run_at_utc": "2026-12-13T14:25:01Z",
        "fetched_at_utc": "2026-12-13T14:25:03Z",
        "row": "91",
        "pod": "X",
        "rack": "rack-one",
        "side": "odd",
        "bus_a_w": "3743.0",
        "bus_b_w": "2814.1",
        "power_w": "6557.1",
        "status": "ok",
    }


def test_absent_reading_renders_as_empty_cells_not_zero(fixed_time):
    row = RackRow(
        run_at=fixed_time,
        fetched_at=None,
        pod=PodKey("91", "X"),
        rack="rack-two",
        side=None,
        bus_a_w=None,
        bus_b_w=None,
        power_w=None,
        status=RackStatus.FETCH_FAILED,
    )
    cells = dict(zip(schema.RACK_COLUMNS, schema.render(schema.RACK_COLUMNS, row), strict=True))

    for column in ("fetched_at_utc", "side", "bus_a_w", "bus_b_w", "power_w"):
        assert cells[column] == ""
    assert cells["status"] == "fetch_failed"


def test_summary_row_renders(fixed_time):
    total = SummaryRow(
        run_at=fixed_time,
        level=SummaryLevel.TOTAL,
        row=None,
        pod=None,
        power_w=6557.054,
        racks_expected=2,
        racks_reported=1,
        racks_unexpected=0,
    )

    assert schema.render(schema.SUMMARY_COLUMNS, total) == [
        "2026-12-13T14:25:01Z",
        "total",
        "",
        "",
        "6557.1",
        "6.557",
        "2",
        "1",
        "0",
        "false",
    ]
