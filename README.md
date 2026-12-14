# orcd-rack-power-csv

Reads the MGHPCC energy portal (`https://portal.mghpcc.org/energy/pod/`) and writes the current
power use of every rack to CSV, with a summary by pod, by row and in total. Each run goes into
its own timestamped directory, so repeated runs form a time series.

The repo is `mit-orcd/orcd-rack-power-csv`; the command it provides is `rack-power-csv`.

> **Working on the code, or an AI agent?** Start with [`AGENTS.md`](AGENTS.md).
> **Using the tool?** Start with the [how-to guides](docs/howto/README.md).

## 1. Status

Version 1 is implemented and has been run against the live portal. It provides one command,
`rack-power-csv`, with three steps:

| Step | Command | What it does |
|---|---|---|
| Log in | `auth login` | A person logs in to the portal once, in a browser window; the session is kept |
| Probe | `probe` | Reads which rows, pods and racks the portal has, and writes `config/topology.json`, which stays on your machine and is not committed |
| Collect | `collect` | Reads the current power of every rack and writes one timestamped run |

Not built yet: scheduling, plotting, phase currents and alert history. What is known about
each is in [`docs/roadmap.md`](docs/roadmap.md).

## 2. Quick start

You need [uv](https://docs.astral.sh/uv/) and an account that can log in to the portal.

    git clone https://github.com/mit-orcd/orcd-rack-power-csv.git
    cd orcd-rack-power-csv
    uv sync
    uv run playwright install chromium
    cp config/settings.toml config/settings.local.toml
    export RACK_POWER_CSV_SETTINGS=config/settings.local.toml

The shipped settings file names no portal. Open `config/settings.local.toml`, which git
ignores, and set `base_url` to the address of the portal page. Then:

    uv run rack-power-csv auth login
    uv run rack-power-csv probe
    uv run rack-power-csv collect

The last command takes a minute or two and ends by telling you where the run was written:

    data/<year>/<month>/<day>/<run start time in UTC>/
      racks.csv      one row per rack: bus A, bus B and total power, and a status
      summary.csv    power by pod, by row and in total, with completeness
      run.json       a record of the run

Each step is explained, with what you should see and what to do if you do not, in the
[how-to guides](docs/howto/README.md).

## 3. Four things to know about the numbers

- **The times are when a value was received,** not when it was measured. The portal does not
  say, and a value can be minutes old.
- **Empty is not zero.** An empty power cell means no reading. `0.0` is a real reading, and
  many racks report it.
- **A total can be partial.** Trust a summary line fully only when its `complete` column is
  `true`.
- **A run is not one instant.** Pods are read one after another over a minute or more.

## 4. Documents

**For using the tool:**

| Want | Read |
|---|---|
| Step-by-step guides: install, log in, probe, collect, work with results, fix a problem | [`docs/howto/`](docs/howto/README.md) |
| Every command, exit code, setting, file and column | [`docs/reference.md`](docs/reference.md) |

**For developing it:**

| Want | Read |
|---|---|
| The rules that bind every change, and the module map | [`AGENTS.md`](AGENTS.md) |
| Guides: set up, start a phase, extend the program, test, investigate the portal | [`docs/howto/`](docs/howto/README.md) |
| How it works and why, and the promises it keeps | [`docs/design.md`](docs/design.md) |
| What guards against regression: tests, rule tests, live evals | [`docs/testing.md`](docs/testing.md) |
| Candidate next phases and what is known about each | [`docs/roadmap.md`](docs/roadmap.md) |

**For understanding how it got here:**

| Want | Read |
|---|---|
| Every prompt, decision and lesson, and a timeline | [`docs/history/`](docs/history/README.md) |
| Every plan and its status | [`docs/plans/`](docs/plans/README.md) |
| What the live portal returned when examined | [`docs/portal-recon-20261213.md`](docs/portal-recon-20261213.md) |

## 5. Checking it works

    uv run pytest
    uv run ruff check .
    uv run ruff format --check .

These need no login. With a login, `uv run pytest evals` checks the program against the live
portal. See [`docs/testing.md`](docs/testing.md).

## 6. License

MIT. See [`LICENSE`](LICENSE).
