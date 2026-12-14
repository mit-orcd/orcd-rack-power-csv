# How to take a reading

`collect` reads the current power of every rack in the topology and writes one new run
directory. Each run is one point in the time series.

## 1. Before you start

- A valid login: `uv run rack-power-csv auth status`. See [Log in](use-log-in.md).
- A topology file. A fresh copy of the repo has none: make it with [a probe](use-probe.md),
  and refresh it the same way if it is old.

## 2. Take the reading

    uv run rack-power-csv collect

It takes a minute or two. Progress is printed pod by pod, then:

    Wrote <repo>/data/2026/12/13/20261213T142501Z
    Total: 6.557 kW from 2 of 2 racks

Your directory name is the time the run started, in UTC, and your numbers will be your own.

## 3. Read the result

The run directory holds three files.

| File | What to look at |
|---|---|
| `summary.csv` | Power by pod, by row and in total. The last line is the facility total |
| `racks.csv` | One row per rack, with its two bus readings, their sum and a status |
| `run.json` | What happened during the run, for when something looks wrong |

To see the summary of the latest run as a table:

    column -s, -t "$(ls -d data/*/*/*/* | tail -1)/summary.csv"

Every column is explained in [`../reference.md`](../reference.md) section 6.

## 4. Check the outcome

`collect` tells you how the run went through its last lines and its exit code.

| Exit code | Last lines | Meaning |
|---|---|---|
| 0 | `Wrote ...` and `Total: ...` | Every pod was read |
| 0 | also `N racks differ from the topology ...` | Every pod was read, but racks have appeared or gone. The run is fine; [run a probe](use-probe.md) when convenient |
| 4 | also `Not read: row ... pod ...` | The run was written, but some pods could not be read. Their racks have status `fetch_failed` and empty power cells, and the totals are marked incomplete |
| 2 | `Login required` | Nothing was written. [Log in](use-log-in.md) |
| 3 | `Could not read any pod; nothing written.` | Nothing was written. Try again later |

To print the exit code of the last command: `echo $?`

## 5. Reading the numbers correctly

- **A total can be partial.** In `summary.csv`, trust a line fully only when `complete` is
  `true`. `racks_reported` out of `racks_expected` tells you how partial it is.
- **Empty is not zero.** An empty power cell means no reading. `0.0` means the portal reported
  zero, which many racks do.
- **The times are when the value was received,** not when it was measured. The portal does not
  say when a reading was taken, and it can be minutes old.
- **A run is not a single instant.** Pods are read one after another. `fetched_at_utc` gives
  the time for each.

## 6. Taking readings repeatedly

Nothing in the program schedules runs. The simplest way to take a series by hand is a loop that
stops as soon as a run does not fully succeed:

    while uv run rack-power-csv collect; do sleep 300; done

This takes a reading, waits five minutes, and repeats. It stops when `collect` exits with
anything but 0, for example when the login lapses, so check on it. Do not start a second
`collect` while one is running; they share one saved login.

Unattended scheduling has not been built or tested. What is known about it is in
[`../roadmap.md`](../roadmap.md) section 2.

## 7. Check a run

To confirm that a run on disk is internally consistent:

    uv run python evals/run_checks.py data/2026/12/13/20261213T142501Z

It prints `OK`, or lists what is wrong. What it checks is in
[`../testing.md`](../testing.md) section 5.
