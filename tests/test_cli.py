from __future__ import annotations

import pytest
from builders import LOGIN_URL, make_topology, page_html

from rack_power_csv.cli import (
    DEFAULT_SETTINGS_FILE,
    SETTINGS_ENVIRONMENT_VARIABLE,
    ExitCode,
    default_settings_file,
    main,
)
from rack_power_csv.model import PodKey
from rack_power_csv.portal import protocol
from rack_power_csv.topology import save_topology


class TestUsage:
    @pytest.mark.parametrize("argv", [[], ["nonsense"], ["auth"], ["auth", "logout"]])
    def test_usage_errors_exit_with_the_usage_code(self, argv, capsys):
        with pytest.raises(SystemExit) as caught:
            main(argv)

        assert caught.value.code == ExitCode.USAGE
        assert "usage:" in capsys.readouterr().err

    def test_missing_settings_file(self, tmp_path, capsys):
        code = main(["--settings", str(tmp_path / "absent.toml"), "auth", "status"])

        assert code == ExitCode.USAGE
        assert "settings file not found" in capsys.readouterr().err


class TestSettingsFileChoice:
    def test_the_shipped_file_is_used_when_the_environment_names_none(self, monkeypatch):
        monkeypatch.delenv(SETTINGS_ENVIRONMENT_VARIABLE, raising=False)

        assert default_settings_file() == DEFAULT_SETTINGS_FILE

    def test_the_environment_can_name_another_file(self, monkeypatch, tmp_path):
        monkeypatch.setenv(SETTINGS_ENVIRONMENT_VARIABLE, str(tmp_path / "local.toml"))

        assert default_settings_file() == tmp_path / "local.toml"


class TestAuthStatus:
    def test_valid_session(self, run_cli, portal):
        portal.serve_page(page_html(["91"], ["X"]))

        code, out, _ = run_cli("auth", "status")

        assert code == ExitCode.OK
        assert "Session is valid" in out

    def test_expired_session_says_how_to_log_in(self, run_cli, portal):
        portal.serve_page(portal.login_detour())

        code, out, err = run_cli("auth", "status")

        assert code == ExitCode.LOGIN_REQUIRED
        assert out == ""
        assert "auth login" in err

    def test_portal_down(self, run_cli, portal):
        portal.serve_page(ConnectionError("down"))

        code, _, err = run_cli("auth", "status")

        assert code == ExitCode.PORTAL_FAILED
        assert "after 3 attempt(s)" in err


class TestBrowserVisibility:
    def test_auth_login_opens_a_visible_browser_on_the_portal_page(self, run_cli, portal, settings):
        portal.serve_page(page_html(["91"], ["X"]))

        code, out, err = run_cli("auth", "login")
        (login,) = run_cli.session.logins

        assert code == ExitCode.OK
        assert run_cli.session.opened_visible == [True, False]
        assert login["url"] == protocol.page_url(settings.portal.base_url)
        assert login["timeout_seconds"] == settings.auth.login_timeout_seconds
        assert login["arrived"](protocol.page_url(settings.portal.base_url))
        assert not login["arrived"](LOGIN_URL)
        assert "Logged in" in out
        assert "browser window" in err

    def test_auth_login_checks_the_saved_login_from_a_fresh_session(self, run_cli, portal):
        """The login browser holds every sign-in cookie, so it cannot show the saved file works."""
        portal.serve_page(page_html(["91"], ["X"]))

        run_cli("auth", "login")

        login_session, checking_session = run_cli.session.opened_visible
        assert login_session and not checking_session
        assert len(portal.requests) == 1

    def test_a_login_that_does_not_take_is_reported(self, run_cli, portal):
        portal.serve_page(portal.login_detour())

        code, _, _ = run_cli("auth", "login")

        assert code == ExitCode.LOGIN_REQUIRED

    @pytest.mark.parametrize(
        "argv", [["auth", "status"], ["probe"], ["probe", "--dry-run"], ["collect"]]
    )
    def test_no_other_command_ever_opens_a_visible_browser(self, run_cli, portal, settings, argv):
        portal.serve_site(["91"], ["X"], {PodKey("91", "X"): ["rack-1"]})
        save_topology(
            make_topology(
                ["91"], ["X"], {PodKey("91", "X"): ["rack-1"]}, base_url=settings.portal.base_url
            ),
            settings.paths.topology_file,
        )

        code, _, _ = run_cli(*argv)

        assert code == ExitCode.OK
        assert run_cli.session.opened_visible == [False]
        assert run_cli.session.logins == []
