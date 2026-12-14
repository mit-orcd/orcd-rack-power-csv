"""The saved login holds only what the portal needs, whatever the browser gathered.

A sign-in passes through several other sites, each of which sets cookies of its
own. None of them may reach the file, and none may come back out of it.
"""

from __future__ import annotations

import json
import stat
from urllib.parse import urlsplit

import pytest

from rack_power_csv.portal import protocol
from rack_power_csv.portal.errors import MalformedResponse, SessionStateError
from rack_power_csv.portal.session import (
    keep_session_cookies,
    read_saved_cookies,
    write_saved_cookies,
)

BASE = "https://portal.example.test/energy/pod/"
HOST = urlsplit(BASE).hostname


def cookie(name: str, domain: str, **extra: object) -> dict:
    return {
        "name": name,
        "value": f"value-of-{name}",
        "domain": domain,
        "path": "/",
        "expires": -1,
        "httpOnly": True,
        "secure": True,
        "sameSite": "Lax",
        **extra,
    }


def needed() -> list[dict]:
    return [cookie(name, HOST) for name in protocol.SESSION_COOKIES]


def after_a_sign_in() -> list[dict]:
    """What a browser holds after a login: the portal's cookies and many that are not."""
    return [
        cookie("identity-session", "login.example.test"),
        cookie("trusted-device", "second-factor.example.test"),
        *needed(),
        cookie("csrftoken", HOST),
        cookie("tracker", ".example.test"),
        cookie(protocol.SESSION_COOKIES[0], "login.example.test"),
    ]


@pytest.fixture
def path(tmp_path):
    return tmp_path / "cookies.json"


def test_only_what_the_portal_needs_is_kept():
    assert keep_session_cookies(after_a_sign_in(), BASE) == needed()


def test_fields_a_browser_does_not_need_are_dropped():
    (kept,) = keep_session_cookies([cookie(protocol.SESSION_COOKIES[0], HOST, note="x")], BASE)

    assert "note" not in kept
    assert kept == needed()[0]


def test_a_login_is_saved_without_the_other_sites_cookies(path):
    write_saved_cookies(path, after_a_sign_in(), BASE)

    assert json.loads(path.read_text()) == needed()
    assert stat.S_IMODE(path.stat().st_mode) == 0o600


def test_a_login_the_portal_did_not_mark_is_not_saved(path):
    others = [c for c in after_a_sign_in() if c["domain"] != HOST]

    with pytest.raises(MalformedResponse, match="did not set its session cookie"):
        write_saved_cookies(path, others, BASE)

    assert not path.exists()


def test_an_older_file_holding_more_gives_the_browser_only_what_is_needed(path):
    path.write_text(json.dumps(after_a_sign_in()))
    path.chmod(0o600)

    assert read_saved_cookies(path, BASE) == needed()


def test_no_file_means_no_login(path):
    assert read_saved_cookies(path, BASE) == []


@pytest.mark.parametrize("content", ["{}", '"text"', "[1, null]"])
def test_a_file_of_the_wrong_shape_means_no_login(path, content):
    path.write_text(content)
    path.chmod(0o600)

    assert read_saved_cookies(path, BASE) == []


def test_a_damaged_file_is_reported(path):
    path.write_text("{")
    path.chmod(0o600)

    with pytest.raises(SessionStateError, match="not valid JSON"):
        read_saved_cookies(path, BASE)


def test_a_file_others_can_read_is_refused(path):
    path.write_text(json.dumps(needed()))
    path.chmod(0o644)

    with pytest.raises(SessionStateError, match="chmod 600"):
        read_saved_cookies(path, BASE)
