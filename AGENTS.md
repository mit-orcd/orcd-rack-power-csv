# AGENTS.md

Entry point for any agent or human working in this repository. Read this first. Update it in
the same commit as any change it describes. Keep it under 120 lines (a test enforces this) by
moving detail into the documents it points at.

## 1. Purpose and state

Produce CSV files of current power use for every rack shown under
`https://portal.mghpcc.org/energy/pod/`, plus a summary by pod, by row and in total, in
timestamped directories suitable for later time series work.

**State:** version 1 is implemented (plan 02), verified against the live portal, documented
(plan 03), and public at `github.com/mit-orcd/orcd-rack-power-csv` (plans 04 and 05). Scheduling
and plotting are not built; candidate next phases are in [`docs/roadmap.md`](docs/roadmap.md).

## 2. Navigation map

| Want | Read |
|---|---|
| Overview and quick start | [`README.md`](README.md) |
| How to do a task, as a user or a developer | [`docs/howto/`](docs/howto/README.md) |
| How to begin a new phase of work, step by step | [`docs/howto/dev-start-a-phase.md`](docs/howto/dev-start-a-phase.md) |
| Recipes: add a setting, column, command or file; respond to a portal change | [`docs/howto/dev-extend.md`](docs/howto/dev-extend.md) |
| Commands, exit codes, settings, files, columns | [`docs/reference.md`](docs/reference.md) |
| How it works, and the promises later work must keep | [`docs/design.md`](docs/design.md) |
| Tests, rule tests, live evals, and what each guards | [`docs/testing.md`](docs/testing.md) |
| The user's prompts, the decisions and their reasons, the lessons | [`docs/history/`](docs/history/README.md) |
| Plans and their status | [`docs/plans/README.md`](docs/plans/README.md) |
| What the live portal returns | [`docs/portal-recon-20261213.md`](docs/portal-recon-20261213.md) |
| Markdown and diagram rules | [`agent-rules/`](agent-rules/) |

## 3. Workflow rules

- **Plan before code.** Write a plan in `docs/plans/`, list it in the index, and get the user's
  approval before starting the work.
- **Gates.** Before every commit all three must pass:
  `uv run pytest`, `uv run ruff check .`, `uv run ruff format --check .`
- **Evals.** After changing how the portal is read or how a run is written, and before calling
  a phase done, run `uv run pytest evals`. It needs a valid login.
- **Commit each milestone before starting the next.** The repo is public: nothing is pushed
  unless the user asks. Work on a branch, not on `main`.
- **Keep the documents true.** A commit that changes behaviour also updates whichever of this
  file, `README.md`, and the documents under `docs/` describe it. Run every command you put in
  a guide.
- **Keep the history.** At the end of a phase, record the user's prompts word for word, the
  decisions, and the lessons in `docs/history/`, and write the plan's outcome section.
- **Do not modify anything outside this directory.** The sibling projects are read-only
  references. Do not use or disturb their saved portal sessions.
- **Live commands need the user's login.** `auth login` opens a browser for a person. Ask the
  user when a login is needed, say a window is about to open, and never try to automate it.
- **Be sparing with the portal.** Paced, minimal requests, and only for what it advertises.

## 4. Configuration rules

These are binding. They exist so that what the probe finds is written down once and nowhere else.
`tests/test_rules.py` enforces them; extend it when you add a new kind of knowledge.

- **Settings** (how the program behaves) live in `config/settings.toml`. Values are written
  there and nowhere else; `settings.py` declares keys and types and carries no defaults. The
  shipped file names no portal; the address goes in a git-ignored `settings.local.toml` copy.
- **Topology** (which rows, pods and racks exist) lives in `config/topology.json`. Only the
  probe command writes it. It is never edited by hand and, being git-ignored, never committed.
- **One reader each.** Only `settings.py` reads the settings file and only `topology.py` reads
  or writes the topology file. `cli.py` loads them once and passes the objects down. Nothing
  reads config at import time.
- **No probed value in source.** No row, pod, rack name or rack count in code, default
  arguments, the settings file, or examples in guides. Rows and pods are opaque text taken
  verbatim from the portal; rack names are never parsed. Tests and guides use invented values.
  Only plans, the recon record and the history report what was actually observed.
- **The probe reads what the portal advertises.** Rows and pods come from the ROW and POD
  selectors on the portal page. The probe never guesses or scans beyond them.

## 5. Where each thing lives

All under `src/rack_power_csv/`. Each kind of knowledge has exactly one home.

| Module | The one home of |
|---|---|
| `cli.py` | Wiring: argument parsing, loading config, opening the session, exit codes |
| `settings.py` | The settings file's keys, types and validation |
| `topology.py` | The topology file's fields; load, save, compare |
| `model.py` | Shared data types; the status, side and summary-level words |
| `schema.py` | CSV column names, their order, and cell formatting |
| `timestamps.py` | Producing, formatting and parsing timestamps |
| `files.py` | The atomic file write |
| `probe.py` | Probe logic: selectors, then one fetch per advertised pair |
| `collect.py` | Collect logic: one fetch per populated pod; assigns each rack a status |
| `summary.py` | Rack rows to pod, row and total lines |
| `output.py` | Run directory layout, file names, the run record's fields |
| `portal/protocol.py` | The portal's URLs, the two parameter names and the session cookie name |
| `portal/selectors.py` | Finding the advertised rows and pods in the page HTML |
| `portal/parser.py` | The JSON response's field names and the side mapping |
| `portal/client.py` | Fetch, validate, pace and retry |
| `portal/session.py` | The saved login and browser; the only importer of Playwright |
| `portal/errors.py` | Error types |

Outside `src/`: `tests/` (offline tests; fake portal and builders in `tests/builders.py`),
`evals/` (live checks, and `run_checks.py` and `state_checks.py`, each stating its contract),
and `tools/capture.py` (saves raw portal responses for study).

## 6. Things to know about the portal

- **Login** is CILogon with institutional single sign-on. There is no API key.
- **Session state** is one file in the git-ignored `state/`, holding only the portal's
  session cookie: no browser profile, nothing from the sign-in sites. Never committed.
- **An expired login is not an error status.** It is a 200 HTML response whose final URL is
  off the portal. The client detects it from the final URL.
- **Data** comes from a JSON view of the portal page, one request per row and pod. A position
  with no rack is `null`; a pair with no racks parses as empty.
- **Readings are not timestamped** by the portal and can be minutes old. Many racks report
  exactly 0 W; that is a real reading, not a missing one.

## 7. Markdown rules at a glance

All markdown follows `agent-rules/RULES_FOR_MDR_MARKDOWN.md`: tilde fences only, no language
hints except `mermaid`, no horizontal rules, prose between fences, and 4-space indented blocks
for shell, JSON, CSV and file trees. `tests/test_docs.py` checks these and that links resolve.

Last updated: 2026-12-14
