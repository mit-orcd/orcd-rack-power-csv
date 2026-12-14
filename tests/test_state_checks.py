"""The state checker must pass a minimal saved login and catch each kind of excess.

The checker lives in evals/state_checks.py. It is what the live evals use to
judge the real state directory, so it is tested here against invented ones.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from state_checks import check_state
from state_checks import main as check_main

from rack_power_csv.cli import SETTINGS_ENVIRONMENT_VARIABLE
from rack_power_csv.portal.session import write_saved_cookies

BASE = "https://portal.example.test/energy/pod/"
HOST = "portal.example.test"


def cookie(name: str, domain: str = HOST, **extra: object) -> dict:
    return {
        "name": name,
        "value": "invented",
        "domain": domain,
        "path": "/",
        "expires": -1,
        "httpOnly": True,
        "secure": True,
        "sameSite": "Lax",
        **extra,
    }


def save(state: Path, cookies: object) -> None:
    file = state / "cookies.json"
    file.write_text(json.dumps(cookies))
    file.chmod(0o600)


@pytest.fixture
def state(tmp_path) -> Path:
    """A saved login as the program writes it after a sign-in that set many other cookies."""
    directory = tmp_path / "state"
    directory.mkdir(mode=0o700)
    gathered = [cookie("identity", "login.example.test"), cookie("sessionid"), cookie("csrftoken")]
    write_saved_cookies(directory / "cookies.json", gathered, BASE)
    return directory


def test_what_the_program_saves_passes(state):
    assert check_state(state, HOST) == []


def test_no_state_at_all_passes(tmp_path):
    assert check_state(tmp_path / "absent", HOST) == []


def test_an_empty_state_directory_passes(tmp_path):
    assert check_state(tmp_path, HOST) == []


def test_a_cookie_for_another_site_is_caught(state):
    save(state, [cookie("sessionid"), cookie("identity", "login.example.test")])

    assert check_state(state, HOST) == [
        "cookie 'identity' for 'login.example.test' belongs to another site"
    ]


def test_a_session_cookie_of_another_site_is_caught(state):
    save(state, [cookie("sessionid"), cookie("sessionid", "login.example.test")])

    (problem,) = check_state(state, HOST)
    assert "belongs to another site" in problem


def test_a_portal_cookie_that_is_not_needed_is_caught(state):
    save(state, [cookie("sessionid"), cookie("csrftoken")])

    assert check_state(state, HOST) == [
        f"cookie 'csrftoken' for '{HOST}' is not needed to reach the portal"
    ]


def test_a_cookie_saved_twice_is_caught(state):
    save(state, [cookie("sessionid"), cookie("sessionid")])

    (problem,) = check_state(state, HOST)
    assert "more than once" in problem


def test_a_field_a_browser_does_not_need_is_caught(state):
    save(state, [cookie("sessionid", note="who logged in")])

    (problem,) = check_state(state, HOST)
    assert "fields a browser does not need: note" in problem


def test_a_browser_profile_is_caught(state):
    (state / "browser" / "Default").mkdir(parents=True)
    (state / "browser" / "Default" / "History").write_text("visited")

    assert check_state(state, HOST) == ["browser/ is not part of a saved login (1 files)"]


def test_any_other_file_is_caught(state):
    (state / "notes.txt").write_text("x")

    assert check_state(state, HOST) == ["notes.txt is not part of a saved login"]


def test_a_cookie_file_others_can_read_is_caught(state):
    (state / "cookies.json").chmod(0o644)

    assert check_state(state, HOST) == ["cookies.json can be read by other users"]


def test_a_state_directory_open_to_others_is_caught(state):
    state.chmod(0o755)

    assert check_state(state, HOST) == ["the state directory is open to other users"]


@pytest.mark.parametrize(
    ("content", "problem"),
    [("{", "not valid JSON"), ("{}", "should hold a list"), ("[1]", "not a cookie")],
)
def test_a_cookie_file_of_the_wrong_shape_is_caught(state, content, problem):
    (state / "cookies.json").write_text(content)

    (found,) = check_state(state, HOST)
    assert problem in found


def test_problems_never_show_a_cookie_value(state):
    save(state, [cookie("identity", "login.example.test", value="do-not-print-me")])

    assert "do-not-print-me" not in " ".join(check_state(state, HOST))


class TestCommandLine:
    @pytest.fixture(autouse=True)
    def settings_in_use(self, monkeypatch, write_settings, settings_tables, state):
        settings_tables["auth"]["state_dir"] = str(state)
        monkeypatch.setenv(SETTINGS_ENVIRONMENT_VARIABLE, str(write_settings(settings_tables)))

    def test_a_minimal_state_is_ok(self, capsys):
        assert check_main([]) == 0
        assert capsys.readouterr().out.strip().endswith("OK")

    def test_problems_are_listed_and_the_exit_code_says_so(self, state, capsys):
        (state / "notes.txt").write_text("x")

        assert check_main([]) == 1
        assert "notes.txt is not part of a saved login" in capsys.readouterr().out

    def test_another_directory_can_be_named(self, tmp_path, capsys):
        other = tmp_path / "copy"
        other.mkdir()
        (other / "extra").write_text("x")

        assert check_main([str(other)]) == 1
        assert "extra is not part of a saved login" in capsys.readouterr().out

    def test_too_many_arguments_is_a_usage_error(self, capsys):
        assert check_main(["a", "b"]) == 2
        assert "state_checks.py" in capsys.readouterr().err
