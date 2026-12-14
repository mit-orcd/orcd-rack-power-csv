# Reference

The facts about the program in one place: its commands, its files and what every column and
setting means. For step-by-step guides see [`howto/`](howto/README.md); for how it works inside
see [`design.md`](design.md).

Row, pod and rack values in examples are invented.

## 1. Commands

All commands are run from the repo root as `uv run rack-power-csv <command>`.

| Command | What it does | Opens a browser window | Requests made |
|---|---|---|---|
| `auth login` | Opens the portal for a person to log in, then saves the session | Yes | A few |
| `auth status` | Says whether the saved session still works | No | 1 |
| `probe` | Reads the rows and pods the portal page offers, asks each pair for its racks, and writes the topology file if anything changed | No | 1, plus 1 per advertised pair |
| `probe --dry-run` | The same, but only prints what changed | No | The same |
| `collect` | Reads every pod that has racks and writes one run directory | No | 1 per pod with racks |

**Options that come before the command:**

| Option | Meaning |
|---|---|
| `--settings <file>` | Use this settings file. Default: the `RACK_POWER_CSV_SETTINGS` environment variable if set, otherwise `config/settings.toml` relative to the current directory |
| `--version` | Print the program version |
| `-h`, `--help` | Help; also available after any command |

Progress messages go to standard error. Results go to standard output.

## 2. Exit codes

| Code | Name in `cli.py` | Meaning | What to do |
|---|---|---|---|
| 0 | `OK` | Success. For `collect`, every pod was read, though racks may differ from the topology | Nothing |
| 1 | `USAGE` | Bad command line, invalid settings, missing or invalid topology, unusable session files, or a run directory that already exists | Read the message |
| 2 | `LOGIN_REQUIRED` | The saved login is absent or has expired. Nothing was written | `auth login` |
| 3 | `PORTAL_FAILED` | The portal could not be read after retries. Nothing was written | Try again later |
| 4 | `INCOMPLETE` | `collect` wrote a run, but one or more pods could not be read | See `run.json`; run again |

## 3. Files

| Path | What it is | In git |
|---|---|---|
| `config/settings.toml` | How the program behaves, as shipped: the portal address is a placeholder | Yes |
| `config/settings.local.toml` | Your copy of the settings, with the real portal address; chosen with `RACK_POWER_CSV_SETTINGS` | No; it is git-ignored |
| `config/topology.json` | Which rows, pods and racks exist; written only by `probe` | No; it is git-ignored and local to each machine |
| `data/` | The runs | No |
| `state/` (the state directory; see `auth.state_dir`) | The saved login: one file, `cookies.json` | No; it is git-ignored |

**What the saved login holds.** `state/cookies.json` is the whole of it: a JSON list holding
the portal's session cookie, `sessionid`, set for the portal's own host, with the eight fields
a browser needs to send it back (`name`, `value`, `domain`, `path`, `expires`, `httpOnly`,
`secure`, `sameSite`). The file can be read only by its owner, in a directory only its owner
can enter. No browser profile is kept, and no cookie from any site the sign-in passed
through. To check a state directory against this:

    uv run python evals/state_checks.py

It prints `OK`, or lists what is there that should not be, by name and site and never by
value.

## 4. Settings

`config/settings.toml` is the shipped file. Its `portal.base_url` is the placeholder
`https://PORTAL_PATH`, so it reaches no portal as it stands. Copy it to
`config/settings.local.toml`, set the real address there, and set `RACK_POWER_CSV_SETTINGS`
to that path; see [Install](howto/use-install.md) step 5.

Every key is required, unknown keys are rejected, and there are no
defaults in the code. Relative paths are resolved against the directory holding the file; `~`
is expanded.

| Key | Type | Meaning |
|---|---|---|
| `portal.base_url` | text | Address of the portal page. Must be http or https. A placeholder in the shipped file |
| `portal.request_pause_seconds` | number, 0 or more | Pause before each request after the first |
| `portal.request_timeout_seconds` | number, above 0 | How long to wait for one response |
| `portal.max_attempts` | whole number, 1 or more | Tries per request before giving up |
| `portal.retry_backoff_seconds` | number, 0 or more | Wait before a retry; multiplied by the number of retries so far |
| `auth.state_dir` | path | Where the saved login is kept. As shipped, `state/` at the repo root, which git ignores. If you move it, keep it somewhere git ignores or outside the repo |
| `auth.login_timeout_seconds` | number, above 0 | How long `auth login` waits for the person |
| `paths.topology_file` | path | The topology file |
| `paths.output_root` | path | Where run directories are written |

The file holds no rows, pods or racks. Those are only ever in the topology file.

## 5. The topology file

`config/topology.json`. Never edit it by hand; run `probe`. Shown here more compactly than the
file is written:

    {
      "advertised": {"pods": ["X", "Y"], "rows": ["91", "92"]},
      "base_url": "https://portal.example.test/energy/pod/",
      "generated_at_utc": "2026-12-13T14:25:01Z",
      "generator": "rack-power-csv 0.1.0",
      "pods": [
        {"pod": "X", "racks": ["rack-1", "rack-2"], "row": "91"},
        {"pod": "Y", "racks": [], "row": "91"},
        {"pod": "X", "racks": ["rack-9"], "row": "92"},
        {"pod": "Y", "racks": [], "row": "92"}
      ],
      "schema_version": 1
    }

| Field | Meaning |
|---|---|
| `schema_version` | Format version; currently 1. Any other value is refused |
| `generated_at_utc` | When the probe ran |
| `generator` | Program name and version that wrote it |
| `base_url` | The portal address that was probed. `collect` refuses a topology from a different address |
| `advertised.rows`, `advertised.pods` | Exactly what the page's selectors listed, in page order |
| `pods` | One entry for every advertised pair, including pairs with no racks |
| `pods[].racks` | Rack names as the portal gives them, in the portal's order |

Keys are written in alphabetical order, one rack per line, so `git diff` shows exactly what
changed. Row and pod values are text copied from the portal; nothing assumes they are numbers
or single letters.

## 6. Run directories

    data/
      2026/
        12/
          13/
            20261213T142501Z/
              racks.csv
              summary.csv
              run.json

The directory name is the run's start time in UTC. A directory appears only when all three
files are complete, and an existing one is never overwritten.

### 6.1 racks.csv

One row per rack: every rack in the topology, then any the portal reported that the topology
does not list.

| Column | Meaning |
|---|---|
| `run_at_utc` | When the run started; the same on every row |
| `fetched_at_utc` | When this rack's pod was received. Empty if the pod could not be read |
| `row` | Row, as the portal names it |
| `pod` | Pod, as the portal names it |
| `rack` | Rack name, as the portal gives it |
| `side` | `odd` or `even`. Empty if unknown |
| `bus_a_w` | Bus A power in watts, to one decimal place |
| `bus_b_w` | Bus B power in watts, to one decimal place |
| `power_w` | Bus A plus bus B, in watts. Empty unless both are present |
| `status` | One of the five below |

| Status | Meaning | Power cells | Counted as reported |
|---|---|---|---|
| `ok` | The rack reported | values | Yes |
| `no_busplugs` | The portal flags the rack as having no bus plugs | zeros, as the portal reports | Yes |
| `missing` | In the topology, but absent from the response or without a usable value on a bus | `power_w` empty | No |
| `unexpected` | Reported by the portal but not in the topology | values | Not expected, so counted separately |
| `fetch_failed` | The rack's pod could not be read | all empty | No |

An absent reading is always an empty cell, never a zero. A zero is a real reading.

**Example:**

    run_at_utc,fetched_at_utc,row,pod,rack,side,bus_a_w,bus_b_w,power_w,status
    2026-12-13T14:25:01Z,2026-12-13T14:25:03Z,91,X,rack-1,odd,3743.0,2814.1,6557.1,ok
    2026-12-13T14:25:01Z,2026-12-13T14:25:03Z,91,X,rack-2,,,,,missing

### 6.2 summary.csv

One line per pod that has racks, then one per row, then one total.

| Column | Meaning |
|---|---|
| `run_at_utc` | When the run started |
| `level` | `pod`, `row` or `total` |
| `row` | The row. Empty on the total line |
| `pod` | The pod. Empty on row lines and the total line |
| `power_w` | Sum of `power_w` over racks at this level that have a value, including unexpected ones |
| `power_kw` | The same in kilowatts, to three decimal places |
| `racks_expected` | Racks in the topology at this level |
| `racks_reported` | Of those, how many have a value in this run |
| `racks_unexpected` | Racks reported that the topology does not list |
| `complete` | `true` if every expected rack reported, otherwise `false` |

**Example, for the two racks above:**

    run_at_utc,level,row,pod,power_w,power_kw,racks_expected,racks_reported,racks_unexpected,complete
    2026-12-13T14:25:01Z,pod,91,X,6557.1,6.557,2,1,0,false
    2026-12-13T14:25:01Z,row,91,,6557.1,6.557,2,1,0,false
    2026-12-13T14:25:01Z,total,,,6557.1,6.557,2,1,0,false

The summary is computed from the rows of `racks.csv` and from nothing else. Sums of rounded
cells can differ from a written total by a fraction of a watt.

### 6.3 run.json

| Field | Meaning |
|---|---|
| `program` | Program name and version |
| `started_at`, `finished_at` | The run's start and end, UTC |
| `settings` | The settings in force |
| `topology.generated_at`, `topology.sha256`, `topology.racks` | Which topology was used |
| `pods[]` | For each pod read: `row`, `pod`, `ok`, `received_at`, `attempts`, `seconds`, `error` |

It holds no cookies or tokens.

## 7. What the times mean

The portal does not say when a reading was taken, and a reading can be minutes old.
`fetched_at_utc` is when this program received it. `run_at_utc` is when the run began. Pods are
read one after another, so the readings in one run are spread over a minute or more.
