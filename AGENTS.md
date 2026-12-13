# AGENTS.md

Entry point for any agent or human working in this repository. Read this first. Update it in
the same commit as any change it describes, and keep it under about 100 lines by moving detail
into the documents it points at.

## 1. Purpose and scope

Produce CSV files of current power use for every rack shown under
`https://portal.mghpcc.org/energy/pod/`, plus a summary by pod, by row and in total, in
timestamped directories suitable for later time series work.

- **In this repo:** the probe and collect program, its config, its tests, its plans.
- **Not in this repo:** plotting, scheduling, and the sibling projects in the parent directory.

**Current state:** planning. No program code exists yet. Plan 02 (version 1) is proposed and
awaits the user's approval; do not start implementing it before then. See
[`docs/plans/README.md`](docs/plans/README.md) for the status of each plan.

## 2. Navigation map

| Want | Read |
|---|---|
| Project overview and status | [`README.md`](README.md) |
| Index of plans and their status | [`docs/plans/README.md`](docs/plans/README.md) |
| The version 1 design: commands, config, outputs, modules, tests | [`docs/plans/20261213-02-v1-probe-and-collect.md`](docs/plans/20261213-02-v1-probe-and-collect.md) |
| What the live portal returns (markup, JSON shape, timings) | [`docs/portal-recon-20261213.md`](docs/portal-recon-20261213.md) |
| Markdown rules | [`agent-rules/RULES_FOR_MDR_MARKDOWN.md`](agent-rules/RULES_FOR_MDR_MARKDOWN.md) |
| Diagram rules | [`agent-rules/MERMAID_DIAGRAM_RULES.md`](agent-rules/MERMAID_DIAGRAM_RULES.md) |

## 3. Workflow rules

- **Plan before code.** Write a plan in `docs/plans/`, list it in the index, and get the user's
  approval before starting the work. Naming and status rules are in the index file.
- **Keep the documents true.** A commit that changes behaviour, layout or status also updates
  this file, `README.md` and the plan index where they describe it.
- **Commits** are local only. Nothing is pushed unless the user asks. Subjects are imperative
  and capitalised, with no trailing period.
- **Do not modify anything outside this directory.** The sibling projects are read-only
  references. In particular, do not use or disturb their saved portal sessions.

## 4. Configuration rules

These are binding. They exist so that what the probe finds is written down once and nowhere else.

- **Settings** (how the program behaves) live in `config/settings.toml`. Values are written
  there and nowhere else; code defines types and validation only. It holds no row or pod ranges.
- **Topology** (which rows, pods and racks exist) lives in `config/topology.json`. Only the
  probe command writes it. It is never edited by hand.
- **One loader each.** Only the settings module and the topology module read those files.
  All other code receives the loaded object as a parameter. Nothing reads config at import time.
- **No probed value in source.** No row numbers, pod letters, rack ids or rack counts in code,
  default arguments, docs or README examples. Tests use their own small fixture topology with
  invented values. The one exception is a dated recon record, which reports what was observed.
- **One home for each kind of knowledge:** the portal URL and query parameters, the JSON field
  names, the selector parsing, and the CSV column names are each defined in exactly one place.
- **The probe reads what the portal advertises.** Rows and pods come from the ROW and POD
  selectors on the portal page. The probe never guesses or scans beyond them.

## 5. Things to know about the portal

- **Login** is CILogon with institutional single sign-on. There is no API key. A person must log
  in through a browser window; sessions expire, so ask the user when a login is needed.
- **Session state** (cookies, browser profile) lives outside the repo, in
  `~/.local/state/make-realtime-rack-summary-csv/`, and is never committed.
- **Data** comes from a JSON view of the portal page, one request per row and pod. A position
  with no rack is `null` in the response.
- **An expired login is not an error status.** It is a 200 HTML response whose final URL is on
  the login provider.
- **Readings are not timestamped** by the portal and can be minutes old. The timestamps this
  program writes are capture times, not measurement times.
- **Be polite.** Requests are paced and limited to what is needed. Rate limits are unknown.

## 6. Markdown rules at a glance

All markdown in this repo follows `agent-rules/RULES_FOR_MDR_MARKDOWN.md`: tilde fences only, no
language hints on fences, no horizontal rules, prose between fences, and 4-space indented blocks
for file trees, shell commands, JSON and SQL. The two files in `agent-rules/` are imported
verbatim and are themselves exempt.

Last updated: 2026-12-13
