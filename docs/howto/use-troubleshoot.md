# How to fix a problem

Find the message you saw, or the exit code, and follow the row. To see the exit code of the
last command, run `echo $?` straight after it.

## 1. By exit code

| Code | Meaning | First thing to do |
|---|---|---|
| 1 | Something is wrong with the command, the settings, the topology or the local session files | Read the line starting `Error:` and find it in section 2 |
| 2 | The login has lapsed. Nothing was written | [Log in](use-log-in.md) and rerun |
| 3 | The portal could not be read. Nothing was written | Wait and rerun; if it persists, see section 3 |
| 4 | `collect` wrote a run but could not read some pods | See section 4 |

## 2. By message

### 2.1 Login and browser

| Message | Cause | Fix |
|---|---|---|
| `Login required: the portal sent the request to ... for login` | The saved login has expired, or there is none | `uv run rack-power-csv auth login` |
| `Login required: the login was not completed ...` | The login window was closed early or timed out | Run `auth login` again; leave the window open until it closes itself |
| `could not start the browser: ... Executable doesn't exist ...` | The browser build is missing, often after `uv sync` updated Playwright | `uv run playwright install chromium` |
| `could not start the browser: ...` with any other detail | The browser could not be launched | Rerun; if it persists, reinstall it with `uv run playwright install chromium` |
| `... can be read by other users; run: chmod 600 ...` | The cookie file's permissions are too open | Run the `chmod` command shown |
| `... is not valid JSON; log in again` | The cookie file is damaged | `uv run rack-power-csv auth login` |

### 2.2 Settings

| Message | Cause | Fix |
|---|---|---|
| `settings file not found: ...` | The command was run from another directory, or `--settings` points nowhere | Run from the repo root, or pass `--settings <file>` before the subcommand |
| `unknown setting: <table>.<key>` | A key in `config/settings.toml` that the program does not know, often a typo | Correct or remove it |
| `missing setting: <table>.<key>` | A required key is absent | Add it; every key is listed in [`../reference.md`](../reference.md) section 4 |
| `<table>.<key>: expected ..., got ...` | The value has the wrong type | Fix the value |
| `<table>.<key> must ...` | The value is out of range | Fix the value |

### 2.3 Topology

| Message | Cause | Fix |
|---|---|---|
| `no topology file at ...; run: rack-power-csv probe` | `collect` was run before any probe | [Run a probe](use-probe.md) |
| `... is not a valid topology file ...` | The file was edited by hand or is damaged | [Run a probe](use-probe.md); it replaces the file |
| `the topology was probed from ... but the settings point at ...` | `portal.base_url` was changed after the last probe | Run a probe |
| `the topology holds no racks` | The last probe found nothing | Run a probe; if it still finds nothing, look at the portal in a browser |
| `N racks differ from the topology (see the status column)` | Racks were added or removed at the facility since the last probe. Not an error | Run a probe when convenient. Look for `missing` and `unexpected` in the `status` column of `racks.csv` to see which |

### 2.4 Output

| Message | Cause | Fix |
|---|---|---|
| `... already exists; not overwriting it` | Two runs started in the same second | Run again |

## 3. The portal cannot be read (exit code 3)

| Message contains | Cause | Fix |
|---|---|---|
| `request to https://PORTAL_PATH failed: ...` | The program is reading the shipped settings, whose portal address is a placeholder | Make your own settings file and point `RACK_POWER_CSV_SETTINGS` at it: [Install](use-install.md) step 5 |
| `request to ... failed: ...` | Network trouble or a timeout | Check your connection; rerun |
| `the login completed, but the portal did not set its session cookie ...` | The portal has changed the cookie it uses to recognise a login | The program needs a change: see [Extend](dev-extend.md) section 5, and the session recon record |
| `the portal returned status 5..` | The portal is having trouble | Rerun later |
| `expected application/json, got text/html` | The portal answered with a page instead of data | Open the portal in a browser. If it is showing a maintenance or error page, wait. If it looks normal, the portal may have changed: see the last row |
| `the row selector was not found ...` or `the pod selector ...` | The portal page no longer has the selectors the probe reads | Open the portal in a browser. If the ROW and POD buttons are gone or different, the program needs a change: see [`dev-extend.md`](dev-extend.md) section 5 |

Each request is tried three times with a pause before the program gives up; the numbers are in
your settings file.

## 4. A run was written but is incomplete (exit code 4)

1. The lines starting `Not read:` name the pods that failed and why.
2. The run on disk is still valid. The racks of the failed pods have status `fetch_failed` and
   empty power cells, and every affected line in `summary.csv` has `complete` set to `false`.
3. `run.json` in the run directory records the error and the number of attempts for each pod.
4. Run `collect` again. The incomplete run stays; it is marked as such and does no harm.

If the same pod fails every time while others succeed, open that pod in a browser to see
whether the portal itself is failing for it.

## 5. The numbers look wrong

| You notice | Explanation |
|---|---|
| Many racks at exactly `0.0` | The portal reports zero for them. Those with status `no_busplugs` are flagged by the portal as having no bus plugs; others are simply drawing nothing |
| A total lower than expected | Check `complete` and `racks_reported` on that line of `summary.csv`. A partial run has a partial total |
| The same value in several runs | The portal's readings can be minutes old. It does not say when a value was measured |
| A total that differs slightly from the portal page | Readings move between your run and your look at the page. Expect close, not equal |
| Pod lines that do not sum exactly to the row line | Each cell is rounded to a tenth of a watt; sums of rounded cells can differ by a fraction of a watt |

To test whether a run is internally consistent:

    uv run python evals/run_checks.py <run directory>

## 6. Still stuck

1. Confirm the basics: `uv run rack-power-csv auth status` and `uv run pytest`.
2. Run the live checks, which say whether the portal has changed: `uv run pytest evals`. How to
   read their result is in [`../testing.md`](../testing.md) section 6.
3. Look at what the portal actually returns:
   [`dev-investigate-portal.md`](dev-investigate-portal.md).
