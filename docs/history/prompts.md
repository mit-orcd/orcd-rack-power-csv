# Prompts

Every instruction the user gave during development, in order, word for word, with what it was
answering and what it led to. Typing errors are preserved. Quoted text is exempt from the
markdown rules.

The work was done by an AI coding agent (Claude Code) working in the parent directory
`~/projects/power-work-r9/`. All of it took place on 2026-12-13.

## 1. The opening request

**Context:** start of the session. The new directory existed and was empty. The session was in
plan mode: the agent could read but not change anything until a plan was approved.

    look at the code  in this directory.
    I want to create a new piece of code in make_realtime_rack_summary_csv/
    I want the new code to create a CSV showing the current power use
    in every rack that is under
    https://portal.mghpcc.org/energy/pod/

    The make_realtime_rack_summary_csv/ should be a git repo with a README.md and a docs/plans/
    where each plan document is recorded.
    It should have an AGENTS.md that is kept up to date for future and current agents.

    To start this project make a plan for writing a detailed plan document for a first version of
    a program to read/scrape the website data and create a CSV.
    Also include in the plan a summary csv that shows power by pod and row and total power.
    CSV files should be in timestamped/dated directory structures so that time series plotting is
    possible in the future.

**What it led to:** exploration of the sibling projects (section 8), then three questions to
the user (section 2), then plan 01.

**Things to notice in it:**

- It asks for a plan for writing a plan, not for code. The first deliverable was a plan
  document, and code came two approvals later.
- It sets the repo's permanent shape: its own git repo, `README.md`, `docs/plans/` with every
  plan recorded, and an `AGENTS.md` that is kept current.
- It names both outputs (per-rack CSV and a summary by pod, row and total) and the layout
  requirement (timestamped directories, for time series later).

## 2. Questions the agent asked, and the reply

**Context:** the agent had found that the portal needs a CILogon login and that the existing
scrapers had only ever read one row and pod. It asked three questions, each with a recommended
option:

1. *Live probe:* should a small read-only probe of the live portal be run while writing the
   plan, with the user logging in once? Recommended: yes.
2. *Tooling:* `uv` + `pyproject.toml` + `pytest` (recommended), or `venv` + `requirements.txt`?
3. *Output layout:* a date tree with one directory per run (recommended), flat run directories,
   or daily directories with timestamped file names?

The user declined the question form and answered in their own words:

    Yes - probe, but you may need me to reauthenticate if the tokens have expired. Also update the plan to include a separate probe step that
    produces a config file. DO NOT HARD CODE THE PROBED CONFIG RANDOMLY AL OVER THE PLACE. Plan to write the code like a professional software engineer
    without stupid duplication and repititon and with a proper, thoughtful config practice.

**What it led to:**

- The probe became a first-class step of the program that writes a config file, not a one-off.
- The configuration rules in `AGENTS.md` section 4, and the tests that enforce them.
- Questions 2 and 3 were not answered. The agent took its recommended options, listed them in
  plan 01 section 3 as defaults open to change, and they were approved with that plan.

## 3. A correction while the plan was being approved

**Context:** the agent presented plan 01. Its probe design fell back to a bounded scan of row
and pod values if the portal offered no list. The user interrupted the approval and attached a
screenshot of the top of the portal page. The screenshot showed a ROW selector with buttons 1
to 11, a POD selector with buttons A, B and C, and below them "EVEN SIDE" and "ODD SIDE" totals
in watts with three phase currents each.

    the HTML top of page [Image #1] ( see image ) shows the range of pods and rows that can be queried.
    The probe should try and use that information, rather than spamming indiscriminately.

**What it led to:** the scan was removed from the plan. The probe reads the page's selectors
and requests only the pairs they advertise. If the selectors cannot be read it stops; it does
not guess. The recon was also narrowed to requests the page itself advertises.

## 4. Approval of plan 01

**Context:** the revised plan 01 was presented again.

The user approved it through the plan approval control, with no text.

**What it led to:** the repo scaffold (commit `622eba6`), then the live recon.

## 5. The login retry

**Context:** during the recon a browser window was opened for the CILogon login. It was closed
before the login completed, and no session was saved. The agent asked how to proceed: retry
now, report that the login did not work in that window, or skip the recon.

    Retry now, I'm ready

**What it led to:** a second window, a successful login, seven paced requests, the recon record
and plan 02 (commit `3816073`).

## 6. Approval of plan 02

**Context:** the agent reported the recon findings and presented plan 02, listing seven
decisions in its section 13 for the user to confirm or change.

    plan looks good. Please go ahead and generate code and carry out testing.

**What it led to:** the six milestones of plan 02, each a commit, on the branch
`v1-probe-and-collect`, with the checks in plan 02 section 11 run against the live portal. None
of the seven decisions was changed.

## 7. The documentation request

**Context:** version 1 was complete. The user had run it themselves; a third run directory,
made by the user, was on disk.

    I tested and things work can you now make sure that all the docs for humans and agents have a enough information
    to support follow on phases of development. This includes notes on all prompts, learning and guidance so far in
    sufficient detail to support reproducibility of development. All evals and tests that are key for ensuring code
    does not regress.
    Documentation should include a well written human friendly how to collection both for tool use and for future development.

**What it led to:** plan 03 and this directory, the how-to collection, the reference, design
and testing documents, and the `evals/` directory.

## 8. Briefs the agent gave to its helpers

Before planning, the agent sent two read-only helper agents to survey the sibling projects.
These are condensed from the briefs; they are useful as a template for the questions worth
asking of an existing codebase before building beside it.

**Brief 1, the existing portal scrapers** (`monitoring/` and its rewrite):

1. What URLs exist under the portal path, and how are pods, rows and racks discovered:
   hard-coded or read from the portal?
2. How is the data actually obtained: a browser, plain HTTP, an underlying JSON endpoint? What
   are the response shape and the units?
3. Is login required, and how do the existing scripts handle it?
4. What CSV schemas, timestamp formats and file layouts do they write?
5. What are the dependencies and how is it run?
6. What problems, gotchas and lessons are recorded?
7. Which functions are worth reusing?

The helper was told to give file and line references, quote short excerpts, and say explicitly
when something was not found rather than guess.

**Brief 2, the conventions of the sibling projects:**

1. What do the agent instruction files contain, and what rules do they set?
2. What markdown and diagram rules must a new document follow?
3. How are plan and design documents named and structured?
4. What are the Python conventions: version, environment, dependencies, command-line style,
   output layout, tests?
5. What are the git conventions: ignore rules, license, commit style, whether data is committed?
6. What is the domain vocabulary: how are pods, rows, racks and buses named, and in what units?

What the two surveys found is summarised in [`lessons.md`](lessons.md) section 1 and in
plan 01 section 2.
