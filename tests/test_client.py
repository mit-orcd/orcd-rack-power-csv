from __future__ import annotations

import pytest
from builders import page_html, pod_payload, rack_entry

from rack_power_csv.model import PodKey
from rack_power_csv.portal.errors import LoginRequired, MalformedResponse, TransientError

POD = PodKey("91", "X")
OTHER = PodKey("91", "Y")
GOOD = pod_payload(rack_entry("rack-1"), None, rack_entry("rack-3"))

# From tests/conftest.py VALID_SETTINGS: pause 0.5 s, backoff 2 s, three attempts.
PAUSE, BACKOFF, ATTEMPTS = 0.5, 2.0, 3


def test_fetch_pod_returns_readings_and_how_they_were_obtained(client, portal, fixed_time):
    portal.serve_pod(POD, GOOD)

    fetched = client.fetch_pod(POD)

    assert [r.rack for r in fetched.value] == ["rack-1", "rack-3"]
    assert fetched.received_at == fixed_time
    assert fetched.attempts == 1
    assert portal.requests == [portal.url_for(POD)]


def test_fetch_advertised_reads_the_page(client, portal):
    portal.serve_page(page_html(["91", "92"], ["X"]))

    advertised = client.fetch_advertised().value

    assert (advertised.rows, advertised.pods) == (("91", "92"), ("X",))


def test_requests_are_paced_but_the_first_is_not_delayed(client, portal, sleeps):
    portal.serve_pod(POD, GOOD)
    portal.serve_pod(OTHER, GOOD)

    client.fetch_pod(POD)
    client.fetch_pod(OTHER)
    client.fetch_pod(POD)

    assert sleeps == [PAUSE, PAUSE]


def test_login_detour_is_recognised_and_not_retried(client, portal, sleeps):
    portal.serve_pod(POD, portal.login_detour())

    with pytest.raises(LoginRequired, match=r"https://login\.example\.test/authorize for login"):
        client.fetch_pod(POD)

    assert len(portal.requests) == 1
    assert sleeps == []


@pytest.mark.parametrize("status", [401, 403])
def test_refusal_means_login_required(client, portal, status):
    url = portal.url_for(POD)
    portal.serve_pod(POD, portal.response(url, "application/json", "{}", status=status))

    with pytest.raises(LoginRequired):
        client.fetch_pod(POD)


def test_check_session(client, portal):
    portal.serve_page(page_html(["91"], ["X"]), portal.login_detour())

    client.check_session()
    with pytest.raises(LoginRequired):
        client.check_session()


def test_server_error_is_retried_with_backoff(client, portal, sleeps):
    url = portal.url_for(POD)
    portal.serve_pod(POD, portal.response(url, "text/html", "oops", status=503), GOOD)

    fetched = client.fetch_pod(POD)

    assert fetched.attempts == 2
    assert sleeps == [BACKOFF]


def test_network_failure_is_retried(client, portal):
    portal.serve_pod(POD, TimeoutError("timed out"), GOOD)

    assert client.fetch_pod(POD).attempts == 2


def test_gives_up_after_the_configured_attempts(client, portal, sleeps):
    portal.serve_pod(POD, ConnectionError("down"))

    with pytest.raises(TransientError, match="ConnectionError") as caught:
        client.fetch_pod(POD)

    assert caught.value.attempts == ATTEMPTS
    assert len(portal.requests) == ATTEMPTS
    assert sleeps == [BACKOFF, 2 * BACKOFF]


@pytest.mark.parametrize(
    ("content_type", "text", "status", "message"),
    [
        ("text/html", "<html></html>", 200, "expected application/json, got text/html"),
        ("", "{}", 200, "got no content type"),
        ("application/json", "{not json", 200, "not valid JSON"),
        ("application/json", "{}", 404, "status 404"),
        ("application/json", '{"error": "bad pod"}', 200, "reported an error"),
    ],
)
def test_malformed_responses_are_retried_then_reported(
    client, portal, content_type, text, status, message
):
    url = portal.url_for(POD)
    portal.serve_pod(POD, portal.response(url, content_type, text, status=status))

    with pytest.raises(MalformedResponse, match=message):
        client.fetch_pod(POD)

    assert len(portal.requests) == ATTEMPTS
