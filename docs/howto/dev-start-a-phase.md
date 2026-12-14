# How to start a new phase of work

Every piece of work beyond a small fix follows the same path here: a recorded plan, the user's
approval, milestones that each pass the gates, a live check, and a written outcome. This guide
walks that path. It is what was done for version 1, and it worked.

## 1. Before you write anything

**1. Read the current state.**

- [`AGENTS.md`](../../AGENTS.md) for the rules.
- [`../roadmap.md`](../roadmap.md) for what is already known about the candidate phases.
- [`../history/lessons.md`](../history/lessons.md), especially "What is still unknown".
- [`../plans/README.md`](../plans/README.md) for the status of earlier plans.

**2. Confirm you are starting clean.**

    git status
    uv run pytest
    uv run ruff check .
    uv run ruff format --check .

**3. Start a branch.** Work is not done on `main`.

    git checkout -b <short-name-for-the-phase>

**4. Ask the user what only they can answer.** Keep it to the few questions whose answers
change the design. If the work depends on how something looks or behaves that you cannot see,
ask them to show you. One screenshot removed a whole fallback design from version 1.

## 2. Find out the facts

If the phase depends on portal behaviour that is not already recorded, look before you design:
[Investigate the portal](dev-investigate-portal.md). Write what you find in a dated record
beside the existing one. Do this before the plan, or as the plan's first step if the user must
approve the requests first.

## 3. Write the plan

Create `docs/plans/<YYYYMMDD>-<NN>-<slug>.md`, where `NN` is the next unused number in the
index. Plans 01 to 03 are models. A plan that has served well contains:

1. **Goal and scope**: what will exist afterwards, and what is deliberately left out.
2. **What it rests on**: the evidence, with links to the recon record or earlier plans.
3. **Design**: where each new piece of knowledge will live, and how the configuration rules
   are kept. If a new setting, column or file is involved, say so here.
4. **Commands and outputs**, if they change, with invented values in every example.
5. **Tests**: what will be tested offline, and what will be checked live.
6. **Milestones**: each one a commit that passes the gates.
7. **Verification**: how you will know the whole phase works.
8. **Decisions to confirm**: the choices you made that the user might want to change, each
   with your recommendation.

Then add a line for it to the index in `docs/plans/README.md` with status `proposed`, and
commit the plan.

## 4. Get approval

Give the plan to the user and stop. Do not start building. When they approve, change the
status to `approved` in both the plan and the index. If they change something, change the plan
before you start; after approval a plan is not rewritten.

## 5. Build in milestones

For each milestone:

1. Write the code and its tests together.
2. Run the three gates.
3. Commit, **before starting the next milestone**. Separating two milestones after the fact is
   slow and error-prone.

Order the milestones as version 1 did: configuration and schema first, then logic that needs
no network, then anything involving the session, then each command with its live check.

Commit messages: an imperative, capitalised subject with no full stop; a body saying what
changed and what was checked.

## 6. Check it live

    uv run pytest evals

Plus any of the by-hand checks in [`../testing.md`](../testing.md) section 7 that apply. If
the phase adds behaviour that the evals do not cover, add an eval.

If a login is needed, ask the user at that moment, say that a browser window is about to open,
and say that it closes by itself.

## 7. Close the phase

All in one commit:

1. **The plan**: set its status to `implemented` and add a final section recording what was
   built, where it departed from the plan and why, and what was learned. Leave the approved
   sections as they were.
2. **The index**: update the status.
3. **The living documents**, wherever the change touches them:
   `AGENTS.md`, `README.md`, `docs/design.md`, `docs/reference.md`, `docs/testing.md`,
   `docs/roadmap.md`, and the how-to guides. Run every command you add to a guide.
4. **The history**:
   - the user's prompts, word for word, into `docs/history/prompts.md`
   - new decisions into `docs/history/decisions.md`
   - lessons and new unknowns into `docs/history/lessons.md`
   - a row in the timeline in `docs/history/README.md`
5. **The checks**: the gates, which include the document checks described in
   [Test your change](dev-test.md) section 7, and the evals.

## 8. Hand over

Tell the user what was built, what was checked and how, what departed from the plan, and what
is still unknown. Nothing is pushed to the public remote unless the user asks, and merging
into `main` is the user's decision.

## 9. A checklist

    [ ] Clean start: gates pass, new branch
    [ ] Questions asked; facts found and recorded
    [ ] Plan written, indexed as proposed, committed
    [ ] Plan approved by the user; status updated
    [ ] Each milestone: code, tests, gates, commit
    [ ] Live evals pass
    [ ] Plan outcome written; index updated
    [ ] AGENTS, README, design, reference, testing, roadmap, how-tos updated
    [ ] History updated: prompts, decisions, lessons, timeline
    [ ] Gates pass, including the document checks
    [ ] Summary given to the user
