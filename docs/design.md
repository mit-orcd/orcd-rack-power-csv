# Design

How the program works and why it is shaped the way it is. This document describes the code as
it stands and is updated when the code changes. The plan that led to it is
[plan 02](plans/20261213-02-v1-probe-and-collect.md); the reasons behind individual choices
are in [`history/decisions.md`](history/decisions.md).

## 1. The idea in one paragraph

The portal shows power per rack, one row and pod at a time, behind a login. The program logs
in once through a real browser and keeps that session. A **probe** reads which rows and pods
the portal page offers, asks each for its racks, and writes that down as the **topology**. A
**collect** reads the topology, asks each pod for its current readings, and writes one
timestamped **run**: a row per rack and a summary. Run it repeatedly and the runs form a time
series.

## 2. Data flow

~~~mermaid
flowchart TD
    person["Person at a browser"]
    portalPage["Portal page: row and pod selectors"]
    portalJson["Portal JSON view: one pod's racks"]
    stateDir["State directory: browser profile, cookies"]
    settingsFile["config/settings.toml"]
    topologyFile["config/topology.json"]
    authLogin["auth login"]
    probeCmd["probe"]
    collectCmd["collect"]
    racksCsv["racks.csv"]
    summaryCsv["summary.csv"]
    runJson["run.json"]

    person --> authLogin
    authLogin --> stateDir
    settingsFile --> probeCmd
    settingsFile --> collectCmd
    stateDir --> probeCmd
    stateDir --> collectCmd
    portalPage --> probeCmd
    portalJson --> probeCmd
    probeCmd --> topologyFile
    topologyFile --> collectCmd
    portalJson --> collectCmd
    collectCmd --> racksCsv
    racksCsv --> summaryCsv
    collectCmd --> runJson
~~~

The arrow from `racks.csv` to `summary.csv` is literal: the summary is computed from the rack
rows and nothing else.

## 3. Two kinds of configuration

This is the centre of the design, and came from the user's requirement that nothing probed is
ever hard-coded.

| | Settings | Topology |
|---|---|---|
| Answers | How should the program behave? | What exists on the portal? |
| File | `config/settings.toml` | `config/topology.json` |
| Written by | A person | The `probe` command, only |
| Read by | `settings.py`, only | `topology.py`, only |
| Changes when | Someone decides to | The facility changes |
| Committed | Yes, with a placeholder for the portal address; the real one is in a git-ignored copy | No; it describes the facility, so git ignores it |

`cli.py` loads each once and passes the resulting object to whatever needs it. No other module
opens a config file, and nothing is read at import time. Rows and pods are carried as opaque
text exactly as the portal gave them; the code never assumes they are numbers or letters and
never takes a rack name apart.

## 4. Who touches the outside world

Most of the code is pure: given inputs, it returns data. The parts that reach outside are few
and named.

| Group | Modules | Reaches outside |
|---|---|---|
| Wiring | `cli.py` | Yes: the command line, loading config, opening the session, exit codes |
| Browser | `portal/session.py` | Yes: Chromium and the one cookie file in the state directory |
| File formats | `settings.py`, `topology.py`, `output.py`, `files.py` | Only the paths they are handed |
| Portal knowledge | `portal/protocol.py`, `selectors.py`, `parser.py`, `client.py`, `errors.py` | No. The client calls a fetch function it is given |
| Logic | `probe.py`, `collect.py`, `summary.py` | No |
| Shared types | `model.py`, `schema.py`, `timestamps.py` | No |

- **Wiring** is the only code that acts on its own initiative. Everything else is handed what
  it needs: settings, a topology, a client, a clock.
- **The portal client is given a function that fetches a URL.** In production that function
  comes from the browser session; in tests it is a fake. This one seam is what lets the whole
  program be tested without a login.
- **Only `cli.py` imports `portal/session.py`, and only `portal/session.py` imports
  Playwright.**

The module-by-module table is in [`AGENTS.md`](../AGENTS.md) section 5.

## 5. How each command works

### 5.1 auth login

Opens a visible browser on the portal page, with no saved profile, and waits until the browser
is back on the portal page after the login detour. Of all the cookies the browser then holds,
it saves only the portal's session cookie, with owner-only permissions, and closes the
browser, which discards the rest. It then checks the login with one request from a second,
fresh browser that has only the saved file, so the check proves that what was saved is enough.

### 5.2 probe

1. Fetch the portal page and read the values of the row and pod radio inputs.
2. For every row and pod pair, in page order, fetch the JSON view and keep the names of the
   racks present.
3. Compare with the existing topology file. If nothing differs, leave the file alone.
   Otherwise print the changes and write the new file atomically.

Any failure aborts the probe before anything is written, so a topology is always complete.

### 5.3 collect

1. Load the topology. Refuse it if it came from a different portal address or holds no racks.
2. Note the start time. For each pod that has racks, fetch its JSON view.
3. Give every rack in the topology a row and a status, then add any racks the portal reported
   that the topology does not list.
4. Compute the summary from those rows.
5. Write the three files into a temporary directory and rename it to its timestamped name.

A pod that cannot be read after retries gets `fetch_failed` rows and the run continues. An
expired login stops the run at once and nothing is written.

## 6. Fetching and failure

Every request goes through one method in `portal/client.py`, which holds the one pacing rule
and the one retry loop.

| What comes back | Treated as | Retried |
|---|---|---|
| Final URL is not the portal page, or status 401 or 403 | Login required | No |
| Network error, timeout, status 500 or above | Transient | Yes |
| Any other status, wrong content type, invalid JSON, an `error` key, no rack list | Malformed | Yes |

The login check comes first because an expired session answers with status 200 and a login
page, which would otherwise look like a malformed response and be retried pointlessly.

## 7. Things that must stay true

These are the properties later work must not break. Each is guarded by a test or an eval; see
[`testing.md`](testing.md).

1. No row, pod, rack name or rack count appears in source or in the settings file.
2. Each kind of knowledge has one home: column names in `schema.py`, JSON field names in
   `portal/parser.py`, URL parameters and the session cookie name in `portal/protocol.py`,
   topology fields in `topology.py`.
3. The probe requests only the page and the pairs the page advertises.
4. Only `probe` writes the topology, and it writes all of it or none.
5. An absent reading is an empty cell, never zero.
6. The summary equals a recomputation from `racks.csv`.
7. A run directory is complete when visible and is never overwritten.
8. Only `auth login` opens a visible browser.
9. Exit code 2 means login required and nothing else.
10. The offline tests need no login, no browser and no network.
11. The saved login holds only what the portal needs: its session cookie, for its own host.
    No browser profile, and nothing from any site the sign-in passed through.

## 8. Where to extend it

| To add | Start in | How-to |
|---|---|---|
| A setting | `settings.py` and `config/settings.toml` | [`howto/dev-extend.md`](howto/dev-extend.md) section 1 |
| A column | `portal/parser.py`, `model.py`, `schema.py` | section 2 |
| A command | `cli.py`, plus a logic module | section 3 |
| A new output file | `output.py` | section 4 |
| A response to a portal change | `portal/selectors.py` or `portal/parser.py` | section 5 |

## 9. Known limits

- **Every login is a full sign-in.** Nothing from the sign-in sites is kept between logins.
- **A browser is started for every command**, even though no page is rendered for the data.
- **A run takes a minute or more**, and its readings are that far apart.
- **`collect` does not look at pairs that were empty at probe time.**
- **A login lasts at most the two weeks of the portal's session cookie**, perhaps less, and
  nothing warns before it lapses.
- **Nothing schedules runs or joins them.**

What is known about lifting each of these is in [`roadmap.md`](roadmap.md).
