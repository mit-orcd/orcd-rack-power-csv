# Plan 02: version 1, probe and collect

- **Written:** 2026-12-13
- **Status:** approved 2026-12-13; implemented 2026-12-13. What was built, and where it departs
  from this plan, is recorded in section 14
- **Builds on:** [plan 01](20261213-01-bootstrap-and-plan-v1.md) and the
  [portal recon of 2026-12-13](../portal-recon-20261213.md)

All row, pod and rack values in examples below are invented (rows `91` and `92`, pods `X` and
`Y`). They are deliberately not real, in keeping with the rule in section 4.3.

## 1. Goal and scope

Version 1 is a command-line program that:

1. reads from the portal which rows and pods it offers and which racks each one holds, and
   writes that to a config file (**probe**)
2. reads that config file, fetches the current power of every rack, and writes a rack CSV and a
   summary CSV into a new timestamped directory (**collect**)

It runs once per invocation and exits. Running it repeatedly builds the time series.

Out of scope for version 1: scheduling, plotting, phase currents, alert history. See section 12.

## 2. What the recon established

The full record is in the recon document. The points this plan depends on:

- The portal page lists its rows and pods as radio inputs in plain server HTML. The lists are
  the same on every page, so one request reads both.
- Data for one row and pod comes from a JSON view of the same URL. Its `cabinet` list has one
  entry per position; a position with no rack is `null`.
- Rack power is bus A `active_power` plus bus B `active_power`, in watts.
- A rack can be flagged `no_busplugs`, in which case the portal reports zeros for it.
- An expired login is a 200 response of type `text/html` whose final URL is on the login
  provider, not an error status.
- A request takes about 1 to 2.5 seconds. The portal does not say when a reading was taken.

## 3. How it fits together

~~~mermaid
flowchart LR
    settingsFile["config/settings.toml: hand edited"]
    topologyFile["config/topology.json: written by probe"]
    portal["Portal"]
    authCmd["auth"]
    probeCmd["probe"]
    collectCmd["collect"]
    stateDir["Session state: outside the repo"]
    runDir["data/YYYY/MM/DD/run: racks.csv, summary.csv, run.json"]

    settingsFile --> authCmd
    settingsFile --> probeCmd
    settingsFile --> collectCmd
    authCmd --> stateDir
    stateDir --> probeCmd
    stateDir --> collectCmd
    portal --> probeCmd
    probeCmd --> topologyFile
    topologyFile --> collectCmd
    portal --> collectCmd
    collectCmd --> runDir
~~~

The three commands share one portal client and one settings loader. Probe is the only writer of
the topology file; collect is the only writer of run directories.

## 4. Configuration design

### 4.1 Settings: how the program behaves

One hand-edited, committed file. It contains no rows, pods or racks.

**config/settings.toml:**

    [portal]
    base_url = "https://portal.mghpcc.org/energy/pod/"
    request_pause_seconds = 1.0
    request_timeout_seconds = 30
    max_attempts = 3
    retry_backoff_seconds = 5

    [auth]
    state_dir = "~/.local/state/make-realtime-rack-summary-csv"
    login_timeout_seconds = 300

    [paths]
    topology_file = "topology.json"
    output_root = "../data"

- The file is the only place these values are written. The `Settings` dataclass declares the
  fields and their types and validates them; it carries no default values.
- A missing key, an unknown key or a wrong type is an error that names the key. Nothing is
  silently defaulted.
- Relative paths are resolved against the directory that holds the settings file. `~` is
  expanded.
- The command line can choose which settings file to use (`--settings`). It does not override
  individual values; to change a value, edit the file. This keeps one source of truth.

### 4.2 Topology: what exists on the portal

One machine-written, committed file. Only the probe command writes it.

**config/topology.json, with invented values:**

    {
      "schema_version": 1,
      "generated_at_utc": "2026-12-13T14:25:01Z",
      "generator": "rack-power-csv 0.1.0",
      "base_url": "https://portal.mghpcc.org/energy/pod/",
      "advertised": {"rows": ["91", "92"], "pods": ["X", "Y"]},
      "pods": [
        {"row": "91", "pod": "X", "racks": ["R91-PX-C01", "R91-PX-C02"]},
        {"row": "91", "pod": "Y", "racks": []},
        {"row": "92", "pod": "X", "racks": ["R92-PX-C02"]},
        {"row": "92", "pod": "Y", "racks": []}
      ]
    }

- `advertised` is exactly what the page's selectors listed, in page order.
- `pods` has one entry for every advertised row and pod pair, including pairs with no racks, so
  the file shows that the pair was checked and found empty.
- Row and pod values are opaque text, copied verbatim from the selector. The program never
  assumes they are numbers or single letters, and never parses a rack name to recover them.
- The file is written with sorted keys and stable ordering so that `git diff` shows exactly
  what changed between two probes.
- Loading validates the schema version and structure and fails with a clear message otherwise.

### 4.3 Rules

These are binding and are repeated in `AGENTS.md`.

1. **Two kinds of config, one home each.** Settings in `settings.toml`; topology in
   `topology.json`. Nothing belongs in both.
2. **One reader each.** Only `settings.py` reads the settings file and only `topology.py` reads
   or writes the topology file. The command-line layer calls them once and passes the resulting
   objects down. No other module opens a config file, and nothing is read at import time.
3. **No probed value in source.** No row, pod, rack id or rack count appears in code, default
   arguments, the settings file, or usage examples in the docs.
4. **One home for each piece of portal knowledge:**

| Knowledge | Lives only in |
|---|---|
| Query parameter names, which are also the selector input names | `portal/protocol.py` |
| JSON field names and the side mapping | `portal/parser.py` |
| How to find the selectors in the HTML | `portal/selectors.py` |
| CSV column names, order, status words, number formats | `schema.py` |
| Run directory naming and timestamp formats | `output.py` |

5. **Enforced by tests, not by memory.** See section 9.

## 5. Commands

One console command, `rack-power-csv`, with a global `--settings` option and three subcommands.

### 5.1 auth

- `auth login` opens a visible browser at the portal, waits for the person to complete the
  login, then saves the session (browser profile plus a cookie file with owner-only permissions)
  in the state directory.
- `auth status` makes one request for the portal page and reports whether the session is valid.
- No other command ever opens a visible browser. If the session has expired they stop with exit
  code 2 and a message to run `auth login`. That makes probe and collect safe to run unattended.

### 5.2 probe

1. Request the portal page once and read the row and pod selector values from the HTML.
2. If either list is missing, empty or contains duplicates, stop with an error. Do not guess.
3. For each advertised row and pod pair, in page order, request the JSON once, pausing between
   requests, and record the names of the racks present.
4. If every pair was fetched successfully, write the topology file by writing a temporary file
   and renaming it. Then print what changed against the previous file: pairs added or removed,
   racks added or removed.
5. If any pair could not be fetched after retries, write nothing and leave the existing file as
   it was. A topology is all or nothing.

`probe --dry-run` does steps 1 to 3 and prints the differences without writing.

The probe makes one HTML request plus one JSON request per advertised pair, and nothing else.

### 5.3 collect

1. Load the topology. If there is none, stop with "run probe first" (exit code 1).
2. Note the run start time. This is the run timestamp.
3. For each pod in the topology that has at least one rack, in topology order, request the JSON
   once, pausing between requests, and turn it into rack readings.
4. Compare each pod's readings with the topology and give every rack a status (section 6.2).
5. Build the summary from the rack rows.
6. Write `racks.csv`, `summary.csv` and `run.json` into a temporary directory, then rename it to
   its final timestamped name.
7. Print a short report: where the run was written, the total, and any pods that failed or racks
   that drifted.

Collect never changes the topology. If racks have appeared or disappeared it says so and
suggests running probe.

### 5.4 Exit codes

| Code | Meaning |
|---|---|
| 0 | Success. For collect, every pod was fetched (drift is reported but is still success) |
| 1 | Usage or configuration error, including a missing or invalid topology |
| 2 | Login required; nothing was written |
| 3 | The portal could not be read; nothing was written |
| 4 | Collect wrote a run, but one or more pods could not be fetched |

## 6. Outputs

### 6.1 Layout

    data/
      2026/
        12/
          13/
            20261213T142501Z/
              racks.csv
              summary.csv
              run.json

- The directory name is the run start time in UTC. File names inside are fixed.
- While being written the directory has a temporary name beginning with a dot, so a reader
  never sees a half-written run. An existing directory is never overwritten.
- `data/` is gitignored.

### 6.2 racks.csv

One row per rack.

| Column | Meaning |
|---|---|
| `run_at_utc` | Run start time; the same on every row of a run |
| `fetched_at_utc` | When this rack's pod response was received |
| `row` | Row, as in the topology |
| `pod` | Pod, as in the topology |
| `rack` | Rack name as the portal gives it |
| `side` | `odd` or `even`, from the portal's side index |
| `bus_a_w` | Bus A power in watts |
| `bus_b_w` | Bus B power in watts |
| `power_w` | Bus A plus bus B, in watts |
| `status` | See below |

| Status | Meaning | Power cells |
|---|---|---|
| `ok` | Rack is in the topology and reported | values |
| `no_busplugs` | The portal flags the rack as having no bus plugs | as reported (zeros) |
| `missing` | In the topology but absent from the response, or present without a numeric reading | empty |
| `unexpected` | In the response but not in the topology | values |
| `fetch_failed` | The pod's request failed after retries | empty |

A reading that is absent is an empty cell, never a zero. Times are ISO 8601 UTC ending in `Z`.
Watts are written to one decimal place.

**Example, invented values:**

    run_at_utc,fetched_at_utc,row,pod,rack,side,bus_a_w,bus_b_w,power_w,status
    2026-12-13T14:25:01Z,2026-12-13T14:25:03Z,91,X,R91-PX-C01,odd,3743.0,2814.1,6557.1,ok
    2026-12-13T14:25:01Z,2026-12-13T14:25:03Z,91,X,R91-PX-C02,even,,,,missing

### 6.3 summary.csv

One row per pod, then one per row, then one total, told apart by `level`.

| Column | Meaning |
|---|---|
| `run_at_utc` | Run start time |
| `level` | `pod`, `row` or `total` |
| `row` | Row; empty on the total line |
| `pod` | Pod; empty on row and total lines |
| `power_w` | Sum of `power_w` over racks that have a value |
| `power_kw` | The same in kilowatts, to three decimal places |
| `racks_expected` | Racks in the topology at this level |
| `racks_reported` | Of those, how many have a value in this run |
| `racks_unexpected` | Racks reported that are not in the topology |
| `complete` | `true` only if every expected rack reported |

A total that is missing racks is still written, with `complete` false, so a low number is
visibly a partial number. The summary is computed from the rack rows and from nothing else, so
the two files cannot disagree.

**Example, invented values, for a topology holding only the two racks shown in 6.2:**

    run_at_utc,level,row,pod,power_w,power_kw,racks_expected,racks_reported,racks_unexpected,complete
    2026-12-13T14:25:01Z,pod,91,X,6557.1,6.557,2,1,0,false
    2026-12-13T14:25:01Z,row,91,,6557.1,6.557,2,1,0,false
    2026-12-13T14:25:01Z,total,,,6557.1,6.557,2,1,0,false

### 6.4 run.json

A record of the run for later diagnosis: start and finish times, program version, the settings
in force, the topology's generation time and checksum, and for each pod its outcome, attempts,
request time and any error text. It contains no cookies or tokens.

### 6.5 What the timestamps mean

The portal does not say when a reading was taken, and earlier monitoring showed values can be
several minutes old. `fetched_at_utc` is when this program received the value. The README will
say this plainly.

## 7. Code structure

    pyproject.toml
    uv.lock
    config/
      settings.toml
      topology.json
    src/rack_power_csv/
      cli.py
      settings.py
      topology.py
      schema.py
      model.py
      probe.py
      collect.py
      summary.py
      output.py
      portal/
        protocol.py
        selectors.py
        parser.py
        client.py
        session.py
        errors.py
    tests/
      fixtures/

| Module | Responsibility |
|---|---|
| `cli.py` | Argument parsing; loads settings and topology once; wires objects; maps errors to exit codes |
| `settings.py` | `Settings` dataclass and its strict loader |
| `topology.py` | `Topology` dataclass; load, validate, save atomically, compare two topologies |
| `schema.py` | CSV columns, status words, number formats |
| `model.py` | Plain data: a rack reading, a pod result |
| `probe.py` | Probe logic: selectors, then one fetch per pair, returns a `Topology` |
| `collect.py` | Collect logic: one fetch per pod, assigns statuses, returns the run's readings |
| `summary.py` | Pure function from rack rows to summary rows |
| `output.py` | Run directory naming, timestamps, atomic writing of the three files |
| `portal/protocol.py` | URL building and parameter names |
| `portal/selectors.py` | Reads advertised rows and pods from the page HTML, using the standard library parser |
| `portal/parser.py` | Turns one JSON response into rack readings |
| `portal/client.py` | Fetch and validate: login redirect, status, content type, JSON shape; retry |
| `portal/session.py` | The browser session and cookie file; the only module that imports Playwright |
| `portal/errors.py` | Error types: login required, transient, malformed |

**Design points:**

- Logic modules take their inputs as parameters (settings, topology, a fetch function, a clock)
  and return data. They do no file or network access of their own. That is what makes them
  testable without a login.
- Only `portal/session.py` imports Playwright. Everything else can be imported and tested
  without a browser installed.
- Each fact has one implementation: one URL builder, one retry loop, one atomic-write helper,
  one timestamp formatter. Probe and collect both use the same client.

**Ported from the sibling rewrite repo, with attribution in the source:** the cookie file
handling with owner-only permissions, opening the persistent browser context, the login wait,
the request adapter, the response validation order, and log-safe URL redaction. Each is a small
function. They are copied rather than imported so this repo stands alone.

**Not ported:** anything that assumes one row and pod, including the rewrite's defaults, its
storage layer and its collector loop.

**Dependencies:** Playwright at run time; pytest and ruff for development. Python 3.11 or later.

## 8. Error handling

| Situation | Behaviour |
|---|---|
| Session expired | Stop at once; nothing written; exit 2 with the command to run |
| Network error, timeout, server error, or malformed response | Retry up to the configured attempts with backoff |
| A pod still failing after retries, in collect | Its racks get `fetch_failed`; the run is written; exit 4 |
| Any pair failing after retries, in probe | Nothing written; existing topology untouched; exit 3 |
| Response has a top-level `error` key | Treated as a malformed response, with the text recorded |
| Rack entry lacks a numeric bus value | That rack's power cells are empty and its status is `missing` |
| Selectors not found in the page | Probe stops; exit 3; message says the page layout may have changed |
| Run directory already exists | Stop with an error; never overwrite |

Logs never contain cookies or full URLs from the login redirect chain.

## 9. Tests

All tests run without a login or a browser. Fixtures are small and synthetic, with invented
rows, pods and racks.

- **Settings:** a valid file loads; a missing key, unknown key and wrong type each fail and name
  the key; relative paths resolve against the settings file's directory.
- **Topology:** save then load returns the same object; output is byte-stable; bad schema
  version fails; comparison reports added and removed pairs and racks.
- **Selectors:** rows and pods are read from a fixture page in page order; a page with no
  selector, an empty list or duplicate values each fail loudly.
- **Parser:** full pod; `null` positions; missing `alert_list`; `no_busplugs`; a missing or
  non-numeric bus value; unknown side index.
- **Client:** login redirect is recognised from final URL and content type; retry on transient
  failures; no retry on login required.
- **Probe:** with a fake fetch, makes exactly one page request and one request per advertised
  pair; writes nothing if any pair fails.
- **Collect:** each status is produced in the right case; pods with no racks are not fetched;
  a failed pod does not stop the others.
- **Summary:** pod rows sum to row rows and row rows sum to the total; counts and `complete` are
  right for partial runs; the summary equals a recomputation from the rack rows.
- **Output:** directory path and name from a fixed clock; nothing visible until the rename; an
  existing directory is refused.
- **Rule enforcement:**
  - no rack-name-shaped literal anywhere under `src/` or in `settings.toml`
  - CSV column names appear as literals only in `schema.py`
  - only `portal/session.py` imports Playwright
  - only `settings.py` reads TOML, and only `topology.py` reads or writes the topology file

## 10. Milestones

Each milestone is one reviewable commit with tests passing and `ruff` clean. `AGENTS.md` and
`README.md` are updated in the same commit when they are affected.

| # | Milestone | Done when |
|---|---|---|
| 1 | Project skeleton, settings, schema | `uv sync` works; settings and schema tests pass; rule-enforcement tests in place |
| 2 | Portal logic without a browser: protocol, selectors, parser, client | Tests pass against fixtures |
| 3 | Session and `auth` | `auth status` reports correctly against the live portal; needs you if a login is due |
| 4 | Topology and `probe` | A live probe writes the first `config/topology.json`, which is committed |
| 5 | Collect, output, summary | A live run writes a run directory that passes the checks in section 11 |
| 6 | Documentation | README covers install, the three commands, the outputs and the caveats |

Milestones 3, 4 and 5 each include one live step. The session from the recon is in the state
directory already, so a new login is needed only if it has expired.

## 11. Verification of version 1

- All tests pass and `ruff` is clean.
- A live probe produces a topology whose advertised rows and pods match the page's selectors,
  and whose pod list has one entry per advertised pair.
- A second probe straight after reports no differences.
- A live collect writes one run directory with the three files.
- In `summary.csv`, pod rows add up to their row, and rows add up to the total.
- For one pod, the pod total is close to the even side plus the odd side shown on the portal
  page at about the same time (allowing for values that have moved).
- A second collect writes a second directory; concatenating the two `racks.csv` files gives a
  valid two-point time series.
- With the session deliberately absent, probe and collect exit with code 2 and write nothing.

## 12. Not in version 1

- **Scheduling.** Collect is one-shot and unattended-safe so that cron or launchd can call it
  later. Choosing an interval and installing a job is a later plan.
- **Plotting** and any joining of runs into one file.
- **Phase currents and alerts.** They are in the same response and can be added later as extra
  columns without disturbing existing ones.
- **Parallel fetching.** Requests are sequential and paced.
- **Fetching without a browser.** A plain HTTP client with the saved cookies might work and
  would be lighter. It is unproven, so version 1 uses the proven route.

## 13. Decisions to confirm

These are the choices in this plan most worth a second look. Each has a recommendation, which
is what the plan above assumes.

1. **Names.** Package `rack_power_csv`, command `rack-power-csv`.
2. **Empty pairs.** Collect skips pairs that had no racks at probe time, saving requests. Racks
   added to such a pair are found at the next probe, not by collect.
3. **Topology in git.** `config/topology.json` is committed, so its history shows when racks
   were added or removed.
4. **Racks with no bus plugs.** Written with the portal's zeros and status `no_busplugs`, and
   counted as reported.
5. **Pause between requests.** One second, giving a full pass in about a minute and a half.
6. **Drift.** Racks appearing or disappearing is reported and recorded but does not make
   collect exit non-zero.
7. **Test fixtures.** Synthetic, not real captures, so no real facility data is committed
   beyond the topology file.

## 14. Outcome and departures

Added after implementation. Sections 1 to 13 are left as approved.

All six milestones were completed, each as its own commit, with the checks in section 11 passing
against the live portal. The seven recommendations in section 13 were implemented as written.

**Departures from the plan:**

- **Two more small modules.** `timestamps.py` holds timestamp formatting and parsing, and
  `files.py` holds the atomic file write. Section 4.3 put timestamp formats in `output.py`, but
  the topology file needs them too, and `topology.py` should not depend on the output module.
- **Status and side words live in `model.py`**, as enumerations, not in `schema.py`. The schema
  renders rows built from those types, so the words have to be defined below it.
- **An unchanged topology is not rewritten.** If a probe finds nothing different, the file is
  left as it is, so its generation time and its git history change only when its content does.
- **Collect checks the topology against the settings.** It stops with exit code 1 if the
  topology was probed from a different portal address, or holds no racks.
- **Rule tests.** The column-name test covers the multi-word column names. Single words such as
  `row` and `pod` are also field names in the topology file, so they cannot be exclusive.

**Learned from the live portal:**

- Fully empty pairs exist and are read as empty without error, which settles the item left
  unverified by the recon.
- Many racks report exactly 0 W without being flagged as lacking bus plugs. They are written as
  `ok` with zeros, as the portal reports them.
- The Playwright version that was resolved needed a newer browser build than the one already on
  the machine, so `uv run playwright install chromium` is a required install step.
