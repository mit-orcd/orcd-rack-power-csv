# Plan 04: publish the repo as mit-orcd/orcd-rack-power-csv

- **Written:** 2026-12-14
- **Status:** approved 2026-12-14
- **Builds on:** [plan 03](20261213-03-docs-history-and-evals.md), which left the repo with no
  remote and its branches unmerged

## 1. Context

The repo has no remote. You asked for a plan to publish it as a public repo under
`https://github.com/mit-orcd`, with a sensible name and an MIT license, after a careful check
that no secret leaks and that anything that is not generic code is git-ignored.

**Name: `orcd-rack-power-csv`,** chosen by you. It follows the `orcd-` prefix most repos in
the org use. The name is free in the org. Only the repo is named this: the distribution in
`pyproject.toml`, the Python package and the command stay `rack-power-csv`, so no code, test
or guide command changes. The local directory is not renamed.

**License: MIT, already in place.** `LICENSE` names `mit-orcd` as the copyright holder, the
same as the sibling repos, and `pyproject.toml` declares `license = "MIT"`. Nothing to change.

## 2. What the audit found

Every tracked file and every commit on all three branches was read or scanned.

| Finding | Where | Action |
|---|---|---|
| No token, key, cookie or password | All tracked files, all 10 commits | None |
| `data/`, `recon/` and session state never committed | History | None; already ignored |
| `uv.lock` points only at PyPI | `uv.lock` | None |
| Real facility layout: every row, pod and rack name | `config/topology.json`, tracked since milestone 4 of plan 02 | Ignore, untrack, remove from history (your answer 1) |
| Four pod power totals | `docs/portal-recon-20261213.md`, last bullet of section 3 | Remove from the tip and from history (your answer 2) |
| Local home-directory paths | `docs/history/prompts.md` and plan 01 | Rewrite the home-directory prefix of the projects directory to `~/projects/` |
| A caution that described the contents of sibling command files | `docs/history/lessons.md` section 1, last bullet | Reword to a general caution |
| The program's own cookie file name is not ignored | `.gitignore` lists the siblings' names, not `cookies.json` | Add it |
| Commit author address | All 10 commits | Keep; the public sibling repos already use it |

Row, pod and rack counts in the recon record, plans and history stay, as you chose.

## 3. Steps

Each commit passes the three gates and ends with the trailer `Helped by Claude`.

### Step 1: branch and record the plan

- `git switch -c publish-to-github` from `docs-and-evals`.
- Add this plan to `docs/plans/`, status approved, and list it in the index. The plan text
  must not quote the strings scrubbed in step 4.
- Commit.

### Step 2: stop tracking what is not generic, and update the documents

- **`.gitignore`:** add `config/topology.json`, `cookies.json`, `.env`, `.env.*`, `*.pem`,
  `*.key`, `*.har`, `dist/`, `build/`, `*.egg-info/`, `.claude/settings.local.json`.
- **`git rm --cached config/topology.json`.** The file stays on disk and keeps working.
- **`tests/test_rules.py`:** add a rule test that `.gitignore` lists `config/topology.json`.
- **`evals/test_live_portal.py`:** the `topology` fixture catches `TopologyNotFound` and exits
  with "run: uv run rack-power-csv probe", since a fresh clone now has no topology.
- **`pyproject.toml`:** add `[project.urls]` with the repository address.
- **`README.md`:** title becomes `orcd-rack-power-csv`, with a line saying the command it
  provides is `rack-power-csv`; quick start begins with the clone command; say the topology
  file is local and made by `probe`.
- **`AGENTS.md`:** it is at 119 of 120 lines, so edit in place: state line, the Topology rule
  ("never committed"), `Last updated`.
- **Documents that say the topology is committed:** `docs/reference.md` section 3,
  `docs/howto/use-probe.md`, `use-collect.md`, `use-install.md`, `use-troubleshoot.md` (replace
  the `git checkout` advice with "run a probe"), `docs/testing.md` (the eval failure row, and a
  row for the new rule test), `docs/roadmap.md` section 7 (the remote and probe-schedule items).
- **`docs/history/`:** add this request and your two answers word for word to `prompts.md`;
  add decisions to `decisions.md` (the topology is not committed, replacing D-12, which stays
  in place; the repo name; history rewritten; power totals removed); a timeline row; lessons.
- Run every command changed in a guide. Commit.
- Fast-forward `main` to this commit. History is linear, so nothing is merged by hand.

### Step 3: back up

    git bundle create .git/pre-publication.bundle --all

The bundle holds the original history, stays inside `.git`, and is never pushed.

### Step 4: rewrite history in a scratch clone

Done in a fresh clone under a `mktemp -d` directory, not in place, so the ignored `data/` and
`recon/` directories in the working repo cannot be disturbed.

    git clone --no-local --single-branch --branch main . "$T/rewrite"
    cd "$T/rewrite"
    uvx git-filter-repo --invert-paths --path config/topology.json --replace-text "$T/rules.txt"

`rules.txt` has three rules, applied to every commit including the tip:

1. The home-directory prefix of the projects directory becomes `~/projects/`.
2. The lessons caution about sibling command files becomes a general caution to read them
   before copying from them.
3. A regex deletes the two-line power-totals bullet from the recon record.

Nothing else is changed. Authors, dates and messages are kept.

Then bring the result back and retire the old refs:

    git fetch "$T/rewrite" main:main-rewritten
    git switch main-rewritten && git branch -M main
    git branch -D v1-probe-and-collect docs-and-evals publish-to-github
    git reflog expire --expire=now --all && git gc --prune=now

### Step 5: closing commit

On a new `publish-to-github` branch from the rewritten `main`: update the commit hashes cited
in `docs/history/` using the old-to-new map that `git-filter-repo` writes, write this plan's
outcome section, mark it implemented. Commit, then fast-forward `main`.

### Step 6: create the repo private, push, inspect

    gh repo create mit-orcd/orcd-rack-power-csv --private --disable-wiki --description "<one line>"
    git remote add origin https://github.com/mit-orcd/orcd-rack-power-csv.git
    git push -u origin main

Only `main` is pushed. Then run the checks in section 4 against a fresh clone from GitHub.

### Step 7: make it public, after you confirm

I stop and show you the file list and the check results. On your go-ahead:

    gh repo edit mit-orcd/orcd-rack-power-csv --visibility public --accept-visibility-change-consequences

Then turn on secret scanning and push protection for the repo, and add topics.

## 4. Verification

Before the push, in the rewritten repo:

- `uv run pytest`, `uv run ruff check .`, `uv run ruff format --check .` pass.
- `git log --all --name-only --format=` lists no `topology.json`.
- `git log --all -p` has no match for the home-directory prefix, the old lessons caution, or
  the power totals.
- The credential scans from the audit are repeated over `git log --all -p` and are empty.
- `git log --format='%h %an %s'` shows the same 10 messages and authors, plus the new commits.
- `config/topology.json`, `data/` and `recon/` are still on disk and `git status` is clean.
- `uv run rack-power-csv auth status`, then `uv run pytest evals`. If the login has expired I
  will ask you to log in, and say so before the window opens.

After the push, in a fresh clone from GitHub into a temporary directory:

- `git ls-files` matches the expected list and has no `config/topology.json`.
- `uv sync && uv run pytest` passes with no topology file present.
- The same history greps are empty.
- `gh repo view mit-orcd/orcd-rack-power-csv --json visibility,licenseInfo` shows MIT, and
  PRIVATE until step 7, PUBLIC after it.

## 5. Critical files

`.gitignore`, `config/topology.json` (untracked, kept on disk), `README.md`, `AGENTS.md`,
`pyproject.toml`, `tests/test_rules.py`, `evals/test_live_portal.py`, `docs/reference.md`,
`docs/testing.md`, `docs/roadmap.md`, `docs/howto/use-*.md`, `docs/history/*.md`,
`docs/plans/README.md`, `docs/portal-recon-20261213.md`.
