# Plan 03: documentation for follow-on work, development history, and repeatable evals

- **Written:** 2026-12-13
- **Status:** approved 2026-12-13 by the request that started it (quoted in section 1);
  implemented 2026-12-13
- **Builds on:** [plan 02](20261213-02-v1-probe-and-collect.md), which delivered version 1

## 1. The request

After testing version 1, the user asked, verbatim:

> I tested and things work can you now make sure that all the docs for humans and agents have a
> enough information to support follow on phases of development. This includes notes on all
> prompts, learning and guidance so far in sufficient detail to support reproducibility of
> development. All evals and tests that are key for ensuring code does not regress.
> Documentation should include a well written human friendly how to collection both for tool
> use and for future development.

## 2. What this plan delivers

| Need in the request | Deliverable |
|---|---|
| Notes on all prompts, learning and guidance, enough to reproduce the development | `docs/history/`: timeline, every user prompt verbatim, decision log, lessons |
| Evals and tests that guard against regression | `docs/testing.md` mapping each test to what it guards; `evals/` holding the live checks that were done by hand during plan 02, made repeatable |
| How-to collection for tool use | `docs/howto/use-*.md` |
| How-to collection for future development | `docs/howto/dev-*.md` |
| Enough information for follow-on phases | `docs/design.md` (how it works and why), `docs/reference.md` (commands, files, columns, settings), `docs/roadmap.md` (candidate next phases and what is known about each) |

`README.md` becomes an overview with a quick start and a map of the documents. The reference
material it held moves to `docs/reference.md` so each fact is written in one place.
`AGENTS.md` gains the new map entries and two workflow rules: keep the history current, and
run the evals after changes to portal handling.

## 3. Evals

The checks made by hand against the live portal during plan 02 become code, so they can be
repeated after any change:

- `evals/run_checks.py`: checks one run directory against the documented contract (files
  present, headers, one row per expected rack, statuses valid, bus A plus bus B equals the rack
  total, summary lines equal a recomputation from `racks.csv`, pods add to rows and rows to the
  total). Usable from the command line on any run, and imported by the tests.
- `evals/test_live_portal.py`: opt-in pytest checks that need a valid login. They confirm the
  session works, the portal page still has readable selectors, one pod still parses, and a full
  `collect` into a temporary directory passes the run checks.
- The offline suite (`uv run pytest`) stays login-free and is unchanged in what it requires. It
  additionally applies the run checks to a synthetic run.

Evals are not run by `uv run pytest`; they are run on purpose with `uv run pytest evals`.

## 4. Rules for this work

- Every command shown in a how-to is run before the document is committed.
- User prompts are recorded verbatim, including typing errors. They are exempt from the
  markdown rules where the two conflict.
- No real row, pod or rack value appears in how-tos or examples, as elsewhere in the repo.
- No change to the program's behaviour.

## 5. Verification

- `uv run pytest`, `uv run ruff check .` and `uv run ruff format --check .` pass.
- `uv run pytest evals` passes against the live portal.
- `evals/run_checks.py` passes on the runs already in `data/`, and fails on a deliberately
  damaged copy of one.
- The markdown audit and link check pass on every document.

## 6. Outcome

Added after the work was done. Sections 1 to 5 are left as approved.

Everything in section 2 was delivered, and the checks in section 5 pass. The program's
behaviour is unchanged; nothing under `src/` was edited.

**Beyond what the plan listed:**

- **The documents are tested.** `tests/test_docs.py` enforces the markdown rules, checks that
  links and cited tests exist, that every plan is indexed, and that guides contain no real
  rack names. The plan called only for a manual audit; a test will still be there next phase.
- **Nine more tests for the design's promises.** Writing `docs/design.md` section 7 showed
  three promises with no test behind them: that only `auth login` opens a visible browser,
  that only the command line opens the session, and that portal field and parameter names
  stay in their one home. Each now has a test.
- **`tools/capture.py`.** A small developer tool that saves a raw portal response for study,
  using the program's own session and URL builder. It replaces the scratch script used for the
  first recon, which depended on a sibling project.

**What the work turned up:**

- The run checker, on its first use, found that the command-line tests mixed a fixed clock
  with the real one, producing runs whose racks were fetched before the run started. The
  program was right and the test fixture was wrong; the fixture was fixed.
- The run checker passes on all three real runs on disk, including the one the user made.
- The live evals pass: 3 checks in 87 seconds.

**Still to decide, by the user:** both branches (`v1-probe-and-collect` and `docs-and-evals`)
are unmerged, and the repo has no remote.
