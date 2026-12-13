# Plan 01: bootstrap make_realtime_rack_summary_csv and write the version 1 plan document

- **Written:** 2026-12-13
- **Status:** approved 2026-12-13; implemented 2026-12-13
- **Outcome:** recon findings are in [`docs/portal-recon-20261213.md`](../portal-recon-20261213.md)
  and the version 1 plan is [plan 02](20261213-02-v1-probe-and-collect.md). One departure from
  section 5: the login and the requests were made by a single scratch script using the sibling
  rewrite's helpers, not by its `spike` command, so the browser was opened once fewer.
- **Paths:** `monitoring/...` paths are relative to the parent workspace
  `~/projects/power-work-r9/`, which holds this repo and its sibling projects.

## 1. Context

You want a new program in `make_realtime_rack_summary_csv/` that reads the MGHPCC portal under
`https://portal.mghpcc.org/energy/pod/` and writes a CSV of current power for every rack, plus a
summary CSV by pod, by row and in total, into timestamped directories so time series can be
plotted later.

This stage does not build that program. It sets up the repo, probes the live portal enough to
replace assumptions with facts, and writes the detailed plan document for version 1. No product
code is written until you have reviewed that document.

Two requirements from you shape everything below:

- The program has a separate **probe** step that discovers what exists on the portal and writes a
  config file. The collect step reads that file.
- Probed values are never hard-coded or repeated in code, tests or docs. Config has one home, one
  loader, and is passed in.

## 2. What is already known

From the existing scrapers (`monitoring/scrape_power2.py`) and the rewrite
(`monitoring/rewrites/20260503-python-clean-b25c/`, called REWRITE below):

- Data comes from a JSON view of the same URL, one request per row and pod:
  `?rownum=<row>&podletter=<pod>&rtype=json&alerts=true`. No HTML scraping is needed.
- The response is `{"cabinet": [...]}`. Each cabinet has `name` (for example `R91-PX-C03`),
  `data.bus_side_idx`, and `data.A` / `data.B` with `active_power` in watts. Rack power is A + B.
- Login is CILogon OIDC with institutional SSO. There is no API key. The proven approach is
  Playwright Chromium with a persistent session and `context.request` fetches
  (`REWRITE/mghpcc_power/portal/`).
- **No existing code discovers rows or pods**; only row 9 pod A was ever fetched. But the HTML
  page itself advertises them: your screenshot shows a ROW selector (1 to 11 at the time) and a
  POD selector (A, B, C) at the top of the page. That selector is the probe's source of truth.
- The response carries no timestamp, and values can be several minutes stale.
- Saved sessions are about seven months old, so a fresh login is expected.
- `uv 0.9.17` is installed. The markdown rules live in `~/projects/md_rules/`.

## 3. Decisions taken for this stage

These are my defaults for the two questions you did not answer, plus related choices. Say so at
review if you want any of them changed.

| Topic | Decision |
|---|---|
| Tooling | `uv` + `pyproject.toml` + `pytest` + `ruff`, Python 3.11 or later |
| Output layout | `data/YYYY/MM/DD/<YYYYMMDDTHHMMSSZ>/` holding `racks.csv`, `summary.csv`, `run.json` |
| Settings file | `config/settings.toml`, hand-edited, committed |
| Probed config | `config/topology.json`, written only by the probe command, committed |
| Session state | Outside the repo, in a state directory named by a setting |
| Portal code | Port the small proven pieces from REWRITE into one `portal/` package, with attribution; no path dependency on REWRITE |
| Markdown | Follow `RULES_FOR_MDR_MARKDOWN.md` and `MERMAID_DIAGRAM_RULES.md`, copied into `agent-rules/` |
| Plan file names | `docs/plans/<YYYYMMDD>-<NN>-<slug>.md`, indexed in `docs/plans/README.md` with a status |
| Git | `git init -b main`, local commits only, no remote, no push; commit trailer `Helped by Claude` |
| License | MIT, matching the sibling repos |

## 4. Step A: scaffold the repo

Create in `~/projects/power-work-r9/make_realtime_rack_summary_csv/`:

    README.md
    AGENTS.md
    LICENSE
    .gitignore
    agent-rules/RULES_FOR_MDR_MARKDOWN.md
    agent-rules/MERMAID_DIAGRAM_RULES.md
    docs/plans/README.md
    docs/plans/20261213-01-bootstrap-and-plan-v1.md

- `docs/plans/20261213-01-bootstrap-and-plan-v1.md` is this plan, recorded as approved.
- `docs/plans/README.md` is the index: id, title, date, status (proposed, approved, implemented,
  superseded), and the rule that every plan is recorded there before work starts.
- `AGENTS.md` stays under about 100 lines and holds: purpose and scope, a navigation map, the
  plan-before-code workflow, the config rules from section 6.1, the markdown rules pointer, the
  auth and stale-value gotchas, the "do not modify sibling repos" rule, and a `Last updated` line.
  Rule stated in the file: update it in the same commit as any change it describes.
- `.gitignore` covers `data/`, `recon/`, `.venv/`, caches, and any session or cookie file.
- `README.md` says what the project is, its current status (planning), and points at `AGENTS.md`.

Commit: "Initial import: repo scaffold, agent rules, plan 01".

## 5. Step B: live recon of the portal

This needs you. A Chromium window opens for CILogon and you log in once.

Purpose: learn only what the plan document needs, chiefly how the ROW and POD selectors are
marked up so the probe can read them. It is not the full enumeration; that is the job of the
product's probe command. Every request targets a row and pod the page itself advertises.

1. Log in using REWRITE's existing helper, run from its own environment but pointed at a new state
   directory, so neither REWRITE's `data/` session nor `monitoring/.browser_data/` is touched:
   `python -m mghpcc_power.portal.spike --login-if-needed --data-dir <state> --browser-data <state>/browser`.
   Expected output for row 9 pod A is `cabinets=32`.
2. With that session, make at most eight requests, at least two seconds apart, saving raw
   responses to the gitignored `recon/` directory:
   - the bare `/energy/pod/` HTML page, to record the exact markup of the ROW and POD selectors
     (elements, link targets, how the selected item is marked)
   - the HTML page for two different advertised rows, to see whether the POD selector changes
     with the row or is the same on every page
   - the JSON for row 9 pod A, in full, to record every top-level and cabinet key
   - the JSON for two or three other advertised pairs, including the last pod letter of a row, to
     see whether every advertised pair has racks and what an advertised-but-empty pair returns
3. Write `docs/portal-recon-20261213.md`: what was requested, what came back, timings, and the
   answers to the open questions in section 7. Raw captures stay out of git.

The recon script is a scratch file that imports REWRITE's portal helpers read-only. It is not
committed and is not product code.

If the login cannot be completed, the plan document is still written, with each unanswered
question marked as unverified and the selector markup check moved into milestone 1.

## 6. Step C: write the version 1 plan document

File: `docs/plans/20261213-02-v1-probe-and-collect.md`, status "proposed". It must contain the
following.

### 6.1 Configuration design

This section is binding on the implementation, and is repeated in `AGENTS.md`.

- **Two kinds of config, each with exactly one home.**
  - Settings: how the program behaves (base URL, pacing, timeouts, retries, output root, state
    directory). Lives in `config/settings.toml`. It holds no row or pod ranges. The values are written there
    and nowhere else; the `Settings` dataclass defines types and validation only. Missing or
    unknown keys are errors.
  - Topology: what exists on the portal (the row and pod pairs, and each pod's expected racks).
    Lives in `config/topology.json`. Only `probe` writes it. It is never hand-edited.
- **One loader each.** `settings.py` and `topology.py` are the only modules that read those files.
  Everything else receives a `Settings` or `Topology` object as a parameter. No module-level
  globals, no reading config at import time.
- **No probed value appears in source.** No row numbers, pod letters, rack ids or rack counts in
  code, default arguments, docs or README examples. Tests use their own small fixture topology.
- **Portal protocol knowledge has one home.** The URL builder and query parameter names are in one
  function; JSON field names are in the parser only; the side mapping is in one place.
- **CSV schema has one home.** Column names and order are defined once in `schema.py` and used by
  the writers, the summary and the tests.
- **The topology file records its own provenance:** schema version, when it was generated, by
  which program version, the base URL probed, and the rows and pods the selector advertised.
- **Enforced by tests,** not by convention: a test scans the source tree for rack-id-shaped
  literals and fails if any appear outside test fixtures; the settings loader test rejects unknown
  and missing keys.

### 6.2 Commands

One console entry point with three subcommands:

- `auth`: status and interactive login; writes the session to the state directory.
- `probe`: writes `config/topology.json` atomically and prints what changed against the previous
  file. It works in two passes:
  1. Read the ROW and POD selectors from the portal's HTML page. This is the only source of the
     candidate rows and pods. The selector parsing lives in one function in `portal/`.
  2. Request the JSON once for each advertised row and pod pair, paced, to record that pair's
     racks. Pairs that return no racks are recorded as empty, not dropped silently.
  The probe never guesses or scans beyond what the page advertises. If the selectors cannot be
  found or parsed, it stops with a clear error and leaves the existing topology file untouched.
- `collect`: requires a topology file and fails with "run probe first" if there is none. Fetches
  each pod in the topology once, writes one timestamped run directory. It never changes the
  topology; racks that appear or go missing are reported as drift.

### 6.3 Outputs

- `racks.csv`, one row per rack: capture time (UTC), row, pod, rack id, side, bus A watts, bus B
  watts, total watts, status. A missing reading is an empty cell with a status, never zero.
- `summary.csv`, one row per pod, per row and one total, distinguished by a `level` column: power
  in W and kW, racks expected, racks reported, and a completeness flag so a partial total is
  visible as partial.
- `run.json`: settings used, topology identity, per-pod fetch result and timing, errors.
- Every CSV row carries the run timestamp so files concatenate into a time series. The run
  directory is written to a temporary name and renamed when complete.
- The document states the staleness caveat: the portal gives no reading time.

### 6.4 Structure, tests and milestones

- Module layout with a one-line responsibility each (`settings`, `topology`, `portal/`, `probe`,
  `collect`, `summary`, `schema`, `output`, `cli`), and which REWRITE pieces are ported.
- Error handling: auth expiry, transient failures with bounded retry, partial runs, exit codes.
- Tests: selector parsing against a saved HTML fixture (including a page with no selector, which
  must fail loudly), parser against fixtures (missing bus, duplicate names, empty list, HTML in alerts),
  summary totals equal the sum of rack rows, config tests from 6.1, output layout. No login needed.
- Milestones, each a reviewable commit: config and schema; portal and auth; probe and the first
  real `topology.json`; collect and CSVs; summary; docs.
- Out of scope for version 1: scheduling, plotting, alert history.

## 7. Open questions the recon must answer

1. How are the ROW and POD selectors marked up, and is the POD selector the same for every row
   or does it change with the selected row?
2. Does every advertised row and pod pair have racks, and what does an advertised pair with none
   return?
3. Are there top-level or cabinet keys beyond those seen in row 9 pod A?
4. How long does one request take, and is fetching every pod in sequence acceptable?
5. Do other pods use the same rack naming and the same A and B bus layout?

## 8. Step D: close out

- Update `docs/plans/README.md` (plan 01 implemented, plan 02 proposed), `AGENTS.md` and
  `README.md` to match what now exists.
- Commit: "Add portal recon findings and version 1 plan (plan 02)".
- Stop and hand plan 02 to you for review. No product code before that.

## 9. Verification

- `git -C make_realtime_rack_summary_csv log --oneline` shows the two commits; `git status` is
  clean; nothing under `recon/`, `data/` or the state directory is tracked.
- Markdown audit passes on every new `.md` file: no triple-backtick fences, no `---` rules, no
  language hints on fences.
- Every link in `AGENTS.md`, `README.md` and `docs/plans/README.md` resolves to a file that exists.
- Each open question in section 7 has an answer in the recon document, or is marked unverified
  with the reason.
- Plan 02 contains no row number, pod letter or rack id presented as configuration; examples are
  labelled as examples.
- The sibling repos are unchanged: `git status` in `monitoring/` and REWRITE shows no new changes.
