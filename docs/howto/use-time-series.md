# How to work with the results

Each run is a directory under `data/`, named by the time it started. Every file has the same
header and every row carries its run time, so runs join into a time series by simple
concatenation. This guide uses only tools that come with the system.

Row, pod and rack values below are placeholders; put in your own.

## 1. Find the runs

    ls -d data/*/*/*/*

They list in time order, because the names are timestamps.

## 2. Look at the latest run

    column -s, -t "$(ls -d data/*/*/*/* | tail -1)/summary.csv"

## 3. The facility total over time

    awk -F, 'FNR==1 && NR!=1 {next} NR==1 || $2=="total"' data/*/*/*/*/summary.csv

This prints the header once, then the total line of every run:

    run_at_utc,level,row,pod,power_w,power_kw,racks_expected,racks_reported,racks_unexpected,complete
    2026-12-13T14:25:01Z,total,,,6557.1,6.557,2,2,0,true
    2026-12-13T14:30:02Z,total,,,6601.4,6.601,2,2,0,true

Check the `complete` column before trusting a value: a run with pods missing has a lower total.

## 4. One pod, or one row, over time

For one pod, give its row and pod:

    awk -F, 'FNR==1 && NR!=1 {next} NR==1 || ($2=="pod" && $3=="<row>" && $4=="<pod>")' data/*/*/*/*/summary.csv

For one whole row:

    awk -F, 'FNR==1 && NR!=1 {next} NR==1 || ($2=="row" && $3=="<row>")' data/*/*/*/*/summary.csv

## 5. Join every run into one file

    awk 'FNR==1 && NR!=1 {next} {print}' data/*/*/*/*/racks.csv > all_racks.csv

The result has one header line and then every rack row of every run. It opens directly in a
spreadsheet or loads into pandas or R. Do the same with `summary.csv` for the summaries.

To join only one day, narrow the path:

    awk 'FNR==1 && NR!=1 {next} {print}' data/2026/12/13/*/racks.csv > racks_20261213.csv

## 6. One rack over time

Save this as `recon/series.py`. The `recon/` directory is ignored by git, so it is a safe place
for personal scripts:

~~~
import csv
import sys
from pathlib import Path

rack = sys.argv[1]
for path in sorted(Path("data").glob("*/*/*/*/racks.csv")):
    with path.open(newline="") as handle:
        for row in csv.DictReader(handle):
            if row["rack"] == rack:
                print(row["fetched_at_utc"], row["power_w"], row["status"])
~~~

Then run it from the repo root with a rack name taken from `racks.csv`:

    uv run python recon/series.py <rack name>

It prints one line per run: when the value was received, the power in watts, and the status.

## 7. Things to watch for

- **Empty cells.** A rack with status `missing` or `fetch_failed` has an empty `power_w`. Treat
  it as no data, not as zero.
- **Partial runs.** Filter on `complete` being `true` in `summary.csv`, or plot
  `racks_reported` beside the power so that dips are explained.
- **Racks come and go.** A rack present in one run may be absent from another after a probe.
  Join on the rack name, not on row position in the file.
- **Repeated values.** The portal can return the same reading for several minutes. Identical
  consecutive values are normal.
- **Time zone.** All times are UTC and end in `Z`.
- **Later versions may add columns.** New columns go at the end, so existing column positions
  stay the same, but a file joined across versions may have rows of different lengths.
