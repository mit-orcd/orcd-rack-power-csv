# Testing and evals

What guards this program against regression, how to run it, and what each part protects. For
how to write new tests see [`howto/dev-test.md`](howto/dev-test.md).

## 1. The three layers

| Layer | Command | Needs a login | Time | Run it |
|---|---|---|---|---|
| Offline tests | `uv run pytest` | No | Under a second | Before every commit |
| Lint and format | `uv run ruff check .` and `uv run ruff format --check .` | No | Under a second | Before every commit |
| Live evals | `uv run pytest evals` | Yes | About a minute and a half | After any change to how the portal is read or how a run is written, and before calling a phase done |

There is also a checker for any run already on disk:

    uv run python evals/run_checks.py data/<year>/<month>/<day>/<run>

The three commands in the first two rows are the **gates**. A commit that does not pass them
does not go in.

## 2. Offline tests

In `tests/`: 238 tests on the program, plus the document tests, whose number grows with the
number of documents. They use a fake portal and invented rows, pods and racks, and need no
network, browser or login.

| File | Tests | What it protects |
|---|---|---|
| `test_rules.py` | 14 | The configuration rules: where each kind of knowledge may be written. See section 3 |
| `test_settings.py` | 24 | The settings loader is strict: missing, unknown, mistyped and out-of-range keys each fail and name the key; paths resolve against the settings file |
| `test_schema.py` | 5 | Column order, number and time formats, and that an absent reading renders as an empty cell |
| `test_portal_pure.py` | 50 | URL building, recognising the portal page, which cookies the portal needs, reading the selectors, and parsing a pod response in every shape seen or feared |
| `test_client.py` | 15 | Pacing, retry and backoff, and how each kind of bad response is classified |
| `test_topology.py` | 20 | The topology file round-trips, is byte-stable, rejects invalid content, and reports changes correctly |
| `test_probe.py` | 13 | The probe asks only for the page and the advertised pairs, is all or nothing, and the `probe` command's behaviour |
| `test_collect.py` | 13 | Every rack status, that empty pairs are skipped, that one failed pod does not stop a run, and the `collect` command's exit codes |
| `test_summary_output.py` | 11 | Summary arithmetic and counts; run directory naming; atomic, never-overwriting writes; the run record |
| `test_cli.py` | 17 | Usage errors, which settings file is used, `auth`, that a login is checked from a fresh session, and that only `auth login` opens a visible browser |
| `test_run_checks.py` | 25 | That the run checker passes a good run and catches each kind of damage |
| `test_saved_login.py` | 11 | That a login is saved without any other site's cookies, that an older file gives the browser only what is needed, and the file's permissions |
| `test_state_checks.py` | 20 | That the state checker passes what the program saves and catches each kind of excess |
| `test_docs.py` | Several per document | The markdown rules, that links and cited tests exist, that every plan is indexed, that guides use invented rack names, and that `AGENTS.md` stays short |

## 3. Rule tests

`tests/test_rules.py` reads the source tree and fails when knowledge leaks out of its one home.
These tests are what make the configuration rules in `AGENTS.md` real.

| Test | Fails when |
|---|---|
| `test_no_rack_name_in_source_or_settings` | Anything shaped like a rack name appears in `src/` or `config/settings.toml` |
| `test_shipped_settings_file_is_valid_and_holds_only_declared_keys` | The committed settings file has a key the code does not declare, or lacks one it does |
| `test_shipped_settings_file_names_no_real_portal` | The shipped settings file carries a portal address other than the placeholder |
| `test_local_settings_file_is_ignored_by_git` | `.gitignore` no longer lists the local settings file, so a real portal address could be committed |
| `test_shipped_state_directory_is_ignored_by_git` | `.gitignore` no longer lists the state directory the shipped settings name, so login cookies could be committed |
| `test_shipped_topology_file_is_ignored_by_git` | `.gitignore` no longer lists the topology file the shipped settings name, so facility layout could be committed |
| `test_column_names_are_written_only_in_the_schema` | A multi-word CSV column name is written as a literal outside `schema.py` |
| `test_topology_file_fields_are_written_only_in_the_topology_module` | A topology field name is written outside `topology.py` |
| `test_url_parameter_names_are_written_only_in_the_protocol_module` | A portal query parameter name is written outside `portal/protocol.py` |
| `test_session_cookie_names_are_written_only_in_the_protocol_module` | The name of the portal's session cookie is written outside `portal/protocol.py` |
| `test_response_field_names_are_written_only_in_the_parser` | A portal JSON field name is written outside `portal/parser.py` |
| `test_only_the_settings_module_reads_toml` | Any module but `settings.py` imports the TOML reader |
| `test_only_the_session_module_imports_playwright` | Any module but `portal/session.py` imports Playwright |
| `test_only_the_command_line_opens_the_browser_session` | Any module but `cli.py` imports the session module |

When you add a new kind of knowledge with one home, add a rule test for it.

## 4. Which tests guard which promise

The promises in [`design.md`](design.md) section 7, and where each is checked. If you change
code near one of these, run the named tests first.

| Promise | Guarded by |
|---|---|
| Nothing probed is in source or settings | `test_rules.py` |
| Each kind of knowledge has one home | `test_rules.py` |
| The probe asks only for what the page advertises | `test_probe.py::test_one_page_request_then_one_request_per_advertised_pair_in_page_order` |
| The topology is written whole or not at all | `test_probe.py::test_a_failing_pair_fails_the_whole_probe`, `TestProbeCommand::test_failure_leaves_the_existing_file_untouched` |
| An absent reading is never written as zero | `test_schema.py::test_absent_reading_renders_as_empty_cells_not_zero`, `test_portal_pure.py::TestParser::test_unusable_bus_value_gives_no_reading_rather_than_zero`, `test_collect.py::test_each_status`, the run checker |
| The summary equals a recomputation from the rack rows | `test_summary_output.py::TestSummary`, the run checker |
| A run is complete when visible and never overwritten | `test_summary_output.py::TestOutput` |
| Only `auth login` opens a visible browser | `test_cli.py::TestBrowserVisibility` |
| Exit code 2 means only "login required" | `test_cli.py::TestUsage`, and the login cases in `test_cli.py`, `test_probe.py`, `test_collect.py` |
| An expired login is recognised and not retried | `test_client.py::test_login_detour_is_recognised_and_not_retried` |
| The saved login holds only what the portal needs | `test_saved_login.py`, `test_portal_pure.py::TestSessionCookies`, the state checker, and the eval `test_saved_login_holds_only_what_the_portal_needs` |
| The offline tests need no network | `test_rules.py::test_only_the_session_module_imports_playwright`; every test uses the fake portal |
| The documents follow the markdown rules and their links work | `test_docs.py` |

## 5. The run checker

`evals/run_checks.py` judges one run directory against the contract in
[`reference.md`](reference.md) section 6. It is written independently of the program: it reads
the files as plain CSV and JSON, states the expected headers and status words itself, and
recomputes every derived number. If the program and the checker disagree, one has regressed.

It checks that:

- exactly the three files are present, with the documented headers
- the directory name and its date directories match the run time
- every row has the same run time, and no rack was fetched before the run started
- every status and side is a known word, and no rack is listed twice in a pod
- power cells are filled or empty as the status requires, and bus A plus bus B equals the total
- every summary line equals a recomputation from `racks.csv`: power, the three counts and the
  `complete` flag
- pods add up to rows, and rows to the total
- `run.json` is valid, lists the same pods as `racks.csv`, and agrees about which failed

It is used in three places: by hand on any run, by the offline tests on synthetic runs, and by
the live evals on a real one.

**The state checker.** `evals/state_checks.py` does the same for the saved login, against the
contract in [`reference.md`](reference.md) section 3. It states for itself what a saved login
may hold and reads the state directory as plain files. It reports, by name and site and never
by value: any file or directory other than the cookie file; a cookie for another site; a
portal cookie that is not needed; a field a browser does not need; and permissions that let
other users in. Run it by hand with `uv run python evals/state_checks.py`.

## 6. Live evals

`evals/test_live_portal.py`. Four checks, run on purpose, never as part of `uv run pytest`.
They make one request for the page, one for a pod, and one `collect`, all paced, and write only
to a temporary directory. The fourth makes no request. They read the settings file the command line would use, so
`RACK_POWER_CSV_SETTINGS` must name your own copy; the shipped file names no portal.

| Eval | What it establishes |
|---|---|
| `test_portal_page_still_advertises_its_rows_and_pods` | The page's selectors can still be read, and match the local topology |
| `test_one_pod_still_parses_into_complete_readings` | A pod response still has the shape the parser expects: every rack with a side and a power value |
| `test_collect_writes_a_run_that_conforms_to_the_contract` | The whole path works end to end and the run passes the run checker |
| `test_saved_login_holds_only_what_the_portal_needs` | The state directory on this machine passes the state checker |

**Reading a failure.** The message says which of five things has happened:

| Message mentions | Meaning | What to do |
|---|---|---|
| "No valid portal login" | The session has expired. Not a regression | `uv run rack-power-csv auth login`, then rerun |
| "Could not reach the portal named in" | The settings file in use has no working portal address, usually because `RACK_POWER_CSV_SETTINGS` is not set. Not a regression | Follow [`howto/use-install.md`](howto/use-install.md) step 5, then rerun |
| "No topology file" | This copy of the repo has not been probed yet. Not a regression | `uv run rack-power-csv probe`, then rerun |
| "the topology file is out of date" | Racks, rows or pods have changed at the facility. Not a regression | `uv run rack-power-csv probe`, then rerun |
| Anything else | The portal has changed its page or responses, or the program has regressed | Compare with the recon record; see [`howto/dev-extend.md`](howto/dev-extend.md) section 5 |

**Last known good:** 2026-12-14, 4 passed in 107 seconds.

## 7. Checks that are still done by hand

| Check | How | When |
|---|---|---|
| The interactive login | `uv run rack-power-csv auth login`, then `auth status` | After any change to `portal/session.py` or the login part of `cli.py` |
| Agreement with the portal page | Open one pod in a browser and compare its even plus odd side totals with that pod's line in `summary.csv` from a run made at about the same time. Expect them close, not equal: readings move | Once per phase |
| A second probe reports no changes | `uv run rack-power-csv probe` twice | After any change to `probe.py` or `topology.py` |
| No session behaves properly | Point a copy of the settings at an empty state directory and run `collect`; expect exit code 2 and nothing written. The steps are in [`howto/dev-test.md`](howto/dev-test.md) section 10 | After any change to the client or session |

## 8. What is not tested

- The real browser session code in `portal/session.py` runs only in the live evals and by hand.
- Nothing measures how long a login lasts or how the portal behaves under faster polling.
- The program has been run on one machine and one operating system.
