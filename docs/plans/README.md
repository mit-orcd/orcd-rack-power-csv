# Plans

Every piece of work in this repo starts as a plan document in this directory. The plan is
recorded here, and listed in the table below, before the work it describes begins.

## 1. Index

| Id | Plan | Date | Status |
|---|---|---|---|
| 01 | [Bootstrap the repo and write the version 1 plan](20261213-01-bootstrap-and-plan-v1.md) | 2026-12-13 | implemented |
| 02 | [Version 1: probe and collect](20261213-02-v1-probe-and-collect.md) | 2026-12-13 | implemented |
| 03 | [Documentation, development history and repeatable evals](20261213-03-docs-history-and-evals.md) | 2026-12-13 | implemented |
| 04 | [Publish the repo as mit-orcd/orcd-rack-power-csv](20261214-04-publish-to-github.md) | 2026-12-14 | implemented through step 6; step 7, making the repo public, waits for the user |
| 05 | [The saved login holds only what the portal needs](20261214-05-minimal-session-state.md) | 2026-12-14 | approved, in progress |

## 2. Rules

- File name: `<YYYYMMDD>-<NN>-<slug>.md`. The date is the day the plan was written; `NN` is the
  next unused id in the index.
- Status is one of: `proposed`, `approved`, `implemented`, `superseded`. A status may carry a
  short note, for example `approved, in progress`.
- A plan is not edited to change what was decided once it is approved. If the decision changes,
  write a new plan, and mark the old one `superseded` with a link to its replacement.
- Update this index in the same commit that adds a plan or changes its status.
- Plans follow the markdown rules in [`agent-rules/`](../../agent-rules/).
