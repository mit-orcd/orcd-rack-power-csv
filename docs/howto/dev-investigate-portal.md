# How to investigate the portal

When you need to know what the portal really returns: before designing something that depends
on it, or when it seems to have changed. The aim is to replace assumptions with a small number
of recorded observations.

The first investigation, and what it found, is in
[`../portal-recon-20261213.md`](../portal-recon-20261213.md). Read it first; your question may
already be answered.

## 1. Ground rules

- **Be sparing.** A handful of requests, one at a time. Rate limits are unknown and the user
  has asked for restraint. The first investigation needed seven.
- **Ask only for what the portal advertises.** Rows and pods come from the page's own
  selectors or from the topology file. Do not try values to see what happens.
- **Keep raw captures out of git.** They go in `recon/captures/`, which is ignored. They
  contain real facility readings.
- **Record observations as observations.** With a date, and never as configuration.
- **Ask the person who can see it.** If the question is about what the page looks like or how
  it behaves in a browser, a screenshot from the user is faster than any script.

## 2. Before you start

You need a valid login:

    uv run rack-power-csv auth status

If it says a login is required, see [Log in](use-log-in.md). Nothing else can be using the
saved login while you work.

## 3. Capture the page

    uv run python tools/capture.py

This makes one request and saves the page's HTML:

    status 200, text/html; charset=utf-8
    final address <the portal address in your settings>
    44332 characters written to recon/captures/page.html

If the final address is somewhere else, the tool says the login has probably expired.

To see how the row and pod selectors are marked up:

    grep -n 'type="radio"' recon/captures/page.html

## 4. Capture one pod

Give a row and a pod that the topology file lists:

    uv run python tools/capture.py <row> <pod>

This saves the pod's JSON to `recon/captures/pod_<row>_<pod>.json`. To read it:

    python3 -m json.tool recon/captures/pod_<row>_<pod>.json | less

## 5. Summarise the shape of a response

To see every field, its type and how often it occurs, save this as `recon/shape.py`:

~~~
import collections
import json
import sys

counts = collections.Counter()


def walk(value, path=""):
    if isinstance(value, dict):
        for key, inner in value.items():
            walk(inner, f"{path}.{key}" if path else key)
    elif isinstance(value, list):
        for inner in value:
            walk(inner, path + "[]")
    else:
        counts[(path, type(value).__name__)] += 1


walk(json.load(open(sys.argv[1])))
for (path, kind), count in sorted(counts.items()):
    print(f"{count:5d}  {kind:8s} {path}")
~~~

Then run it on a capture:

    python3 recon/shape.py recon/captures/pod_<row>_<pod>.json

A field that occurs fewer times than there are racks is optional. A field with more than one
type, or a type of `NoneType`, deserves a closer look.

## 6. Compare with what the program expects

| Question | Where the program's expectation is written |
|---|---|
| How are the row and pod lists found in the page? | `src/rack_power_csv/portal/selectors.py` |
| What are the query parameters? | `src/rack_power_csv/portal/protocol.py` |
| Which JSON fields are read, and how is the side decided? | `src/rack_power_csv/portal/parser.py` |
| What counts as an expired login or a bad response? | `src/rack_power_csv/portal/client.py`, `_validate` |

The live evals ask the same question automatically:

    uv run pytest evals

## 7. Record what you found

Write `docs/portal-recon-<YYYYMMDD>.md`, modelled on the first one:

1. How the investigation was done, and a table of the requests made.
2. The questions you set out to answer, each with its answer and the evidence.
3. Anything else noticed.
4. What it means for the program.
5. What is still unverified, said plainly.

State at the top that the values are observations on that date and not configuration. Then
link it from `AGENTS.md` and the README's document table, and add anything of lasting value to
[`../history/lessons.md`](../history/lessons.md).

## 8. Things the tool cannot tell you

- **What the page looks like once its script has run.** The tool saves the HTML the server
  sent. The page's script fills in the readings afterwards. For the rendered page, look in a
  browser or ask the user.
- **What the page's script does.** It is a separate file, named in the page's HTML. The first
  investigation read it once and recorded what it does in the recon record, section 3.
- **Anything about timing or limits** beyond the single request it makes.
