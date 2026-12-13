# Roadmap

Candidate next phases, with what is already known about each. Nothing here is committed to or
approved. Each would begin as a plan in [`plans/`](plans/README.md); see
[`howto/dev-start-a-phase.md`](howto/dev-start-a-phase.md).

The user's stated direction is in the opening request: the timestamped layout exists "so that
time series plotting is possible in the future".

## 1. Candidates at a glance

| Candidate | Why it matters | Main unknown | Touches |
|---|---|---|---|
| Scheduled collection | Without it there is no time series | How long a login lasts unattended | Outside the program, plus alerting on exit codes |
| Joining runs and plotting | The purpose the layout was chosen for | What plots are wanted | A new command or a separate tool reading `data/` |
| Phase currents and alerts | The response already carries them | Whether they are wanted, and in which file | Parser, model, schema |
| Session expiry warning | A lapsed login silently stops collection | Whether the portal reveals expiry in advance | Session, a new status output |
| Fetching without a browser | Lighter and faster to start | Whether the portal accepts plain requests with the saved cookies | `portal/session.py` only |
| Probing as part of collecting | Racks added to empty pairs are found sooner | Whether the extra requests are acceptable | `collect.py`, or scheduling |
| Storage that scales | One directory per run grows without bound | How often runs will be made | `output.py`, or a compaction tool |

## 2. Scheduled collection

**What is known.** `collect` is one-shot, never prompts, never overwrites, and reports its
outcome through exit codes (0 complete, 2 login required, 3 portal unreadable, 4 partial). One
run takes about a minute and a half. Two commands cannot use the saved login at once, so runs
must not overlap. The earlier project in `monitoring/` ran a long-lived collector and recorded
that it once stopped polling for most of a day while still running, which is an argument for
letting a scheduler start a fresh process each time.

**Open questions.**

- How long does a login last when it is used every few minutes, and when it is used rarely?
- What interval is wanted? Readings on the portal can be minutes old, so very frequent runs
  mostly repeat values.
- Who should be told, and how, when a run exits with 2?

**A sensible first step.** Run `collect` on a timer for a week, logging exit codes, and measure
when the login lapses. That measurement is needed before anything else can be designed.

## 3. Joining runs and plotting

**What is known.** Every row carries its run time and fetch time, and every file has the same
header, so runs concatenate directly. The how-to
[`howto/use-time-series.md`](howto/use-time-series.md) does it with `awk`. `summary.csv` already
gives one line per pod, per row and in total for each run, which is enough for the obvious
plots. The sibling projects have plotting code for a single pod that may be worth reading:
`monitoring/ts_plot.py` and `monitoring/plot_power2.py`.

**Open questions.**

- Which plots: facility total over time, per row, per pod, per rack?
- Should a column added in a later version be handled when joining older runs?
- Is a single joined file or a database wanted, or is reading the directories enough?

**Things to respect.** Partial runs are marked with `complete` set to `false`; a plot that
ignores it will show false dips. Rack names and counts must still come from the data or the
topology, never from the plotting code.

## 4. Phase currents and alerts

**What is known.** Each bus in the response has three phase currents
(`current_l1_hires` to `current_l3_hires`, in amps), and a rack may carry an `alert_list` of
rule names and HTML messages. Two rule names were seen. The test builders already emit both.
Adding columns at the end of `racks.csv` keeps existing columns in place.

**Open questions.** Whether alerts belong in `racks.csv`, in their own file, or nowhere; and
whether the portal's response differs when `alerts=true` is left off the request.

**How.** [`howto/dev-extend.md`](howto/dev-extend.md) section 2 is the recipe for a new column.

## 5. Session expiry warning

**What is known.** An expired login is detected only when a command runs. `auth status` checks
it with one request. The saved cookies are in the state directory and may carry expiry times,
which has not been examined.

**A sensible first step.** Look at whether the saved cookies have expiry times that match
observed behaviour. If they do, `auth status` could report time remaining.

## 6. Fetching without a browser

**What is known.** No page is rendered to read the data; requests go through the browser
context only to carry the login cookies. The cookies are also saved as a file. A plain HTTP
client using those cookies might work and would remove the browser from `probe` and `collect`,
leaving it only for `auth login`. This was deliberately left untested in version 1.

**What makes it cheap to try.** The client takes a fetch function. A second implementation of
that function is the whole change; nothing else needs to know. The live evals would show at
once whether the portal accepts it.

## 7. Smaller items

- **Parallel fetching.** Would shorten a run. Rate limits are unknown, and the user asked for
  restraint in requests, so this needs evidence before it needs code.
- **A "latest run" pointer.** A stable path to the most recent run, for consumers that want
  only the current values.
- **Probe on a schedule.** A periodic probe would keep the topology current without a person
  noticing drift. The topology is committed, so an automated probe would need a decision about
  who commits.
- **Other machines.** Everything has run on one macOS machine. Linux has not been tried.
- **A remote for the repo.** The sibling projects are on GitHub under `mit-orcd`. This repo has
  no remote. The topology file holds facility layout; decide whether that should be public
  before publishing.
