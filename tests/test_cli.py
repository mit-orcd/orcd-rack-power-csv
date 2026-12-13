from __future__ import annotations

import pytest
from builders import page_html

from rack_power_csv.cli import ExitCode, main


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
