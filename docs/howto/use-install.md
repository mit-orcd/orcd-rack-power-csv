# How to install

Set the program up on a machine so that its commands run.

## 1. What you need

- [uv](https://docs.astral.sh/uv/), which manages Python and the dependencies
- An account that can log in to `https://portal.mghpcc.org/` through CILogon
- About 600 MB of disk for the browser that holds the login

You do not need to install Python yourself; uv fetches a suitable one.

## 2. Steps

**1. Go to the repo root:**

    cd make_realtime_rack_summary_csv

**2. Install the dependencies:**

    uv sync

This creates `.venv/` in the repo.

**3. Install the browser:**

    uv run playwright install chromium

This downloads a Chromium build into your user cache. The program uses it to hold your portal
login. It is needed even if you already have Chrome, and may be needed again after
`uv sync` picks up a newer Playwright.

**4. Check that the command runs:**

    uv run rack-power-csv --version

You should see the program name and a version number.

## 3. What next

1. [Log in](use-log-in.md).
2. [Record what the portal has](use-probe.md). The repo already contains a topology file from
   the last probe, so this step can wait if you only want a quick reading.
3. [Take a reading](use-collect.md).

## 4. If something goes wrong

| You see | Do this |
|---|---|
| `uv: command not found` | Install uv, then start again |
| `could not start the browser: ... Executable doesn't exist` | Run step 3 |
| Anything else | See [Fix a problem](use-troubleshoot.md) |
