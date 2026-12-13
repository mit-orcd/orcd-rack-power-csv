# make_realtime_rack_summary_csv

> **New here?** Start with [`AGENTS.md`](AGENTS.md). It is the entry point for agents and humans
> and points at every other document.

Reads the MGHPCC energy portal (`https://portal.mghpcc.org/energy/pod/`) and writes the current
power use of every rack to CSV, with a summary by pod, by row and in total. Each run goes into
its own timestamped directory so the runs can later be joined into a time series.

## 1. Status

Version 1 is implemented and has been run against the live portal. It provides one command,
`rack-power-csv`, with three steps: `auth`, `probe` and `collect`.

Not included yet: scheduling, plotting, phase currents and alert history.

## 2. Install

Requires [uv](https://docs.astral.sh/uv/) and Python 3.11 or later.

    uv sync
    uv run playwright install chromium

The second command downloads the browser that is used to hold the portal login.

## 3. Use

Run the commands from the repo root.

**Log in, once, and again whenever the session expires:**

    uv run rack-power-csv auth login

A browser window opens on the portal. Complete the CILogon login there; the window closes by
itself. To check whether the saved session is still good:

    uv run rack-power-csv auth status

**Record which rows, pods and racks the portal has:**

    uv run rack-power-csv probe

This reads the ROW and POD selectors from the portal page, asks each advertised pair once for
its racks, and writes `config/topology.json`. It prints what changed since the last probe, and
leaves the file alone if nothing did. Add `--dry-run` to see the changes without writing. Run it
again whenever `collect` reports racks that differ from the topology, and from time to time to
pick up racks added to pods that were empty.

**Write the current power of every rack:**

    uv run rack-power-csv collect

This fetches every pod in the topology that has racks and writes one new run directory. It
takes a minute or two. Run it as often as you want points in the time series.

Only `auth login` opens a visible browser. `probe` and `collect` never prompt, so they are safe
to run unattended; if the login has expired they stop and say so.

### 3.1 Exit codes

| Code | Meaning |
|---|---|
| 0 | Success |
| 1 | Usage or configuration error, including a missing topology file |
| 2 | Login required; nothing was written. Run `auth login` |
| 3 | The portal could not be read; nothing was written |
| 4 | `collect` wrote a run, but one or more pods could not be read |

## 4. Output

    data/
      <year>/
        <month>/
          <day>/
            <run start time, UTC, as YYYYMMDDTHHMMSSZ>/
              racks.csv
              summary.csv
              run.json

A run directory appears only when all three files are complete, and an existing run is never
overwritten. `data/` is not tracked by git.

### 4.1 racks.csv

One row per rack.

| Column | Meaning |
|---|---|
| `run_at_utc` | When the run started; the same on every row of a run |
| `fetched_at_utc` | When this rack's pod was received from the portal |
| `row`, `pod` | Where the rack is, as the portal names them |
| `rack` | The rack's name on the portal |
| `side` | `odd` or `even` |
| `bus_a_w`, `bus_b_w` | Power on each bus, in watts |
| `power_w` | Bus A plus bus B, in watts |
| `status` | See below |

| Status | Meaning | Power cells |
|---|---|---|
| `ok` | The rack reported | values |
| `no_busplugs` | The portal flags the rack as having no bus plugs | zeros, as the portal reports |
| `missing` | In the topology, but absent from the response or without a usable value | empty |
| `unexpected` | Reported by the portal but not in the topology | values |
| `fetch_failed` | The rack's pod could not be read | empty |

An absent reading is always an empty cell, never a zero.

### 4.2 summary.csv

One line per pod, then one per row, then one total, told apart by the `level` column.

| Column | Meaning |
|---|---|
| `run_at_utc` | When the run started |
| `level` | `pod`, `row` or `total` |
| `row`, `pod` | Which row and pod; `pod` is empty on row lines, both are empty on the total |
| `power_w`, `power_kw` | Sum over racks that have a value |
| `racks_expected` | Racks in the topology at this level |
| `racks_reported` | Of those, how many have a value in this run |
| `racks_unexpected` | Racks reported that are not in the topology; their power is included |
| `complete` | `true` only if every expected rack reported |

A total with racks missing is still written, with `complete` set to `false`, so a low number is
visibly a partial number. The summary is computed from the rows of `racks.csv` and nothing else.

### 4.3 run.json

A record of the run for later diagnosis: start and finish times, the settings in force, which
topology was used, and for each pod whether it was read, how many attempts it took and how long.

## 5. Things to know

- **Readings are not timestamped by the portal** and can be several minutes old. The times in
  the files say when this program received a value, not when it was measured.
- **A run is not instantaneous.** Pods are read one after another, so readings within one run
  are a minute or so apart. `fetched_at_utc` gives the time for each pod.
- **Zero is a real reading.** Many racks report exactly 0 W with status `ok`. That is what the
  portal says; it is not a missing value.
- **Sessions expire.** How long a login lasts has not been measured. When it lapses, commands
  exit with code 2.
- **One command at a time.** The saved login lives in a single browser profile, so two commands
  cannot run at once.
- **Requests are paced** with a pause between them, set in the settings file.

## 6. Configuration

| File | What it holds | Who writes it |
|---|---|---|
| `config/settings.toml` | How the program behaves: portal address, pacing, timeouts, retries, paths | You |
| `config/topology.json` | Which rows, pods and racks exist | Only `probe` |

Every key in the settings file is required and unknown keys are rejected. Relative paths in it
are resolved against the `config/` directory. To use a different settings file, pass
`--settings <file>` before the subcommand or set `RACK_POWER_CSV_SETTINGS`.

The topology file is never edited by hand. It is tracked by git, so its history shows when
racks were added or removed.

The saved login is kept outside the repo, in the state directory named in the settings file.

## 7. Development

    uv run pytest
    uv run ruff check .
    uv run ruff format --check .

The tests need no login and no browser; they run against a fake portal with invented rows, pods
and racks. Rules for working in this repo, and a map of the modules, are in
[`AGENTS.md`](AGENTS.md).

## 8. Documents

| Want | Read |
|---|---|
| Rules, orientation and module map | [`AGENTS.md`](AGENTS.md) |
| What was planned, and the status of each plan | [`docs/plans/README.md`](docs/plans/README.md) |
| The version 1 design | [`docs/plans/20261213-02-v1-probe-and-collect.md`](docs/plans/20261213-02-v1-probe-and-collect.md) |
| What the live portal returns | [`docs/portal-recon-20261213.md`](docs/portal-recon-20261213.md) |
| Markdown and diagram rules | [`agent-rules/`](agent-rules/) |

## 9. License

MIT. See [`LICENSE`](LICENSE).
