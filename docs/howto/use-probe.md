# How to record what the portal has

The program does not carry a built-in list of rows, pods or racks. The `probe` command reads
them from the portal and writes them to `config/topology.json`. `collect` then reads that file.

Run a probe:

- once after installing: a fresh copy of the repo has no topology file
- when `collect` reports racks that differ from the topology
- from time to time, to pick up racks added to pods that were empty

## 1. Before you start

You need a valid login. Check with `uv run rack-power-csv auth status`; see
[Log in](use-log-in.md).

## 2. See what would change, without changing anything

    uv run rack-power-csv probe --dry-run

It prints its progress, then the differences from the current topology file, then
`Dry run: nothing written.` If nothing differs it says so.

## 3. Run the probe

    uv run rack-power-csv probe

It takes about a minute and a half. You will see something like this, with your own rows, pods
and counts:

    The portal advertises 2 rows and 2 pods; checking 4 pairs.
      row 91 pod X: 2 racks
      row 91 pod Y: 0 racks
      row 92 pod X: 1 racks
      row 92 pod Y: 0 racks
    Changes:
      row 92 pod X: rack added: rack-9
    Wrote <repo>/config/topology.json

If nothing has changed since the last probe, the last lines are instead:

    No changes since the probe of 2026-12-13T14:35:30Z; <repo>/config/topology.json kept as is.

and the file is not touched.

## 4. Keep the result

The topology file describes the facility, so git ignores it and it is never committed. It
stays on the machine that ran the probe; another machine makes its own. Check that git is
leaving it alone:

    git status --short config/

This prints nothing for the topology file. A probe that writes the file prints what changed,
and each run's `run.json` records the generation time and checksum of the topology it used, so
a change at the facility can still be dated from the runs.

## 5. What the probe does and does not do

- It reads the ROW and POD selectors from the portal page, and asks for exactly the pairs they
  list. It never guesses at rows or pods.
- It makes one request for the page and one per pair, with a pause between them.
- It writes the file only if every pair was read. If any fails, the existing file is left
  exactly as it was.
- Pairs with no racks are recorded as empty, so the file shows they were checked.

## 6. If something goes wrong

| You see | Meaning | Do this |
|---|---|---|
| `Login required` and exit code 2 | The login has lapsed | [Log in](use-log-in.md), then rerun |
| `Could not read the portal after 3 attempt(s)` and exit code 3 | A request kept failing | Rerun later. The existing file is untouched |
| `the row selector was not found in the portal page; the page layout may have changed` | The portal page no longer has the selectors the program reads | This needs a code change. See [`dev-extend.md`](dev-extend.md) section 5 |
| `Ignoring the existing topology file: ...` | The file on disk was invalid and is being replaced | Nothing, unless you edited it by hand: do not |
