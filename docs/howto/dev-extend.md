# How to extend the program

Recipes for the changes most likely to come next. Each lists every place that must change, in
the order to change them, so that nothing is left half done. For anything larger than a small
fix, first [start a phase](dev-start-a-phase.md).

The pattern behind all of them: **find the one home of the thing you are changing, change it
there, and let everything else receive it.** If you find yourself writing the same name or
value in a second place, stop and look for the home. The table of homes is in
[`AGENTS.md`](../../AGENTS.md) section 5.

## 1. Add a setting

Example: a setting for how many pods may fail before a run is abandoned.

1. **`config/settings.toml`**: add the key, with its value, under the right table. This is the
   only place the value is written.
2. **`src/rack_power_csv/settings.py`**: add a field of the same name to the matching
   dataclass, with a type and **no default**. Supported types are text, whole number, number
   and path. If the value has a valid range, add a line to `_validate`.
3. **`tests/conftest.py`**: add the key to `VALID_SETTINGS`.
4. **`tests/test_settings.py`**: add the key to the parametrised cases for a missing key, a
   wrong type and, if it has one, a value out of range.
5. **Use it**: read it from the `Settings` object that was passed in. Do not load the settings
   file anywhere new.
6. **`docs/reference.md`** section 4: add a row.

Check: `uv run pytest tests/test_settings.py tests/test_rules.py`. The rule test loads the
shipped settings file, so it fails if steps 1 and 2 disagree.

A new table works the same way: add a dataclass for it and a field for it on `Settings`.

## 2. Add a column

Example: the phase currents that each bus already reports.

Add new columns **at the end**, so that existing columns keep their positions in files already
written and in anything that reads them.

**For a column in `racks.csv`:**

1. **`src/rack_power_csv/portal/parser.py`**: add a constant for the response field's name,
   and read it in `_reading`. This is the only file that may contain the field name. Convert
   an unusable value to "no reading", as `_watts` does, never to zero.
2. **`src/rack_power_csv/model.py`**: add the field to `RackReading` and to `RackRow`.
3. **`src/rack_power_csv/collect.py`**: copy the field across in `_row`.
4. **`src/rack_power_csv/schema.py`**: add an entry at the end of `RACK_COLUMNS`, mapping the
   column name to a function that renders the cell. This is the only file that may contain
   the column name. Add a formatter if the unit is new.
5. **`evals/run_checks.py`**: add the name to `RACK_HEADER`, and add any consistency check
   that applies to the new values.
6. **Tests**: `tests/builders.py` `rack_entry` already emits the three phase currents; give it
   a parameter if you need to vary them. Update the expected rows in `tests/test_schema.py`
   and `tests/test_summary_output.py`, add parser cases to `tests/test_portal_pure.py`, and
   add a damage case to `tests/test_run_checks.py`.
7. **`docs/reference.md`** section 6.1, and the note on joining in
   [`use-time-series.md`](use-time-series.md) if older runs will lack the column.

**For a column in `summary.csv`:** add the field or property to `SummaryRow` in `model.py`,
compute it in `_line` in `summary.py` from the rack rows only, add it at the end of
`SUMMARY_COLUMNS` in `schema.py`, and recompute it independently in `_check_summary_line` in
`evals/run_checks.py`.

Check: all three gates, then `uv run pytest evals`.

## 3. Add a command

Example: a command that joins runs into one file.

1. **Put the logic in its own module** under `src/rack_power_csv/`, as a function that takes
   what it needs as parameters and returns data. It should not read the settings file, open
   the session or print.
2. **`src/rack_power_csv/cli.py`**: write a handler with the same shape as the others. It
   receives the loaded settings, the parsed arguments and a `connect` function, and returns an
   `ExitCode`. Call `connect` only if the command needs the portal; a command that only reads
   `data/` should not start a browser.
3. **Register it** in `build_parser` with `_add(commands, "<name>", <handler>, "<help text>")`,
   and add any options to the parser that `_add` returns.
4. **Errors**: raise one of the existing error types where it fits. `main` already turns them
   into exit codes. Do not use exit code 2 for anything but "login required".
5. **Tests**: test the logic module directly, and test the command through the `run_cli`
   fixture in `tests/conftest.py`, which runs the real command line against the fake portal
   and returns the exit code, standard output and standard error.
6. **Documents**: `docs/reference.md` section 1, a how-to guide, and the module table in
   `AGENTS.md` section 5.

## 4. Add an output file

1. **`src/rack_power_csv/output.py`**: add a constant for the file name, and write the file
   inside `write_run` before the rename, so that the run directory is still complete the
   moment it appears.
2. If it is a CSV, define its columns in `schema.py` as a mapping like the existing two and
   write it with `_write_csv`.
3. **`evals/run_checks.py`**: add the file name to `FILES` and check its content.
4. **Tests**: `tests/test_summary_output.py` and a damage case in `tests/test_run_checks.py`.
5. **`docs/reference.md`** section 6.

## 5. Respond to a change in the portal

You will know because `probe` reports that a selector was not found, a command reports an
unexpected content type or a missing rack list, or the live evals fail.

1. **Look before changing anything.** Capture the page and one pod's response:
   [Investigate the portal](dev-investigate-portal.md). Compare with
   [`../portal-recon-20261213.md`](../portal-recon-20261213.md) to see exactly what moved.
2. **Write down what you found** in a new dated record, `docs/portal-recon-<YYYYMMDD>.md`.
3. **Make a test fail first.** Change the synthetic page in
   `tests/fixtures/portal_page.html`, or the builders in `tests/builders.py`, to the new
   shape, keeping invented values. The tests that read them should now fail.
4. **Change the one home:**

| What changed | Change only |
|---|---|
| How the row and pod lists appear in the page | `portal/selectors.py` |
| The names of the query parameters | `portal/protocol.py` |
| The address or the JSON view's parameters | `config/settings.toml` for the address; `portal/protocol.py` for the parameters |
| Field names or structure in the JSON | `portal/parser.py` |
| How an expired login looks | `portal/client.py` `_validate` |
| The login flow itself | `portal/session.py` |

5. **Run the gates, then the live evals.**
6. **Run a probe** if the set of rows, pods or racks may now read differently, and commit the
   topology.
7. **Record it**: a lesson in `docs/history/lessons.md`, and an update to `docs/design.md` if
   the description there is no longer true.

If the same change would also be needed in a second file, the knowledge has leaked out of its
home. Move it back and add a rule test in `tests/test_rules.py`.

## 6. Change the topology file format

1. **`src/rack_power_csv/topology.py`**: raise `SCHEMA_VERSION`, and change `_to_document` and
   `_from_document` together. The field names live only here.
2. An old file is then refused with a message to run a probe, which regenerates it. Do not
   write a converter unless history must be preserved.
3. **Tests**: `tests/test_topology.py`.
4. Run a probe, commit the new file, and update `docs/reference.md` section 5.

## 7. Change how a rack's status is decided

The statuses are a contract with whoever reads the files. Changing what an existing status
means is a breaking change; prefer adding a new one.

1. **`src/rack_power_csv/model.py`**: the status words, in `RackStatus`.
2. **`src/rack_power_csv/collect.py`**: `_expected_status` and `classify` decide which applies.
3. **`src/rack_power_csv/summary.py`**: check whether the new status counts as reported.
4. **`evals/run_checks.py`**: add it to the right set of statuses.
5. **Tests**: `tests/test_collect.py::test_each_status` and the fixture run in
   `tests/test_run_checks.py`, which is meant to contain every status.
6. **`docs/reference.md`** section 6.1.

## 8. Fetch without a browser

Not built; see [`../roadmap.md`](../roadmap.md) section 6. The place it would go is small.
`PortalClient` is given a function that takes a URL and returns a `FetchResponse`. Today
`BrowserSession.request_get` supplies it. A second supplier, using the saved cookies with a
plain HTTP client, could be passed in from `connect` in `cli.py` without any other module
changing. The live evals would show at once whether the portal accepts it.
