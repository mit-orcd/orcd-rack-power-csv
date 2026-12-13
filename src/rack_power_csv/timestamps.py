"""The one place timestamps are produced and formatted. Everything is UTC."""

from __future__ import annotations

from datetime import UTC, datetime


def utc_now() -> datetime:
    """The current time in UTC, to the second."""
    return datetime.now(UTC).replace(microsecond=0)


def iso_utc(moment: datetime) -> str:
    """ISO 8601 with a ``Z`` suffix, as written inside files."""
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def compact_utc(moment: datetime) -> str:
    """The same instant without punctuation, as used in directory names."""
    return moment.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")
