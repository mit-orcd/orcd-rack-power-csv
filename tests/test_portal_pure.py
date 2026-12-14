"""Protocol, selector and parser tests: the portal knowledge that needs no network."""

from __future__ import annotations

import math
from urllib.parse import parse_qs, urlsplit

import pytest
from builders import LOGIN_URL, page_html, pod_payload, rack_entry
from conftest import FIXTURES

from rack_power_csv.model import PodKey, Side
from rack_power_csv.portal import protocol
from rack_power_csv.portal.errors import MalformedResponse
from rack_power_csv.portal.parser import parse_pod_response
from rack_power_csv.portal.selectors import parse_advertised

BASE = "https://portal.example.test/energy/pod/"


class TestProtocol:
    def test_pod_url_carries_row_and_pod_verbatim_and_encoded(self):
        url = protocol.pod_json_url(BASE, PodKey("9 1", "X&Y"))
        query = parse_qs(urlsplit(url).query)

        assert url.startswith(BASE + "?")
        assert query[protocol.ROW_PARAM] == ["9 1"]
        assert query[protocol.POD_PARAM] == ["X&Y"]

    def test_portal_page_is_recognised(self):
        assert protocol.is_portal_page(protocol.page_url(BASE), BASE)
        assert protocol.is_portal_page(protocol.pod_json_url(BASE, PodKey("91", "X")), BASE)

    @pytest.mark.parametrize(
        "elsewhere",
        [
            LOGIN_URL,
            "https://portal.example.test/oidc/callback/?code=abc",
            "http://portal.example.test/energy/pod/",
            "https://other.example.test/energy/pod/",
        ],
    )
    def test_anywhere_else_is_not_the_portal_page(self, elsewhere):
        assert not protocol.is_portal_page(elsewhere, BASE)

    def test_redaction_drops_the_query(self):
        assert protocol.redacted("https://a.example.test/x/?token=secret#frag") == (
            "https://a.example.test/x/"
        )


class TestSessionCookies:
    """Which cookies the portal needs. Everything else a login leaves must be refused."""

    HOST = urlsplit(BASE).hostname

    @pytest.mark.parametrize("name", protocol.SESSION_COOKIES)
    def test_a_session_cookie_for_the_portal_host_is_needed(self, name):
        assert protocol.is_session_cookie({"name": name, "domain": self.HOST}, BASE)
        assert protocol.is_session_cookie({"name": name, "domain": "." + self.HOST.upper()}, BASE)

    @pytest.mark.parametrize(
        "domain",
        [
            "login.example.test",
            "example.test",
            ".example.test",
            "test",
            "evil-portal.example.test",
            "portal.example.test.evil.test",
            "",
            None,
        ],
    )
    def test_a_cookie_for_any_other_site_is_not(self, domain):
        cookie = {"name": protocol.SESSION_COOKIES[0], "domain": domain}

        assert not protocol.is_session_cookie(cookie, BASE)

    @pytest.mark.parametrize("name", ["csrftoken", "tracking", "", None])
    def test_another_cookie_of_the_portal_is_not(self, name):
        assert not protocol.is_session_cookie({"name": name, "domain": self.HOST}, BASE)

    def test_a_cookie_with_no_name_or_site_is_not(self):
        assert not protocol.is_session_cookie({}, BASE)


class TestSelectors:
    def test_reads_rows_and_pods_from_a_page_shaped_like_the_portals(self):
        advertised = parse_advertised((FIXTURES / "portal_page.html").read_text())

        assert advertised.rows == ("91", "92", "93")
        assert advertised.pods == ("X", "Y")

    def test_values_are_kept_verbatim_and_in_page_order(self):
        advertised = parse_advertised(page_html(["10", "2", "b"], ["Q", "A"]))

        assert advertised.rows == ("10", "2", "b")
        assert advertised.pods == ("Q", "A")

    @pytest.mark.parametrize(
        ("rows", "pods", "message"),
        [
            ([], ["X"], "row selector was not found"),
            (["91"], [], "pod selector was not found"),
            (["91", None], ["X"], "row selector has an entry with no value"),
            (["91"], ["X", ""], "pod selector has an entry with no value"),
            (["91", "91"], ["X"], "row selector lists a value more than once"),
        ],
    )
    def test_unreadable_selectors_fail_loudly(self, rows, pods, message):
        with pytest.raises(MalformedResponse, match=message):
            parse_advertised(page_html(rows, pods))

    def test_a_page_with_no_selector_at_all_fails(self):
        with pytest.raises(MalformedResponse, match="page layout may have changed"):
            parse_advertised("<html><body><p>Maintenance</p></body></html>")


class TestParser:
    def test_full_pod(self):
        readings = parse_pod_response(
            pod_payload(
                rack_entry("rack-1", side_index=1, a=3742.992, b=2814.062, alerts=True),
                rack_entry("rack-2", side_index=2, a=10, b=0.5),
            )
        )

        assert [r.rack for r in readings] == ["rack-1", "rack-2"]
        assert [r.side for r in readings] == [Side.ODD, Side.EVEN]
        assert readings[0].power_w == pytest.approx(6557.054)
        assert (readings[1].bus_a_w, readings[1].bus_b_w) == (10.0, 0.5)
        assert not readings[0].no_busplugs

    def test_empty_positions_are_skipped(self):
        readings = parse_pod_response(pod_payload(None, rack_entry("rack-2"), None))

        assert [r.rack for r in readings] == ["rack-2"]

    def test_a_pod_with_no_racks_is_empty_not_an_error(self):
        assert parse_pod_response(pod_payload(None, None)) == ()
        assert parse_pod_response(pod_payload()) == ()

    def test_rack_without_bus_plugs_is_flagged_and_keeps_its_zeros(self):
        (reading,) = parse_pod_response(
            pod_payload(rack_entry("rack-1", a=0.0, b=0.0, no_busplugs=True))
        )

        assert reading.no_busplugs
        assert reading.power_w == 0.0

    @pytest.mark.parametrize("bad", [None, "12", True, math.nan, math.inf])
    def test_unusable_bus_value_gives_no_reading_rather_than_zero(self, bad):
        (reading,) = parse_pod_response(pod_payload(rack_entry("rack-1", a=bad)))

        assert reading.bus_a_w is None
        assert reading.bus_b_w == 50.0
        assert reading.power_w is None

    def test_missing_bus_or_data_gives_no_reading(self):
        entry = rack_entry("rack-1")
        del entry["data"]["B"]
        (without_bus,) = parse_pod_response(pod_payload(entry))
        (without_data,) = parse_pod_response(pod_payload({"name": "rack-2"}))

        assert (without_bus.bus_a_w, without_bus.bus_b_w) == (100.0, None)
        assert without_data.power_w is None
        assert without_data.side is None

    @pytest.mark.parametrize("index", [0, 3, "1", None])
    def test_unknown_side_index_gives_no_side(self, index):
        (reading,) = parse_pod_response(pod_payload(rack_entry("rack-1", side_index=index)))

        assert reading.side is None

    @pytest.mark.parametrize(
        ("payload", "message"),
        [
            ([], "expected a JSON object"),
            ({}, "no 'cabinet' list"),
            ({"cabinet": "none"}, "no 'cabinet' list"),
            ({"error": "pod not found", "cabinet": []}, "reported an error: 'pod not found'"),
            (pod_payload({"type": "cabinet"}), "no name"),
            (pod_payload("rack-1"), "no name"),
            (pod_payload(rack_entry("rack-1"), rack_entry("rack-1")), "more than once"),
        ],
    )
    def test_malformed_responses_are_rejected(self, payload, message):
        with pytest.raises(MalformedResponse, match=message):
            parse_pod_response(payload)
