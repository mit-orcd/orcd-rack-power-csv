"""The authenticated browser session. The only module that imports Playwright.

The portal has no API key: a person logs in through a browser, and the session
is kept in a Chromium profile plus a cookie file, both in the state directory
the settings name, which is never committed. Requests then go through the
browser context without rendering any page.

Ported, in reduced form, from the sibling project
``monitoring/rewrites/20260503-python-clean-b25c`` (``mghpcc_power/portal/auth.py``,
``playwright_bootstrap.py`` and ``playwright_adapter.py``).
"""

from __future__ import annotations

import contextlib
import json
import stat
from collections.abc import Callable
from pathlib import Path
from types import TracebackType

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import sync_playwright

from rack_power_csv.files import atomic_write_text
from rack_power_csv.portal.client import FetchResponse, RequestGet
from rack_power_csv.portal.errors import LoginRequired, SessionStateError
from rack_power_csv.settings import AuthSettings

_PROFILE_DIRECTORY = "browser"
_COOKIE_FILE = "cookies.json"
_OWNER_ONLY_FILE = 0o600
_OWNER_ONLY_DIRECTORY = 0o700
_OTHERS_CAN_ACCESS = stat.S_IRWXG | stat.S_IRWXO
_MILLISECONDS = 1000


class BrowserSession:
    """A browser context holding the saved login. Use as a context manager."""

    def __init__(self, auth: AuthSettings, *, visible: bool = False) -> None:
        self._auth = auth
        self._visible = visible
        self._playwright = None
        self._context = None

    def __enter__(self) -> BrowserSession:
        state = self._auth.state_dir
        state.mkdir(parents=True, exist_ok=True)
        state.chmod(_OWNER_ONLY_DIRECTORY)
        try:
            self._playwright = sync_playwright().start()
            self._context = self._playwright.chromium.launch_persistent_context(
                str(state / _PROFILE_DIRECTORY), headless=not self._visible
            )
            cookies = self._saved_cookies()
            if cookies:
                self._context.add_cookies(cookies)
        except PlaywrightError as exc:
            self._close()
            raise SessionStateError(
                f"could not start the browser: {str(exc).splitlines()[0]}\n"
                "If Chromium is not installed, run: uv run playwright install chromium\n"
                "If another run is using the session, wait for it to finish."
            ) from exc
        except BaseException:
            self._close()
            raise
        return self

    def __exit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self._close()

    def request_get(self, timeout_seconds: float) -> RequestGet:
        """A callable that fetches a URL with the session's cookies."""
        requests = self._context.request

        def get(url: str) -> FetchResponse:
            response = requests.get(url, timeout=timeout_seconds * _MILLISECONDS)
            try:
                return FetchResponse(
                    status=response.status,
                    content_type=response.headers.get("content-type", ""),
                    url=response.url,
                    text=response.text(),
                )
            finally:
                response.dispose()

        return get

    def login(self, url: str, *, arrived: Callable[[str], bool], timeout_seconds: float) -> None:
        """Open ``url`` in the browser window and wait for the person to log in.

        The login is complete once the browser is on a URL for which ``arrived``
        is true. The session is then saved.
        """
        page = self._context.new_page()
        try:
            page.goto(url)
            page.wait_for_url(arrived, timeout=timeout_seconds * _MILLISECONDS)
            page.wait_for_load_state()
        except PlaywrightError as exc:
            raise LoginRequired(
                "the login was not completed: the browser window was closed or the wait timed out"
            ) from exc
        atomic_write_text(
            self._cookie_path, json.dumps(self._context.cookies()), mode=_OWNER_ONLY_FILE
        )

    @property
    def _cookie_path(self) -> Path:
        return self._auth.state_dir / _COOKIE_FILE

    def _saved_cookies(self) -> list[dict]:
        path = self._cookie_path
        if not path.exists():
            return []
        if stat.S_IMODE(path.stat().st_mode) & _OTHERS_CAN_ACCESS:
            raise SessionStateError(f"{path} can be read by other users; run: chmod 600 {path}")
        try:
            cookies = json.loads(path.read_text())
        except json.JSONDecodeError as exc:
            raise SessionStateError(f"{path} is not valid JSON; log in again") from exc
        return cookies if isinstance(cookies, list) else []

    def _close(self) -> None:
        for resource, shut in ((self._context, "close"), (self._playwright, "stop")):
            if resource is not None:
                with contextlib.suppress(Exception):
                    getattr(resource, shut)()
        self._context = self._playwright = None
