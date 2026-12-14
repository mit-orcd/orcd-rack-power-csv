# Prompts

Every instruction the user gave during development, in order, word for word, with what it was
answering and what it led to. Typing errors are preserved. Quoted text is exempt from the
markdown rules.

The work was done by an AI coding agent (Claude Code) working in the parent directory
`~/projects/power-work-r9/`. Sections 1 to 8 took place on 2026-12-13, and
sections 9 to 21 on 2026-12-14.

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

**What it led to:** the repo scaffold (commit `2452851`), then the live recon.

## 5. The login retry

**Context:** during the recon a browser window was opened for the CILogon login. It was closed
before the login completed, and no session was saved. The agent asked how to proceed: retry
now, report that the login did not work in that window, or skip the recon.

    Retry now, I'm ready

**What it led to:** a second window, a successful login, seven paced requests, the recon record
and plan 02 (commit `de1ddba`).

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

## 9. The publication request

**Context:** the next day. Version 1 and its documents were complete on the branch
`docs-and-evals`, the repo had no remote, and the session was again in plan mode.

    look at the code in the repo in this directory.
    make a plan to create a public repo at https://github.com/mit-orcd for this code.
    choose a sensible name that fits the repo and include in the plan and plan to use an MIT license.
    look through all the code carefully to make sure no secretes would be leaked and anything
    that is not generic code is in .gitignore

**What it led to:** an audit of every tracked file and every commit, then two questions
(section 10), then plan 04.

**Things to notice in it:**

- It asks for two different checks. "No secrets" is about credentials. "Anything that is not
  generic code" is wider: it covers facts about the facility, which are not secret in the
  usual sense but are not code either.
- It says `.gitignore`, but a file that was once committed stays in the history however it is
  ignored afterwards. Meeting the intent needed more than the words asked for.

## 10. Questions the agent asked about publishing, and the replies

**Context:** the audit found no credentials. It found the topology file tracked and present in
one earlier commit, and observed facility facts in the recon record, the plans and the history.
The agent asked two questions, each with three options and a recommendation.

1. *The topology file:* rewrite history so that it appears in no commit (recommended), publish
   one fresh commit with no earlier history, or keep the file public.
2. *Observed facts:* drop only the pod power totals from the recon record (recommended),
   publish everything as written, or remove every observed value.

The user chose from the question form:

    Rewrite history (Recommended)

    Drop power totals only (Recommended)

**What it led to:** the topology file is git-ignored and absent from every published commit;
the recon record keeps its counts and loses its power totals.

## 11. A question about the plan, and the name

**Context:** the first draft of plan 04 carried a note about a repository other than this one.
The user stopped the approval and asked what the note was doing there. Their message quoted
the note, so it is summarised here and not given word for word: it asked for the note to be
explained, and ended "I have no idea why that would be needed here?"

**What it led to:** the note was not needed, and was removed. A plan stays within its own repo.

**Context:** the plan was presented again with the name the agent had chosen, which was the
command name on its own.

    Lets call the repo orcd-rack-power-csv, can you fix that in the plan

**What it led to:** the repo is named `orcd-rack-power-csv`, with the `orcd-` prefix most
repos in the org carry. The package and the command keep the name `rack-power-csv`.

## 12. Approval of plan 04

**Context:** plan 04 was presented a third time, with the note removed and the name changed.

The user approved it through the plan approval control, with no text.

**What it led to:** the work recorded in plan 04 and its outcome section.

## 13. Whether to make the repo public

**Context:** the repo had been created private, pushed, and checked from a fresh clone. The
agent reported the results and asked whether to make it public now, with two options.

    Keep it private for now

**What it led to:** the repo stays private. Step 7 of plan 04 is left for the user, and the
command for it is in that plan's outcome section.

## 14. The portal address in the shipped settings

**Context:** the repo was on GitHub, private. The agent had reported what was done and what
was left.

    lets change this base_url = "https://portal.mghpcc.org/energy/pod/" to base_url = "https://PORTAL_PATH"

**What it led to:** the shipped `config/settings.toml` carries the placeholder. Because the
program must still read a real portal somewhere, the agent added a git-ignored
`config/settings.local.toml` chosen with `RACK_POWER_CSV_SETTINGS`, made the evals and the
capture tool read the same file as the command line, and added two rule tests. The request
was for the one line; the rest was the agent's, and is recorded as a default in the decisions.

**Things to notice in it:** it changes the settings file only. The address still appears in
`README.md`, `AGENTS.md`, the guides, the plans and this history, and in earlier commits of the
settings file.

## 15. The last real rack name

**Context:** the agent's report had listed, as something for the user to judge, that plan 01
gave one real rack name as an example. The user quoted that item back while the work of
section 14 was under way. The quotation is given here with the rack name left out.

    lets fix this
    One real rack name remains: plan 01 gives [the rack name] as an example of the naming. It was outside the two questions I asked.
        Removing it means one more rewrite and a force-push, which is cheap while the repo is private.

**What it led to:** a second rewrite of the history, replacing that name with an invented one
in every commit, and a forced push to the private repo. Commit ids changed again; the ones
cited in this directory are those of the final history.

## 16. Where the saved login is kept

**Context:** the shipped settings kept the saved login in a directory under the user's home.

    I don't want this

    state_dir = "~/.local/state/make-realtime-rack-summary-csv"

    cluttering up peoples home directories.
    Create a local state directory in the repo that is .gitignored and use that.

**What it led to:** the shipped `auth.state_dir` is `state/` at the repo root, which git
ignores, and a rule test keeps it ignored. The user's existing login was moved there. This
reverses the earlier decision that session state lives outside the repo.

## 17. What the saved login holds

**Context:** the saved login had just been moved into the repo directory. The session was in
plan mode.

    make a plan to check that the session state file does not hold extraneous information. It should only hold on to state strictly needed to access the portal.

**What it led to:** the check was read-only, so the agent made it while planning and reported
the result with the question in section 18: 28 cookies, of which 2 were the portal's, and a
whole browser profile. Then plan 05.

**Things to notice in it:** it asks for a check, and states the rule the check serves. The
check found the rule broken, so the plan had to cover the repair and a way to keep it repaired,
not only the looking.

## 18. How strict "strictly needed" is

**Context:** of the portal's own two cookies, one looked like the credential and the other
like a form-protection token that reading does not use. The agent asked whether to keep every
cookie the portal sets, or only those a trial proves are needed, and recommended the trial.

    Only what a test proves needed (Recommended)

**What it led to:** a trial against the live portal with chosen subsets of cookies. One cookie
was enough. Its name is written in `portal/protocol.py`, and nowhere else in the program.

## 19. Approval of plan 05

**Context:** plan 05 was presented, with its consequences listed: every login becomes a full
sign-in, and a login lasts as long as the portal's own session cookie.

The user approved it through the plan approval control, with no text.

**What it led to:** the work recorded in plan 05 and its outcome section.

## 20. Making it public

**Context:** plan 05 was finished and pushed; the repo was still private.

    now make public

**What it led to:** a last look at what a visitor would be able to reach, which found a
problem (section 21), and then the repo was made public.

## 21. What to do about the commits that had been pushed away

**Context:** before changing the visibility, the agent checked the private repo. The commit
that the forced push of section 15 had replaced was still being served, it still held the real
rack name, and the repo's activity log listed its id. The agent stopped and asked: publish a
fresh repo, publish as it was, or hold off.

    Fresh repo, then public (Recommended)

**What it led to:** the first private copy was set aside under another name, still private. A
new repo was created under the chosen name, the clean `main` was pushed to it, a fresh clone
was checked, and it was made public. The commits that were pushed away never reached it.
