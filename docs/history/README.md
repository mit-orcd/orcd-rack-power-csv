# Development history

How this project came to be: what was asked, what was decided, what was learned, in enough
detail to repeat the work or to pick it up where it stopped.

| Document | What it holds |
|---|---|
| [`prompts.md`](prompts.md) | Every instruction the user gave, word for word, with its context and effect |
| [`decisions.md`](decisions.md) | The decisions that shaped the project, each with its reason and source |
| [`lessons.md`](lessons.md) | What the earlier projects and the portal taught, the user's standing guidance, and what is still unknown |
| [`../plans/`](../plans/README.md) | The plans themselves, with their status |
| [`../portal-recon-20261213.md`](../portal-recon-20261213.md) | What the live portal returned when it was examined |
| [`../portal-recon-20261214-session-state.md`](../portal-recon-20261214-session-state.md) | What the saved login held, and the trial that showed how little the portal needs |

**Keep this directory current.** At the end of each phase, add the user's prompts to
`prompts.md`, new decisions to `decisions.md`, anything learned to `lessons.md`, and a row to
the timeline below. Do it in the same commit that marks the plan implemented.

## 1. Timeline

On 2026-12-13 unless a date is given. Times are UTC and approximate; commit times are exact.
The commit ids are those of the published history, which was rewritten on 2026-12-14.

| Time | Phase | What happened | Result |
|---|---|---|---|
| 13:45 | Orientation | The user asked for the project (prompt 1). Two helper agents surveyed the sibling projects | Knowledge of the proven data and login routes, and of the conventions to follow |
| 13:55 | Planning | Three questions asked; the user answered one and added the config requirement (prompt 2). The plan was corrected to use the page's selectors (prompt 3) and approved | Plan 01 |
| 14:11 | Bootstrap | Repo initialised with README, AGENTS, plan index, rules, license | Commit `2452851` |
| 14:13 | Recon | First login window closed early; second succeeded (prompt 5). Seven paced requests | Recon record; five open questions answered |
| 14:20 | Design | Version 1 plan written from the recon evidence | Plan 02; commit `de1ddba` |
| 14:22 | Approval | The user approved plan 02 (prompt 6) | Branch `v1-probe-and-collect` |
| 14:27 | Milestone 1 | Skeleton, strict settings, schema, rule tests | Commit `57fe97c`; 34 tests |
| 14:29 | Milestone 2 | Portal logic without a browser | Commit `664a4df`; 85 tests |
| 14:32 | Milestone 3 | Browser session and `auth`; Chromium build installed; checked live | Commit `42abd91`; 93 tests |
| 14:40 | Milestone 4 | Topology and `probe`; first live probe, then a second showing no change | Commit `b232137`; 127 tests |
| 14:42 | Milestone 5 | `collect`, outputs, summary; two live runs; independent cross-check | Commit `08a9cef`; 151 tests |
| 14:44 | Milestone 6 | README, AGENTS, plan outcome | Commit `677bcc1` |
| 15:18 | User test | The user ran `collect` themselves | A third run on disk |
| 17:00 | Documentation | The user asked for documents, history and evals (prompt 7) | Plan 03; branch `docs-and-evals`; 185 program tests, document tests, 3 live evals |
| 12-14 | Publication | The user asked for a public repo (prompt 9). Audit of files and history; two questions answered (prompt 10); the topology file untracked; history rewritten; repo created private and checked from a fresh clone; the user chose to keep it private for now (prompt 13). Then the portal address in the shipped settings became a placeholder (prompt 14) the last real rack name was removed with a second rewrite (prompt 15), and the saved login moved from the home directory into a git-ignored `state/` in the repo (prompt 16) | Plan 04; `mit-orcd/orcd-rack-power-csv`, private |
| 12-14 | Saved login | The user asked for a check that the session state holds nothing extraneous (prompt 17). It held 28 cookies, 26 of them for sign-in sites, and a whole browser profile. A trial showed one cookie is enough; the program now saves only that | Plan 05; session recon record; `evals/state_checks.py` |
| 12-14 | Public | The user asked for the repo to be made public (prompt 20). The first private copy still served the commits that had been force-pushed away, so a fresh repo was created, checked from a fresh clone, and made public (prompt 21) | `github.com/mit-orcd/orcd-rack-power-csv`, public |

## 2. Repeating the development

To rebuild this project from nothing, or to build its like for another site, the order that
worked was:

1. **Read what already exists.** Survey nearby projects for the data route, the login route
   and the conventions. The two briefs are in `prompts.md` section 8.
2. **Ask before assuming.** Ask the user the few questions only they can answer, and ask what
   the site looks like if it cannot be seen.
3. **Write a short plan for the first phase and get it approved.** Plan 01 covered only the
   scaffold, a recon and the writing of the real plan.
4. **Scaffold the repo** with the entry-point documents and the rules, and commit.
5. **Recon the live system politely.** A handful of paced requests, raw captures kept out of
   git, findings written up with a date.
6. **Write the real plan from the evidence**, ending with the decisions the user should confirm.
7. **Build in milestones**, each one a commit with tests passing: configuration and schema
   first, then logic that needs no network, then the session, then each command with a live
   check.
8. **Verify against the live system** using checks written independently of the program.
9. **Record what happened**: the plan's outcome section, and this directory.

The commands that reproduce the checks are in [`../testing.md`](../testing.md). The steps for
starting the next phase are in [`../howto/dev-start-a-phase.md`](../howto/dev-start-a-phase.md).

## 3. The environment it was built in

| Item | Value |
|---|---|
| Machine | macOS (Darwin 25.6), Apple silicon |
| Python | 3.13, chosen by `.python-version`; the code needs 3.11 or later |
| Tooling | `uv` 0.9.17, `pytest` 9, `ruff` 0.17 |
| Browser automation | Playwright 1.66 with its matching Chromium build |
| Agent | Claude Code, starting in plan mode, with read-only helper agents for the initial survey |
| Exact dependency versions | `uv.lock` |
