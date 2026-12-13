# AGENTS.md

Entry point for any agent or human working in this repository. Read this first. Update it in
the same commit as any change it describes, and keep it under about 110 lines by moving detail
into the documents it points at.

## 1. Purpose and state

Produce CSV files of current power use for every rack shown under
`https://portal.mghpcc.org/energy/pod/`, plus a summary by pod, by row and in total, in
timestamped directories suitable for later time series work.

**State:** version 1 is implemented (plan 02) and verified against the live portal. Not in the
repo: plotting, scheduling, and the sibling projects in the parent directory.

## 2. Navigation map

| Want | Read |
|---|---|
| Install, usage, output columns, caveats | [`README.md`](README.md) |
| Index of plans and their status | [`docs/plans/README.md`](docs/plans/README.md) |
| The version 1 design and what changed while building it | [`docs/plans/20261213-02-v1-probe-and-collect.md`](docs/plans/20261213-02-v1-probe-and-collect.md) |
| What the live portal returns (markup, JSON shape, timings) | [`docs/portal-recon-20261213.md`](docs/portal-recon-20261213.md) |
| Markdown and diagram rules | [`agent-rules/`](agent-rules/) |

## 3. Workflow rules

- **Plan before code.** Write a plan in `docs/plans/`, list it in the index, and get the user's
  approval before starting the work. Naming and status rules are in the index file.
- **Keep the documents true.** A commit that changes behaviour, layout or status also updates
  this file, `README.md` and the plan index where they describe it.
- **Gates.** Before every commit all three must pass:
  `uv run pytest`, `uv run ruff check .`, `uv run ruff format --check .`
- **Commits** are local only; nothing is pushed unless the user asks. Work on a branch, not on
  `main`. Subjects are imperative and capitalised, with no trailing period.
- **Do not modify anything outside this directory.** The sibling projects are read-only
  references. Do not use or disturb their saved portal sessions.
- **Live commands need the user's login.** `auth login` opens a browser for a person. Ask the
  user when a login is needed; never try to automate it.

## 4. Configuration rules

These are binding. They exist so that what the probe finds is written down once and nowhere else.
`tests/test_rules.py` enforces them; extend it when you add a new kind of knowledge.

- **Settings** (how the program behaves) live in `config/settings.toml`. Values are written
  there and nowhere else; `settings.py` declares keys and types and carries no defaults.
- **Topology** (which rows, pods and racks exist) lives in `config/topology.json`. Only the
  probe command writes it. It is never edited by hand.
- **One reader each.** Only `settings.py` reads the settings file and only `topology.py` reads
  or writes the topology file. `cli.py` loads them once and passes the objects down. Nothing
  reads config at import time.
- **No probed value in source.** No row, pod, rack name or rack count in code, default
  arguments, the settings file, or usage examples in docs. Rows and pods are opaque text taken
  verbatim from the portal; rack names are never parsed. Tests use invented values. The one
  exception is the dated recon record, which reports what was observed.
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
| `portal/protocol.py` | The portal's URLs and the two parameter names |
| `portal/selectors.py` | Finding the advertised rows and pods in the page HTML |
| `portal/parser.py` | The JSON response's field names and the side mapping |
| `portal/client.py` | Fetch, validate, pace and retry |
| `portal/session.py` | The saved login and browser; the only importer of Playwright |
| `portal/errors.py` | Error types |

Logic modules take what they need as parameters (settings, topology, a client, a clock) and do
no file or network access of their own, which is why the tests need no login. Tests use the
fake portal and builders in `tests/builders.py`.

## 6. Things to know about the portal

- **Login** is CILogon with institutional single sign-on. There is no API key.
- **Session state** (cookies, browser profile) lives outside the repo, in the state directory
  named in the settings file, and is never committed. Only one command can use it at a time.
- **An expired login is not an error status.** It is a 200 HTML response whose final URL is
  off the portal. The client detects it from the final URL.
- **Data** comes from a JSON view of the portal page, one request per row and pod. A position
  with no rack is `null` in the response; a pair with no racks at all parses as empty.
- **Readings are not timestamped** by the portal and can be minutes old. Many racks report
  exactly 0 W; that is a real reading, not a missing one.
- **Be polite.** Requests are paced and limited to what is needed. Rate limits are unknown.

## 7. Markdown rules at a glance

All markdown in this repo follows `agent-rules/RULES_FOR_MDR_MARKDOWN.md`: tilde fences only, no
language hints on fences except `mermaid`, no horizontal rules, prose between fences, and
4-space indented blocks for file trees, shell commands, JSON and CSV. The two files in
`agent-rules/` are imported verbatim and are themselves exempt.

Last updated: 2026-12-13
