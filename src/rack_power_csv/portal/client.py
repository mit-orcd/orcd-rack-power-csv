"""Fetch from the portal, validate what comes back, and retry when it is worth it.

The client is given a ``request_get`` callable, so it works the same with a real
browser session or a fake. It holds the one pacing rule and the one retry loop.

The validation order follows the sibling project
``monitoring/rewrites/20260503-python-clean-b25c`` (``mghpcc_power/portal/client.py``):
login detour first, then status, then content type, then body.
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Generic, TypeVar

from rack_power_csv.model import PodKey, RackReading
from rack_power_csv.portal import protocol
from rack_power_csv.portal.errors import (
    LoginRequired,
    MalformedResponse,
    PortalError,
    TransientError,
)
from rack_power_csv.portal.parser import parse_pod_response
from rack_power_csv.portal.selectors import Advertised, parse_advertised
from rack_power_csv.settings import PortalSettings
from rack_power_csv.timestamps import utc_now

T = TypeVar("T")

_HTML = "text/html"
_JSON = "application/json"
_UNAUTHORISED = (401, 403)


@dataclass(frozen=True, slots=True)
class FetchResponse:
    """One HTTP response. ``url`` is the final URL after any redirects."""

    status: int
    content_type: str
    url: str
    text: str


RequestGet = Callable[[str], FetchResponse]


@dataclass(frozen=True, slots=True)
class Fetched(Generic[T]):
    """A parsed response and how it was obtained."""

    value: T
    received_at: datetime
    attempts: int
    seconds: float


class PortalClient:
    def __init__(
        self,
        request_get: RequestGet,
        settings: PortalSettings,
        *,
        clock: Callable[[], datetime] = utc_now,
        sleep: Callable[[float], None] = time.sleep,
        timer: Callable[[], float] = time.monotonic,
    ) -> None:
        self._request_get = request_get
        self._settings = settings
        self._clock = clock
        self._sleep = sleep
        self._timer = timer
        self._requests_made = 0

    @property
    def base_url(self) -> str:
        return self._settings.base_url

    def check_session(self) -> None:
        """Raise ``LoginRequired`` unless the saved session can read the portal page."""
        self._fetch(protocol.page_url(self.base_url), _HTML, lambda text: None)

    def fetch_advertised(self) -> Fetched[Advertised]:
        """The rows and pods the portal page offers."""
        return self._fetch(protocol.page_url(self.base_url), _HTML, parse_advertised)

    def fetch_pod(self, pod: PodKey) -> Fetched[tuple[RackReading, ...]]:
        """The racks in one pod and their current readings."""
        return self._fetch(protocol.pod_json_url(self.base_url, pod), _JSON, _parse_pod)

    def _fetch(self, url: str, content_type: str, parse: Callable[[str], T]) -> Fetched[T]:
        failure: PortalError | None = None
        for attempt in range(1, self._settings.max_attempts + 1):
            self._wait_for_turn(retries_so_far=attempt - 1)
            started = self._timer()
            try:
                response = self._get(url)
                self._validate(response, content_type)
                value = parse(response.text)
            except PortalError as exc:
                exc.attempts = attempt
                if isinstance(exc, LoginRequired):
                    raise
                failure = exc
                continue
            return Fetched(value, self._clock(), attempt, self._timer() - started)
        assert failure is not None
        raise failure

    def _wait_for_turn(self, *, retries_so_far: int) -> None:
        pause = self._settings.request_pause_seconds if self._requests_made else 0.0
        delay = max(pause, retries_so_far * self._settings.retry_backoff_seconds)
        if delay > 0:
            self._sleep(delay)
        self._requests_made += 1

    def _get(self, url: str) -> FetchResponse:
        try:
            return self._request_get(url)
        except PortalError:
            raise
        except Exception as exc:
            raise TransientError(
                f"request to {protocol.redacted(url)} failed: {type(exc).__name__}"
            ) from exc

    def _validate(self, response: FetchResponse, content_type: str) -> None:
        if not protocol.is_portal_page(response.url, self.base_url):
            raise LoginRequired(
                f"the portal sent the request to {protocol.redacted(response.url)} for login"
            )
        if response.status in _UNAUTHORISED:
            raise LoginRequired(f"the portal refused the request (status {response.status})")
        if response.status >= 500:
            raise TransientError(f"the portal returned status {response.status}")
        if response.status != 200:
            raise MalformedResponse(f"the portal returned status {response.status}")
        received = response.content_type.split(";", 1)[0].strip().lower()
        if received != content_type:
            raise MalformedResponse(f"expected {content_type}, got {received or 'no content type'}")


def _parse_pod(text: str) -> tuple[RackReading, ...]:
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        raise MalformedResponse("the response is not valid JSON") from exc
    return parse_pod_response(payload)
