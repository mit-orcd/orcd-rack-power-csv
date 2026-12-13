# How-to guides

Step-by-step guides. Each one covers a single task: what you need first, what to type, what
you should see, and what to do if you see something else.

For the facts behind the steps (every column, setting and exit code) see
[`../reference.md`](../reference.md). For how the program works see [`../design.md`](../design.md).

## 1. Using the tool

Read these in order the first time.

| Guide | When you need it |
|---|---|
| [Install](use-install.md) | Setting up on a new machine |
| [Log in](use-log-in.md) | The first time, and whenever a command says a login is required |
| [Record what the portal has](use-probe.md) | After installing, and whenever racks, rows or pods change |
| [Take a reading](use-collect.md) | Every time you want a point in the time series |
| [Work with the results](use-time-series.md) | Looking at one run, or joining many into a series |
| [Fix a problem](use-troubleshoot.md) | A command did something unexpected |

## 2. Developing the tool

| Guide | When you need it |
|---|---|
| [Set up and find your way around](dev-setup.md) | Before your first change |
| [Start a new phase of work](dev-start-a-phase.md) | Beginning anything bigger than a typo |
| [Extend the program](dev-extend.md) | Adding a setting, a column, a command or an output file, or responding to a change in the portal |
| [Test your change](dev-test.md) | Writing tests, running the evals, checking a run |
| [Investigate the portal](dev-investigate-portal.md) | You need to know what the portal really returns |

Agents working in this repo should read [`../../AGENTS.md`](../../AGENTS.md) first; it holds
the binding rules and points here.

## 3. Conventions in these guides

- Commands are run from the repo root unless a guide says otherwise.
- Rows, pods and rack names in examples are invented. Yours will differ.
- Every command shown has been run. If one no longer works, that is a bug in the guide: fix
  it in the same change that altered the behaviour.
