# Evals

Checks that judge the program from the outside. They are separate from the offline tests in
`tests/`, which never need a login.

| File | What it is | How to run |
|---|---|---|
| `run_checks.py` | Checks one run directory against the documented output contract, with its own statement of that contract | `uv run python evals/run_checks.py <run directory>` |
| `state_checks.py` | Checks that the saved login holds only what the portal needs, with its own statement of what that is | `uv run python evals/state_checks.py` |
| `test_live_portal.py` | Four checks against the live portal and the saved login. Needs a valid login, and a settings file that names the portal, chosen with `RACK_POWER_CSV_SETTINGS` | `uv run pytest evals` |

Neither is run by `uv run pytest`. What they check, when to run them and how to read a
failure are in [`../docs/testing.md`](../docs/testing.md), sections 5 and 6.
