# Lessons and guidance

What was learned while building version 1, and the standing guidance the user gave. Read this
before starting a new phase; most of it was learned the slow way.

## 1. What the existing projects already knew

The parent directory holds earlier work on the same portal. Reading it first settled most of
the technical questions before any request was made.

- **The data route was already proven.** `monitoring/scrape_power2.py` and the rewrite under
  `monitoring/rewrites/20260503-python-clean-b25c/` read a JSON view of the portal page through
  a logged-in Playwright browser. Nothing is scraped from the rendered page.
- **The login route was already proven.** CILogon single sign-on, no API key, a persistent
  browser profile plus a cookie file. The rewrite's login helper was used for the recon and its
  approach was ported.
- **They had only ever read one row and pod.** Nothing discovered which rows and pods exist.
  That gap is what the probe fills.
- **They recorded real operating problems:** values that do not change between polls, fetches
  that fail now and then, and a collector that once stopped polling for most of a day while
  still running. Version 1 is one-shot partly so that a stuck run cannot go unnoticed.
- **Conventions were there to follow:** the markdown rules, argparse command lines, MIT
  license, data kept out of git, and an `AGENTS.md` as the entry point.
- **A caution:** the sibling projects' command files were not written to be shared.
  Nothing from them was copied here. Do not copy command files from siblings without reading
  them.

## 2. What the portal taught

The full record is [`../portal-recon-20261213.md`](../portal-recon-20261213.md). The points
that changed the design:

- The page lists its rows and pods as radio inputs in plain HTML, the same on every page. One
  request reads both lists.
- The input names are the same words as the query parameters, so one pair of names serves both
  the URL builder and the selector reader.
- A pod's response is a fixed list of positions with `null` where there is no rack. Pods vary
  from full to a handful of racks, and some advertised pairs have none.
- An expired login comes back as status 200 with a login page. Checking the status code alone
  would treat it as success.
- Some racks are flagged as having no bus plugs, and many more report exactly 0 W without the
  flag. Zero is a real reading.
- The page's HTML also lists every rack position, but marks them all as empty until its script
  fills them in, so the HTML cannot say which racks exist.
- A request takes one to two and a half seconds. The page itself polls every ten seconds.

## 3. Standing guidance from the user

These came from the user's own words and apply to all future work here.

1. **Never hard-code what was probed.** What exists on the portal is written once, by the
   probe, into one file, and read by one loader.
2. **Write it like a professional engineer.** No duplicated logic, no repeated constants, a
   deliberate configuration design.
3. **Use what the source advertises; do not spray requests.** Read the page's own selectors
   and ask only for what they list.
4. **Record every plan** in `docs/plans/`, and plan before coding.
5. **Keep `AGENTS.md` current** for the agents that come next.
6. **Documents are for people as well as agents:** human-friendly, with how-to guides for using
   the tool and for developing it.
7. **Keep the evals and tests** that stop the code from regressing.

## 4. Lessons about the process

- **Ask what the page looks like.** The agent could not see the portal without a login and
  planned a fallback scan. One screenshot from the user showed the selectors and removed the
  need for it. When a system cannot be seen, ask the person who can see it before designing
  around the unknown.
- **Do a small recon before the design.** Seven paced requests answered five open questions
  and changed three parts of the design (empty positions, the no-bus-plugs flag, how an expired
  login looks). It cost ten minutes.
- **A login needs a person, at a known moment.** The first login window was closed before the
  login finished, because it appeared without enough warning. Say plainly, immediately before,
  that a window is about to open, what to do in it, and that it closes by itself.
- **Give the project its own session.** The recon used a new state directory, so the sibling
  projects' working sessions were never at risk.
- **Do not open one browser profile with two different browser versions.** The recon used the
  sibling rewrite's older Playwright; the program uses a newer one. After the program had used
  the profile, the older one was not used on it again.
- **The resolved Playwright may want a browser the machine does not have.** `uv sync` picked a
  newer Playwright than the cached Chromium. `uv run playwright install chromium` is part of
  installing.
- **Commit each milestone before starting the next.** Milestone 5 was written before milestone
  4 was committed, and separating them afterwards took extra care. Each commit was then checked
  on its own by stashing the rest and running the tests.
- **Verify with separate code.** One pod was fetched again and summed with a few independent
  lines, and compared rack by rack with what the program wrote. That check is now
  `evals/run_checks.py`.
- **Writing down the promises finds the untested ones.** Listing what must stay true, for the
  design document, showed three promises with no test. Each got one.
- **A wrapped shell command can behave differently.** In the agent's shell, `grep` over several
  files returned lines out of file order. The guides use `awk` where order matters.
- **Record departures where the plan is.** Plan 02 ends with a section listing where the build
  differs from it and why. An approved plan is not rewritten to match what was built.

- **Ignoring a file does not unpublish it.** The topology file had been committed once, so
  adding it to `.gitignore` would still have published it in an earlier commit. Before a repo
  goes public, check the history as well as the tip.
- **Decide what is public before committing what was probed.** Committing the topology was a
  reasonable default for a private repo and the wrong one for a public repo. Changing it later
  meant rewriting every commit.
- **A careful history can carry what should not be published.** The record of prompts, plans
  and lessons held local paths and a remark about another project. Read the history documents
  as closely as the code before publishing.
- **Publish in two steps.** The repo was created private, cloned fresh and checked, with the
  switch to public left as a separate step for the user to take. The fresh clone also showed
  what a new user gets: no topology file.
- **Scan commit messages as well as files.** The first scan of the history looked only at
  changed lines and missed a local path in a commit message. The check after the rewrite
  caught it, and the rewrite was run again with a rule for messages.
- **A placeholder in a shipped file needs a place for the real value.** Replacing the portal
  address with a placeholder was one line. Keeping the program, the evals and the capture
  tool working took a git-ignored local copy, one function that says which settings file is
  in use, and two rule tests. Ask where the real value will live before removing it.
- **"Save the session" saved the whole sign-in.** Saving every cookie in the browser, and
  keeping a browser profile, was the proven route copied from the earlier project. It also
  kept the institution's sign-on sessions, second-factor device tokens and the history of
  the login. When something is saved for later, ask what is in it, not only whether it works.
- **Find the minimum by trial, not by guess.** Six paced requests with chosen subsets of
  cookies showed that one cookie is enough, that the portal does not re-issue it, and that
  no profile is needed. The record is `docs/portal-recon-20261214-session-state.md`.
- **To test a login, first be logged out.** The first live test of the new login path proved
  little: the saved cookie was still valid, so the window opened on the portal and closed
  with no sign-in. The test that counted set the cookie aside first, with the old one kept
  to restore if the sign-in failed.
- **Check a login from outside the browser that made it.** The login browser holds every
  cookie from the sign-in, so a check made inside it says nothing about what was saved.
- **A forced push does not remove what was pushed before.** The hosting service went on
  serving the commits that were pushed away, and its activity log listed their ids. Making
  that repo public would have published them. The public repo is a new one that never
  received them. Rewrite before the first push, or start a fresh remote afterwards.
- **Look once more just before the step that cannot be undone.** The request was simply to
  make the repo public. Checking first what a visitor could reach is what found the above.
- **Keep a plan to its own repo.** A note in the draft plan about a different repository
  puzzled the user and was removed. Raise such things in conversation, not in the plan.

## 5. Lessons about the code

- **`argparse` exits with 2 on a usage error.** That clashed with "2 means login required".
  The parser class in `cli.py` overrides it.
- **A column-name rule cannot cover every column.** `row` and `pod` are also field names in
  the topology file, so the rule test covers only the multi-word column names.
- **Keep one clock per test.** A test that mixed a fixed clock for fetch times with the real
  clock for the run time produced a run whose racks were fetched before it started. The run
  checker caught it. Tests that drive the command line use real time throughout.
- **Status words and side words had to live below the schema.** The schema renders rows built
  from those types, so they are in `model.py`.
- **Timestamp formatting needed its own module.** Both the topology file and the outputs use
  it, and neither should depend on the other.

## 6. What is still unknown

- **How long a login lasts.** On 2026-12-13 a session made at about 14:14 UTC was still valid
  at 17:06 UTC. The earlier project saw about nine days with continuous polling but never
  measured it. Nothing is known about a session that is used rarely. On 2026-12-14 the saved
  session cookie was found to carry an expiry two weeks after the login; whether the portal
  ends a session sooner is still not known.
- **The portal's rate limits.** One paced pass every few minutes has caused no trouble. Nothing
  faster has been tried.
- **Whether the response differs without `alerts=true`.** The program asks for it because the
  page does.
- **How stale a reading can be.** The earlier project saw one side of a pod update about every
  minute and the other about every eight.
- **Behaviour on other machines.** Everything was run on one macOS machine.
