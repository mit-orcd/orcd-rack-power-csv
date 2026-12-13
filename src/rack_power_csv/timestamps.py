"""The one place timestamps are produced and formatted. Everything is UTC."""

from __future__ import annotations

from datetime import UTC, datetime

_ISO_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
_COMPACT_FORMAT = "%Y%m%dT%H%M%SZ"


def utc_now() -> datetime:
    """The current time in UTC, to the second."""
    return datetime.now(UTC).replace(microsecond=0)


def iso_utc(moment: datetime) -> str:
    """ISO 8601 with a ``Z`` suffix, as written inside files."""
    return moment.astimezone(UTC).strftime(_ISO_FORMAT)


def compact_utc(moment: datetime) -> str:
    """The same instant without punctuation, as used in directory names."""
    return moment.astimezone(UTC).strftime(_COMPACT_FORMAT)


def parse_iso_utc(text: str) -> datetime:
    """The inverse of ``iso_utc``. Raises ``ValueError`` for any other form."""
    return datetime.strptime(text, _ISO_FORMAT).replace(tzinfo=UTC)
