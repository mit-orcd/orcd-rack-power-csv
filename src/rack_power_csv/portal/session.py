"""The authenticated browser session. The only module that imports Playwright.

The portal has no API key: a person logs in through a browser, and the cookies
the portal needs to recognise that login are kept in one file in the state
directory the settings name. Nothing else is kept: no browser profile, and no
cookie from the identity providers the login passed through. Each command
starts a fresh browser context, gives it the saved cookies, and makes its
requests through that context without rendering any page.

Ported, in reduced form, from the sibling project
``monitoring/rewrites/20260503-python-clean-b25c`` (``mghpcc_power/portal/auth.py``,
``playwright_bootstrap.py`` and ``playwright_adapter.py``).
"""

from __future__ import annotations

import contextlib
import json
import stat
from collections.abc import Callable, Iterable
from pathlib import Path
from types import TracebackType

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import sync_playwright

from rack_power_csv.files import atomic_write_text
from rack_power_csv.portal import protocol
from rack_power_csv.portal.client import FetchResponse, RequestGet
from rack_power_csv.portal.errors import LoginRequired, MalformedResponse, SessionStateError
from rack_power_csv.settings import AuthSettings

_COOKIE_FILE = "cookies.json"
_COOKIE_FIELDS = ("name", "value", "domain", "path", "expires", "httpOnly", "secure", "sameSite")
_OWNER_ONLY_FILE = 0o600
_OWNER_ONLY_DIRECTORY = 0o700
_OTHERS_CAN_ACCESS = stat.S_IRWXG | stat.S_IRWXO
_MILLISECONDS = 1000


def keep_session_cookies(cookies: Iterable[object], base_url: str) -> list[dict]:
    """Only the cookies the portal needs, each cut down to the fields a browser needs."""
    return [
        {field: cookie[field] for field in _COOKIE_FIELDS if field in cookie}
        for cookie in cookies
        if isinstance(cookie, dict) and protocol.is_session_cookie(cookie, base_url)
    ]


def read_saved_cookies(path: Path, base_url: str) -> list[dict]:
    """The saved login, or nothing if there is none. What the portal does not need is ignored."""
    if not path.exists():
        return []
    if stat.S_IMODE(path.stat().st_mode) & _OTHERS_CAN_ACCESS:
        raise SessionStateError(f"{path} can be read by other users; run: chmod 600 {path}")
    try:
        cookies = json.loads(path.read_text())
    except json.JSONDecodeError as exc:
        raise SessionStateError(f"{path} is not valid JSON; log in again") from exc
    return keep_session_cookies(cookies, base_url) if isinstance(cookies, list) else []


def write_saved_cookies(path: Path, cookies: Iterable[object], base_url: str) -> None:
    """Save the login: of everything the browser holds, only what the portal needs."""
    kept = keep_session_cookies(cookies, base_url)
    missing = sorted(set(protocol.SESSION_COOKIES) - {cookie["name"] for cookie in kept})
    if missing:
        raise MalformedResponse(
            f"the login completed, but the portal did not set its session cookie "
            f"({', '.join(missing)}); the portal may have changed how it keeps a session"
        )
    atomic_write_text(path, json.dumps(kept), mode=_OWNER_ONLY_FILE)


class BrowserSession:
    """A fresh browser context holding the saved login. Use as a context manager."""

    def __init__(self, auth: AuthSettings, base_url: str, *, visible: bool = False) -> None:
        self._auth = auth
        self._base_url = base_url
        self._visible = visible
        self._playwright = None
        self._browser = None
        self._context = None

    def __enter__(self) -> BrowserSession:
        state = self._auth.state_dir
        state.mkdir(parents=True, exist_ok=True)
        state.chmod(_OWNER_ONLY_DIRECTORY)
        cookies = read_saved_cookies(self._cookie_path, self._base_url)
        try:
            self._playwright = sync_playwright().start()
            self._browser = self._playwright.chromium.launch(headless=not self._visible)
            self._context = self._browser.new_context()
            if cookies:
                self._context.add_cookies(cookies)
        except PlaywrightError as exc:
            self._close()
            raise SessionStateError(
                f"could not start the browser: {str(exc).splitlines()[0]}\n"
                "If Chromium is not installed, run: uv run playwright install chromium"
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
        is true. The cookies the portal needs are then saved; everything else
        the browser gathered on the way is dropped when it closes.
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
        write_saved_cookies(self._cookie_path, self._context.cookies(), self._base_url)

    @property
    def _cookie_path(self) -> Path:
        return self._auth.state_dir / _COOKIE_FILE

    def _close(self) -> None:
        for resource, shut in (
            (self._context, "close"),
            (self._browser, "close"),
            (self._playwright, "stop"),
        ):
            if resource is not None:
                with contextlib.suppress(Exception):
                    getattr(resource, shut)()
        self._context = self._browser = self._playwright = None
