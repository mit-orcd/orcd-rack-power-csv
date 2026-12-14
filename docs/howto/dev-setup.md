# How to set up for development and find your way around

Get from a fresh checkout to a point where you can change the code with confidence.

## 1. Set up

**1. Install as a user would.** Follow [Install](use-install.md). Development needs nothing
more: `uv sync` installs `pytest` and `ruff` as well.

**2. Run the gates.** All three must pass before you change anything, so you know you are
starting from a good state:

    uv run pytest
    uv run ruff check .
    uv run ruff format --check .

The tests take under a second and need no login.

**3. Optionally, confirm the live path works.** This needs a login
([Log in](use-log-in.md)) and takes about a minute and a half:

    uv run pytest evals

## 2. Read these first

In this order; about twenty minutes in all.

1. [`AGENTS.md`](../../AGENTS.md): the rules that bind every change, and the module map.
2. [`../design.md`](../design.md): how the program works and the promises it keeps.
3. [`../history/lessons.md`](../history/lessons.md): what has already been learned the hard way.
4. [`../testing.md`](../testing.md): what guards against regression.

## 3. The layout

    AGENTS.md                 rules and module map; the entry point
    README.md                 overview and quick start
    pyproject.toml, uv.lock   project definition and pinned dependencies
    config/
      settings.toml           how the program behaves, as shipped; names no portal
      settings.local.toml     your copy with the portal address; git-ignored
      topology.json           what exists on the portal; written only by probe; git-ignored
    src/rack_power_csv/       the program
      cli.py                  wiring: arguments, config loading, session, exit codes
      settings.py             settings file
      topology.py             topology file
      probe.py, collect.py, summary.py    the logic of each step
      output.py               run directories and files
      model.py, schema.py, timestamps.py, files.py    shared building blocks
      portal/                 everything that knows how the portal behaves
    tests/                    offline tests, with a fake portal in builders.py
    evals/                    live checks, the run checker and the state checker
    tools/capture.py          saves a raw portal response for study
    docs/
      howto/                  these guides
      reference.md            commands, files, columns, settings
      design.md               how it works and why
      testing.md              what guards against regression
      roadmap.md              candidate next phases
      history/                prompts, decisions, lessons, timeline
      plans/                  every plan, with its status
      portal-recon-*.md       what the live portal returned, by date
    agent-rules/              markdown and diagram rules
    data/                     runs; not in git
    state/                    the saved login, one cookie file; not in git
    recon/                    scratch space for portal captures and scripts; not in git

## 4. How a command flows through the code

Following `collect` once is the quickest way to learn the code.

1. `cli.py` `main` parses the arguments and loads `config/settings.toml` through `settings.py`.
2. `cli.py` `collect` loads the topology through `topology.py`, then opens the browser session
   and builds a `PortalClient` in `connect`.
3. `collect.py` `run_collect` asks the client for each pod and gives every rack a status.
4. The client (`portal/client.py`) builds the URL with `portal/protocol.py`, fetches it,
   validates the response, and parses it with `portal/parser.py`.
5. `summary.py` `summarise` turns the rack rows into pod, row and total lines.
6. `output.py` `write_run` writes the three files, rendering each row with the column
   definitions in `schema.py`.

`probe` follows the same shape: `cli.py` `probe`, then `probe.py` `run_probe`, which uses
`portal/selectors.py` to read the page and writes through `topology.py`.

## 5. The rules you will meet first

The full set is in `AGENTS.md`. The three that most often catch a new change:

- **Nothing probed goes in the source.** No row, pod, rack name or count in code, defaults,
  the settings file or doc examples. A test fails if a rack-shaped name appears in `src/`.
- **One home for each kind of knowledge.** A column name is written only in `schema.py`, a
  JSON field name only in `portal/parser.py`, a URL parameter only in `portal/protocol.py`.
  Tests enforce each of these.
- **Plan before code.** Anything beyond a small fix starts as a plan the user approves. See
  [Start a new phase](dev-start-a-phase.md).

## 6. Everyday commands

| To | Run |
|---|---|
| Run all offline tests | `uv run pytest` |
| Run one file | `uv run pytest tests/test_collect.py` |
| Run one test | `uv run pytest tests/test_collect.py::test_each_status` |
| See test names as they run | `uv run pytest -v` |
| Fix formatting | `uv run ruff format .` |
| Fix what lint can fix | `uv run ruff check . --fix` |
| Run the live checks | `uv run pytest evals` |
| Check a run on disk | `uv run python evals/run_checks.py <run directory>` |
| Check the documents | `uv run pytest tests/test_docs.py`; see [Test your change](dev-test.md) section 7 |
