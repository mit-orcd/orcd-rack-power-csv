# make_realtime_rack_summary_csv

> **New here?** Start with [`AGENTS.md`](AGENTS.md). It is the entry point for agents and humans
> and points at every other document.

Reads the MGHPCC energy portal (`https://portal.mghpcc.org/energy/pod/`) and writes the current
power use of every rack to CSV, with a summary by pod, by row and in total. Each run goes into
its own timestamped directory so the runs can later be joined into a time series.

## 1. Status

**Planning.** There is no program yet. The portal has been examined and the version 1 plan is
written and waiting for review.

| Stage | State |
|---|---|
| Repo scaffold | done |
| Live recon of the portal | done, 2026-12-13 |
| Version 1 plan document | written; proposed, awaiting review |
| Version 1 implementation | not started; waits for approval of the version 1 plan |

## 2. How the program will work

Three steps, each a separate command. The detail is in the
[version 1 plan](docs/plans/20261213-02-v1-probe-and-collect.md).

1. **auth**: log in to the portal through CILogon once, in a browser window.
2. **probe**: read which rows and pods the portal offers and which racks each one has, and write
   that to a config file.
3. **collect**: read the config file, fetch the current power for every rack, and write the CSVs.

## 3. Documents

| Want | Read |
|---|---|
| Rules and orientation for working in this repo | [`AGENTS.md`](AGENTS.md) |
| What is planned, and the status of each plan | [`docs/plans/README.md`](docs/plans/README.md) |
| What the live portal actually returns | [`docs/portal-recon-20261213.md`](docs/portal-recon-20261213.md) |
| Markdown and diagram rules | [`agent-rules/`](agent-rules/) |

## 4. License

MIT. See [`LICENSE`](LICENSE).
