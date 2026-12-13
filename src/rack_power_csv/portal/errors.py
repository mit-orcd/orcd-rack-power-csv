"""What can go wrong when talking to the portal."""

from __future__ import annotations


class PortalError(Exception):
    """Base for failures to read the portal. ``attempts`` is how many tries were made."""

    attempts: int = 1


class LoginRequired(PortalError):
    """The saved session is absent or expired. Retrying will not help."""


class TransientError(PortalError):
    """A network error, timeout or server error. Worth retrying."""


class MalformedResponse(PortalError):
    """The portal answered, but not in the expected form."""


class SessionStateError(Exception):
    """The local session state or browser cannot be used as it stands."""
