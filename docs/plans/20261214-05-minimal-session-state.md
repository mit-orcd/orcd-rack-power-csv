# Plan 05: the saved login holds only what the portal needs

- **Written:** 2026-12-14
- **Status:** approved 2026-12-14; implemented 2026-12-14. See section 6
- **Builds on:** [plan 04](20261214-04-publish-to-github.md), which moved the saved login
  into the repo directory

## 1. Context

You asked for a plan to check that the session state holds no extraneous information: only
what is strictly needed to reach the portal. The saved login now sits inside the repo
directory, in the git-ignored `state/`, so what it holds matters more than it did.

The check was read-only, so it was done while planning. **The state holds far more than it
needs.** No cookie value was printed.

| Where | What is there | Needed |
|---|---|---|
| `state/cookies.json` | 28 cookies: 2 for the portal (`sessionid`, `csrftoken`), 26 for CILogon, MIT Okta, the MIT identity provider, Duo and Google | At most 2 |
| `state/browser/` | A whole Chromium profile, 22 MB in 317 files: a second copy of the cookies, the browsing history of the login (25 URLs, 21 with query strings), page and script caches, local and session storage, session-restore files | Probably none |

The Duo and Okta entries include trusted-browser and device tokens that last up to a year.

**Cause,** in `src/rack_power_csv/portal/session.py`: `login()` writes
`self._context.cookies()`, which is every cookie in the browser whatever its site, and
`__enter__` runs the browser on a persistent profile under the state directory.

**Your choice:** keep only the cookies a test proves are needed, named in
`portal/protocol.py`, not every cookie the portal sets.

**Intended outcome:** `state/` holds one file, `cookies.json`, holding only the proven-needed
portal cookies; a check that anyone can rerun; tests that keep it so.

## 2. Consequences to accept

- **Every `auth login` will need the full sign-in and the Duo prompt.** Nothing from MIT, Duo
  or CILogon is remembered between logins. Whether the old state ever shortened a login is
  not known.
- **A login lasts as long as the portal's own session cookie,** about two weeks on the
  evidence of its expiry date.
- **If the portal renames its session cookie,** `auth login` stops with a clear message until
  the name in `portal/protocol.py` is updated.

## 3. Steps

Work is on a branch `minimal-session-state`. Each commit passes the three gates and ends with
the trailer `Helped by Claude`.

### Step 1: record the plan

Add this plan to `docs/plans/`, list it in the index, commit.

### Step 2: find out what is needed (live, about 6 paced requests)

Needs your current login, which is still valid; nothing opens a window. A scratch script in
the git-ignored `recon/` builds its URLs with `portal/protocol.py` and, for each trial, starts
a fresh browser context with no profile, adds a subset of the saved cookies, and asks for the
portal page and for one pod's JSON.

| Trial | Cookies given | Expected |
|---|---|---|
| 1 | Both portal cookies, nothing else | Both requests succeed |
| 2 | `sessionid` only | Both succeed, if `csrftoken` is not needed for reading |
| 3 | `csrftoken` only | Sent to the login page, confirming `sessionid` is the credential |

It also notes whether a normal response re-issues the session cookie. Findings go in a new
dated record, `docs/portal-recon-20261214-session-state.md`: cookie names and outcomes, never
values. The trials decide the list in step 3; nothing is assumed.

### Step 3: keep only what was proven needed

- **`portal/protocol.py`** gains the names of the needed session cookies and one predicate,
  "is this cookie one the portal needs": right name, and a domain that matches the host of
  `portal.base_url`. It is the one home of those names, beside the URL and parameter names.
- **`portal/session.py`:**
  - no persistent profile: a plain browser launch and a fresh context each time, so nothing
    is written under `state/` but the cookie file
  - `login()` saves only the cookies the predicate accepts, and fails with a clear message if
    a needed one is absent
  - loading applies the same predicate, so an old or hand-edited file cannot bring anything
    else into the browser
  - the existing owner-only permission check and `files.atomic_write_text` are kept
  - only if step 2 shows the portal re-issues its session cookie: the refreshed cookie is
    saved when the session closes
- **`cli.py`:** after `auth login`, the check that the login works is made from a second,
  fresh session that has only the saved file. Today it runs inside the login browser, which
  still holds every identity-provider cookie and so proves nothing about what was saved.
- **`tools/capture.py`** opens its session the same way as the command line.
- **Tests:** the predicate in `tests/test_portal_pure.py` (other sites, other names, parent
  and look-alike domains); saving and loading with a mixed set of invented cookies; the new
  login check in `tests/test_cli.py`.

### Step 4: a check that can be rerun

Following the pattern of `evals/run_checks.py`, which states the output contract
independently of the program:

- **`evals/state_checks.py`:** states what a saved login may hold and checks a state
  directory against it. It prints `OK` or a list of problems, by name and site only.

      uv run python evals/state_checks.py

  It fails on: any file or directory other than `cookies.json`; a cookie for another site; a
  portal cookie that is not on the needed list; a field a cookie does not need; permissions
  that let other users read.
- **`tests/test_state_checks.py`:** it passes a minimal invented state and catches each kind
  of excess.
- **`evals/test_live_portal.py`:** one more eval applies the check to the real state. It
  makes no request.

### Step 5: clean up the state on this machine, and prove it live

1. Show you the contents of `state/browser/` once more, then delete it.
2. Rewrite `state/cookies.json` through the new code so that it holds only the needed cookies.
   The other 26 are discarded, not kept anywhere.
3. `uv run rack-power-csv auth status`, `uv run python evals/state_checks.py`, then
   `uv run pytest evals`.
4. Run two `auth status` commands at once. With no shared profile the "one command at a time"
   limit should be gone; the documents are changed only if this is seen to work.
5. Ask you to run `uv run rack-power-csv auth login` once, saying first that a window will
   open and that it will ask for the full sign-in. This proves the new login path, which no
   offline test can. Then the state check again.

### Step 6: documents, history, push

- `AGENTS.md` (at its 120-line limit, so edits in place), `docs/howto/use-log-in.md`,
  `docs/howto/use-troubleshoot.md`, `docs/reference.md`, `docs/design.md`, `docs/testing.md`,
  `docs/howto/dev-test.md`, `docs/roadmap.md` (the session-expiry item).
- `docs/history/`: this request and your answer word for word; decisions; lessons; timeline.
- This plan's outcome section; index updated.
- Fast-forward `main` and push it to the private repo.

## 4. Verification

- The three gates pass; the live evals pass, including the new state eval.
- `ls -A state/` shows `cookies.json` and nothing else, mode 600 inside a mode 700 directory.
- `uv run python evals/state_checks.py` prints `OK`; on a copy of the old state it lists the
  26 other-site cookies and the `browser/` directory.
- The saved file lists only the cookie names step 2 proved necessary, for the portal's host.
- `probe --dry-run` and `collect` work from the cleaned state.
- After your `auth login`, the state check still prints `OK`.
- Nothing under `state/` is tracked: `git status --short` is clean.

## 5. Critical files

`src/rack_power_csv/portal/session.py`, `src/rack_power_csv/portal/protocol.py`,
`src/rack_power_csv/cli.py`, `tools/capture.py`, `evals/state_checks.py` (new),
`evals/test_live_portal.py`, `tests/test_state_checks.py` (new), `tests/test_portal_pure.py`,
`tests/test_cli.py`, `docs/portal-recon-20261214-session-state.md` (new), and the documents
in step 6. Reused: `files.atomic_write_text`, `protocol.is_portal_page`,
`cli.default_settings_file`, the builders in `tests/builders.py`.

## 6. Outcome and departures

Added after the work was done. Sections 1 to 5 are left as approved.

All six steps were carried out. The saved login on this machine is one file of 195 bytes
holding one cookie, and the program can no longer save anything else.

**What the trial found** (step 2; the record is
[`docs/portal-recon-20261214-session-state.md`](../portal-recon-20261214-session-state.md)):

- The portal's `sessionid` alone is enough for the page and for a pod's data.
- `csrftoken` is not needed for reading, and nothing from any other site is needed.
- The portal does not re-issue its session cookie, so nothing is written back after a run. The
  conditional item in step 3 was therefore not built.

**What was checked, and passed:**

- The three gates: 307 tests, of which 47 on the program are new.
- The state checker on the state as it was found: 28 problems, being the 26 other-site
  cookies, `csrftoken`, and the browser profile of 317 files. After the cleanup: `OK`.
- From the cleaned state: `auth status`, a dry-run probe reporting no changes, and the live
  evals, 4 in 107 seconds.
- Two `auth status` commands at once both succeeded, so the documents no longer say that only
  one command can use the login at a time.
- A real sign-in by you, with the saved cookie set aside first: one new cookie saved, expiring
  14.0 days later; the state check passed; `auth status` from a fresh browser was valid.

**Departures from the plan:**

- **The cookie's domain must equal the portal's host.** The plan said "matches". A cookie set
  for a parent domain is refused, which is the stricter reading and avoids any question of how
  far up a parent may be.
- **A missing session cookie after a login is reported as a portal failure,** exit code 3, not
  as a usage error. It means the portal has changed.
- **`BrowserSession` is given the portal address,** so that saving and loading apply the same
  rule. `tools/capture.py` now opens its session through the command line's `connect`.
- **The live login test took two attempts.** The first proved little, because the saved login
  was still valid and the window closed with no sign-in. The second set the cookie aside.
- **A rule test was added** that the session cookie's name is written only in
  `portal/protocol.py`. The state checker states the name again on purpose, as the run checker
  states the column names.

**What you gave up,** as section 2 said: every `auth login` is now a full sign-in.

**Still not known:** whether the portal ends a session before the cookie's two weeks are up.
