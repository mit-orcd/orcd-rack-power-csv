# How to test your change

How to write tests that need no portal, how to run the checks that do, and how to check the
documents. What each existing test protects is in [`../testing.md`](../testing.md).

## 1. Run what exists

    uv run pytest
    uv run ruff check .
    uv run ruff format --check .

These three are the gates. Run them before every commit. To fix formatting rather than just
report it, run `uv run ruff format .`

## 2. How the tests manage without a portal

The portal client is given a function that fetches a URL. In tests that function is a
`FakePortal`, which serves prepared answers and records what was asked. Nothing touches the
network.

**Fixtures**, from `tests/conftest.py`. Name one as a test argument to get it:

| Fixture | What you get |
|---|---|
| `settings` | A valid `Settings`, loaded from a settings file written into a temporary directory |
| `portal` | A `FakePortal` at the settings' portal address |
| `client` | A `PortalClient` wired to `portal`, with a fixed clock and no real sleeping |
| `sleeps` | The list of pauses the client asked for, so pacing can be asserted |
| `fixed_time` | The fixed moment the `client` fixture's clock returns |
| `run_cli` | A function that runs the real command line against `portal` and returns the exit code, standard output and standard error |
| `write_settings`, `settings_tables` | For tests that need to vary the settings file |

**Builders**, from `tests/builders.py`. Import what you need:

| Builder | What it makes |
|---|---|
| `rack_entry(name, ...)` | One rack as the portal's JSON has it; by default 100 W on bus A and 50 W on bus B |
| `pod_payload(...)` | A pod response from rack entries; pass `None` for an empty position |
| `page_html(rows, pods)` | A portal page with those row and pod selectors |
| `make_topology(rows, pods, racks)` | A `Topology` object |
| `portal.serve_page(...)`, `portal.serve_pod(pod, ...)` | Tell the fake portal what to answer |
| `portal.serve_site(rows, pods, racks)` | Serve the page and every pair in one call |

## 3. Write a test for a piece of logic

Ask the client for something and assert on what comes back:

~~~
from builders import pod_payload, rack_entry

from rack_power_csv.model import PodKey


def test_a_rack_with_one_bus_unreadable_has_no_total(client, portal):
    pod = PodKey("91", "X")
    portal.serve_pod(pod, pod_payload(rack_entry("rack-1", a=None)))

    (reading,) = client.fetch_pod(pod).value

    assert reading.power_w is None
~~~

Logic functions such as `run_probe` and `run_collect` take the `client` fixture directly; see
`tests/test_probe.py` and `tests/test_collect.py` for the pattern.

## 4. Write a test for a command

Use `run_cli`. It exercises argument parsing, wiring, exit codes and output together:

~~~
from builders import make_topology

from rack_power_csv.cli import ExitCode
from rack_power_csv.model import PodKey
from rack_power_csv.topology import save_topology

RACKS = {PodKey("91", "X"): ["rack-1"]}


def test_collect_reports_the_total(run_cli, portal, settings):
    topology = make_topology(["91"], ["X"], RACKS, base_url=settings.portal.base_url)
    save_topology(topology, settings.paths.topology_file)
    portal.serve_site(["91"], ["X"], RACKS)

    code, out, err = run_cli("collect")

    assert code == ExitCode.OK
    assert "Total: 0.150 kW from 1 of 1 racks" in out
~~~

Runs written by `run_cli("collect")` land under `settings.paths.output_root`, in the temporary
directory.

## 5. Make the portal misbehave

Each outcome you give `serve_page` or `serve_pod` is used once, in order; the last one repeats.

| To simulate | Serve |
|---|---|
| A network failure | `ConnectionError("down")` or `TimeoutError("slow")` |
| An expired login | `portal.login_detour()` |
| A server error | `portal.response(portal.url_for(pod), "text/html", "oops", status=503)` |
| A page where data was expected | `portal.response(portal.url_for(pod), "text/html", "<html></html>")` |
| An error reported by the portal | `{"error": "something", "cabinet": []}` |
| A failure followed by success | Two outcomes: `ConnectionError("down"), pod_payload(...)` |
| A pod with no racks | `pod_payload(None, None)` |
| A rack the topology does not know | An extra `rack_entry("rack-new")` in the payload |

For example:

~~~
def test_a_pod_that_fails_once_is_retried(client, portal):
    pod = PodKey("91", "X")
    portal.serve_pod(pod, ConnectionError("down"), pod_payload(rack_entry("rack-1")))

    assert client.fetch_pod(pod).attempts == 2
~~~

To see what was requested, look at `portal.requests`, or `portal.pod_requests()` to leave out
the page.

## 6. Rules for tests

- **Invent every value.** Rows such as `91`, pods such as `X`, racks such as `rack-1`. Never a
  real one.
- **No network, no browser, no login.** If a test needs the real portal it is an eval, and
  belongs in `evals/`.
- **One clock per test.** Either the fixed clock throughout, or real time throughout. A run
  that mixes them has racks fetched before it started, and the run checker will say so.
- **Name the behaviour.** A test name should read as a statement that is true of the program.
- **Test the contract, not the wiring.** Prefer asserting on files, exit codes and messages
  over asserting on which internal function was called.
- **When you add a home for some knowledge, add a rule test** in `tests/test_rules.py`.

## 7. Check the documents

The documents are tested by `tests/test_docs.py`, as part of `uv run pytest`. It fails when:

- a fence uses backticks, or carries a language hint other than `mermaid`
- a horizontal rule is used
- a line inside a fence starts with `#`, a fence is left open, or two fences have no prose
  between them
- a relative link points at nothing
- a plan is missing from the index
- a document cites a test that does not exist
- a real rack name appears in a guide, the reference, the design or the README
- `AGENTS.md` grows past its limit

The rules behind these are in `agent-rules/RULES_FOR_MDR_MARKDOWN.md`. Two things the tests
cannot check, so check them yourself: that every command shown in a guide has been run, and
that what a document says is still true.

## 8. Run the live checks

After a change to how the portal is read or how a run is written, and before calling a phase
finished:

    uv run rack-power-csv auth status
    uv run pytest evals

They take about a minute and a half and write only to a temporary directory. How to read a
failure is in [`../testing.md`](../testing.md) section 6.

To add a live check, add a test function to `evals/test_live_portal.py`. Keep the number of
requests small, and make the failure message say whether the cause is the login, the facility
or the code.

## 9. Check a run

    uv run python evals/run_checks.py <run directory>

It prints `OK` or lists the problems. Use it on a run you have just made by hand after a
change. If you add a column or a file, extend the checker in the same change: it states the
output contract independently of the program, which is the point of it.

The saved login has a checker of the same kind:

    uv run python evals/state_checks.py

It prints `OK` if the state directory holds only the portal's session cookie, and otherwise
lists what should not be there. Run it after any change to `portal/session.py`, and after a
login. If the portal comes to need another cookie, change `portal/protocol.py` and this
checker in the same change, with a trial like the one in the session recon record.

## 10. Check that a missing login is handled

This confirms that with no session the commands stop cleanly and write nothing. It makes one
request.

    T=$(mktemp -d)
    sed -e "s|^state_dir = .*|state_dir = \"$T/state\"|" \
        -e "s|^topology_file = .*|topology_file = \"$PWD/config/topology.json\"|" \
        -e "s|^output_root = .*|output_root = \"$T/data\"|" \
        "$RACK_POWER_CSV_SETTINGS" > "$T/settings.toml"
    uv run rack-power-csv --settings "$T/settings.toml" collect; echo "exit code: $?"
    ls "$T/data"
    rm -rf "$T"

Expect `Login required`, exit code 2, and `ls` reporting that the directory does not exist.
