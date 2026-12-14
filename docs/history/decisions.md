# Decision log

The decisions that shaped the project, each with its reason and where it came from. A later
phase that wants to change one should add a new entry that names the one it replaces, and
leave the old entry in place.

**Source** says who decided:

- **User**: stated by the user. See [`prompts.md`](prompts.md) for the words.
- **Default**: proposed by the agent and approved by the user as part of a plan.
- **Evidence**: forced by what the portal or the existing code does.

## 1. Project shape and process

| Id | Decision | Why | Source |
|---|---|---|---|
| D-01 | The project is its own git repo with `README.md`, `AGENTS.md` and `docs/plans/` | Asked for in the opening request | User, prompt 1 |
| D-02 | Work starts as a plan in `docs/plans/`, listed in the index, approved before the work begins | "each plan document is recorded"; the first deliverable asked for was itself a plan | User, prompt 1 |
| D-03 | `AGENTS.md` is updated in the same commit as anything it describes | "kept up to date for future and current agents" | User, prompt 1 |
| D-04 | Commits are local, on a branch per phase, one commit per milestone; nothing is pushed unless asked | Keeps each step reviewable; no remote was requested | Default, plans 01 and 02 |
| D-05 | Markdown follows the rules in `agent-rules/`, copied from the user's rules directory | The sibling projects all follow them | Evidence, sibling repos |
| D-06 | Nothing outside this directory is modified; sibling portal sessions are not used | The sibling repos say so, and their sessions were someone's working state | Evidence, sibling repos |

## 2. Configuration

| Id | Decision | Why | Source |
|---|---|---|---|
| D-07 | Probing is a separate step that writes a config file; collecting reads it | Asked for directly | User, prompt 2 |
| D-08 | Two kinds of config, one home each: `settings.toml` for behaviour, `topology.json` for what exists; one reader each; nothing probed appears in source | "DO NOT HARD CODE THE PROBED CONFIG" and "proper, thoughtful config practice" | User, prompt 2 |
| D-09 | The config rules are enforced by tests in `tests/test_rules.py` | A rule that is only written down drifts | Default, plan 02 |
| D-10 | Settings carry no defaults in code; a missing, unknown or mistyped key is an error | One source of truth for each value; a typo fails loudly | Default, plan 02 |
| D-11 | The command line chooses the settings file but does not override individual values | Two ways to set a value is two sources of truth | Default, plan 02 |
| D-12 | The topology file is committed to git | Its history shows when racks were added or removed | Default, plan 02 section 13 |
| D-13 | Rows and pods are opaque text copied from the portal; rack names are never parsed | No assumption about numbering or naming can then go stale | Default, plan 02 |

## 3. Reading the portal

| Id | Decision | Why | Source |
|---|---|---|---|
| D-14 | The probe takes rows and pods only from the page's selectors and never scans | "use that information, rather than spamming indiscriminately" | User, prompt 3 |
| D-15 | Data is read from the JSON view of the page, not scraped from HTML | The page's own script uses that view; it was already proven by the earlier scrapers | Evidence, recon |
| D-16 | Login is held in a browser profile plus a cookie file, used through Playwright | There is no API key; login is institutional single sign-on | Evidence, sibling repos |
| D-17 | The small proven pieces of the sibling rewrite are copied in, with attribution, not imported | The repo must stand alone; the rewrite assumes one pod | Default, plan 01 |
| D-18 | Session state lives outside the repo | It holds login cookies | Default, plan 01 |
| D-19 | Only `auth login` opens a visible browser; `probe` and `collect` stop with exit code 2 if the login has expired | So they are safe to run unattended | Default, plan 02 |
| D-20 | Requests are sequential with a one second pause | Rate limits are unknown; a full pass still takes under two minutes | Default, plan 02 section 13 |
| D-21 | An expired login is recognised from the final URL, not the status code | The portal answers 200 with a login page | Evidence, recon |
| D-22 | A probe is all or nothing, and an unchanged topology is not rewritten | A partial topology would silently drop racks; a rewrite with no change is noise in git | Default, plan 02 and its section 14 |

## 4. Outputs

| Id | Decision | Why | Source |
|---|---|---|---|
| D-23 | One CSV row per rack, plus a summary by pod, by row and in total | Asked for | User, prompt 1 |
| D-24 | Each run is written to `data/YYYY/MM/DD/<UTC timestamp>/` with fixed file names | "timestamped/dated directory structures" for time series; the specific layout was the agent's | User, prompt 1; Default, plan 01 |
| D-25 | Every row carries the run time and the time its pod was fetched, in UTC | Files concatenate into a series; a run spans a minute or more | Default, plan 02 |
| D-26 | Every rack in the topology gets a row and a status; an absent reading is an empty cell, never zero | Zero is a real reading on this portal, so absence must look different | Default, plan 02 |
| D-27 | Racks flagged as having no bus plugs are written with the portal's zeros and status `no_busplugs` | Report what the portal says, and let the reader filter | Default, plan 02 section 13 |
| D-28 | The summary is computed only from the rack rows, and carries expected and reported counts and a `complete` flag | The two files cannot disagree; a partial total is visibly partial | Default, plan 02 |
| D-29 | `collect` skips pairs that had no racks at probe time | Saves requests; the cost is that new racks there need a probe to be found | Default, plan 02 section 13 |
| D-30 | A failed pod does not stop a run (exit 4); an expired login does (exit 2); nothing is written if no pod could be read (exit 3) | A partial run is useful and marked; a run with nothing in it is not | Default, plan 02 |
| D-31 | Racks that differ from the topology are reported but are not an error | Drift is expected over time and is fixed by probing | Default, plan 02 section 13 |
| D-32 | A run directory is written under a temporary name and renamed; an existing run is never overwritten | A reader never sees half a run; history is never lost | Default, plan 02 |

## 5. Code and tests

| Id | Decision | Why | Source |
|---|---|---|---|
| D-33 | `uv`, `pyproject.toml`, `pytest` and `ruff`; Python 3.11 or later | The question was not answered; this was the agent's recommendation | Default, plan 01 |
| D-34 | Logic modules take what they need as parameters and do no file or network access; only `portal/session.py` imports Playwright | Everything but the browser can be tested without a login | Default, plan 02 |
| D-35 | Each kind of knowledge has one home (see `AGENTS.md` section 5) | "without stupid duplication and repititon" | User, prompt 2 |
| D-36 | Test fixtures are synthetic, with invented rows, pods and racks | No facility data is committed beyond the topology | Default, plan 02 section 13 |
| D-37 | Usage errors exit with 1, not the 2 that argparse uses | 2 means "login required" and must mean only that | Default, plan 02 |
| D-38 | Live checks are code in `evals/`, run on purpose, separate from the offline suite | The offline suite must never need a login; the live checks must be repeatable | Default, plan 03 |
| D-41 | The run checker states the output contract itself and does not import it from the program | A check that shares the program's definitions cannot notice when they change | Default, plan 03 |
| D-42 | The documents are checked by tests: markdown rules, links, cited tests, no real rack names in guides | The user asked for documents that support later phases; an untested document rots | Default, plan 03 |

## 6. Left out of version 1 on purpose

| Id | Decision | Why | Source |
|---|---|---|---|
| D-39 | No scheduling, plotting, phase currents or alert history | Keep version 1 small; none of them changes the files already written | Default, plan 02 section 12 |
| D-40 | No parallel fetching and no browser-free fetching | Unproven against this portal; the proven route is fast enough | Default, plan 02 section 12 |

What is known about each of the items in section 6 is in [`../roadmap.md`](../roadmap.md).

## 7. Publication

| Id | Decision | Why | Source |
|---|---|---|---|
| D-43 | The topology file is git-ignored and never committed. This replaces D-12 | It is the layout of the facility, not generic code; a rule test keeps it ignored | User, prompts 9 and 10 |
| D-44 | The repo is `mit-orcd/orcd-rack-power-csv`; the package and the command stay `rack-power-csv` | The user chose the name; renaming the command would change every guide for no gain | User, prompt 11 |
| D-45 | History was rewritten before publishing, so the topology file and local paths appear in no commit. Commit hashes changed | Ignoring a file does not remove it from earlier commits | User, prompt 10 |
| D-46 | The recon record gives no pod power totals; the counts of rows, pods and racks stay | The user's choice among three levels of redaction | User, prompt 10 |
| D-47 | The license stays MIT, with `mit-orcd` as the holder | Asked for, and already so | User, prompt 9 |
| D-48 | The repo is created private, checked from a fresh clone, and made public only on the user's word | Publishing cannot be taken back | Default, plan 04 |
| D-51 | The shipped settings file names no portal: `portal.base_url` is the placeholder `https://PORTAL_PATH` | Asked for directly | User, prompt 14 |
| D-52 | The real portal address lives in `config/settings.local.toml`, git-ignored and chosen with the existing `RACK_POWER_CSV_SETTINGS` variable; the evals and the capture tool read the same file as the command line | The program must still run somewhere, and an edited shipped file would sooner or later be committed. Two rule tests guard it | Default, following prompt 14 |
| D-53 | The one real rack name in plan 01 was replaced by an invented one, in every commit | Asked for; it was the last piece of the facility layout in the repo | User, prompt 15 |
| D-54 | Session state is kept in `state/` at the repo root, git-ignored, not in the home directory. This replaces D-18 | The user did not want the program cluttering people's home directories. A rule test keeps the directory ignored, since it holds login cookies | User, prompt 16 |
| D-55 | The saved login holds only the cookies a trial proves the portal needs, named in `portal/protocol.py`; at present one, the portal's session cookie | The user asked that the state hold only what is strictly needed, and chose proof by trial over keeping every cookie the portal sets | User, prompts 17 and 18 |
| D-56 | No browser profile is kept; each command starts a fresh browser context and gives it the saved cookie | The profile held history, caches and a second copy of every cookie, and the trial showed it is not needed | Evidence, session recon |
| D-57 | A login is checked from a second, fresh session that has only the saved file | The login browser still holds every sign-in cookie, so a check inside it proves nothing about what was saved | Default, plan 05 |
| D-58 | `evals/state_checks.py` states for itself what a saved login may hold; a fourth eval applies it to the real state | The same reasoning as D-41: a check that shares the program's definitions cannot notice when they change | Default, plan 05 |
| D-59 | Every login is a full sign-in; nothing from the identity providers is remembered | The cost of D-55, accepted with the plan | User, by approving plan 05 |
| D-60 | The repo is public. This ends D-50 | Asked for directly, after the saved login had been cut down | User, prompt 20 |
| D-61 | The public repo is a fresh one, not the first private copy made public | The first copy had been force-pushed, and GitHub still served the commits pushed away, with their ids listed in the repo's activity log | User, prompt 21 |
| D-50 | The repo stays private until the user has looked it over | The user's reply when asked whether to make it public | User, prompt 13 |
| D-49 | Only `main` is pushed; work still happens on a branch per phase | One public line of history; D-04 otherwise stands | Default, plan 04 |
