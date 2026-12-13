"""Settings: how the program behaves.

This is the only module that reads the settings file. The file is the single
place values are written; the dataclasses here declare the keys and their types
and carry no defaults. A missing key, an unknown key or a wrong type is an error
that names the key.
"""

from __future__ import annotations

import tomllib
from dataclasses import asdict, dataclass, fields, is_dataclass
from pathlib import Path
from typing import Any, get_type_hints


class SettingsError(Exception):
    """The settings file is missing, unreadable or invalid."""


@dataclass(frozen=True, slots=True)
class PortalSettings:
    base_url: str
    request_pause_seconds: float
    request_timeout_seconds: float
    max_attempts: int
    retry_backoff_seconds: float


@dataclass(frozen=True, slots=True)
class AuthSettings:
    state_dir: Path
    login_timeout_seconds: float


@dataclass(frozen=True, slots=True)
class PathSettings:
    topology_file: Path
    output_root: Path


@dataclass(frozen=True, slots=True)
class Settings:
    portal: PortalSettings
    auth: AuthSettings
    paths: PathSettings


def load_settings(path: Path) -> Settings:
    """Read and validate the settings file at ``path``."""
    try:
        with path.open("rb") as handle:
            raw = tomllib.load(handle)
    except FileNotFoundError:
        raise SettingsError(f"settings file not found: {path}") from None
    except tomllib.TOMLDecodeError as exc:
        raise SettingsError(f"{path}: not valid TOML: {exc}") from exc

    settings = _build(Settings, raw, prefix="", base_dir=path.resolve().parent)
    _validate(settings)
    return settings


def describe(settings: Settings) -> dict[str, Any]:
    """The settings as plain JSON-ready data, for run records."""
    return {
        section: {
            key: str(value) if isinstance(value, Path) else value for key, value in body.items()
        }
        for section, body in asdict(settings).items()
    }


def _build(cls: type, raw: object, *, prefix: str, base_dir: Path) -> Any:
    if not isinstance(raw, dict):
        raise SettingsError(f"{prefix or 'settings'}: expected a table, got {raw!r}")
    names = [field.name for field in fields(cls)]
    unknown = sorted(set(raw) - set(names))
    if unknown:
        raise SettingsError("unknown setting: " + ", ".join(_qualify(prefix, k) for k in unknown))
    missing = [name for name in names if name not in raw]
    if missing:
        raise SettingsError("missing setting: " + ", ".join(_qualify(prefix, k) for k in missing))
    kinds = get_type_hints(cls)
    return cls(
        **{
            name: _convert(kinds[name], raw[name], _qualify(prefix, name), base_dir)
            for name in names
        }
    )


def _convert(kind: type, value: object, key: str, base_dir: Path) -> Any:
    if is_dataclass(kind):
        return _build(kind, value, prefix=key, base_dir=base_dir)
    is_number = isinstance(value, int | float) and not isinstance(value, bool)
    if kind is str and isinstance(value, str) and value:
        return value
    if kind is int and is_number and isinstance(value, int):
        return value
    if kind is float and is_number:
        return float(value)
    if kind is Path and isinstance(value, str) and value:
        path = Path(value).expanduser()
        return path if path.is_absolute() else (base_dir / path).resolve()
    raise SettingsError(f"{key}: expected {kind.__name__}, got {value!r}")


def _qualify(prefix: str, name: str) -> str:
    return f"{prefix}.{name}" if prefix else name


def _validate(settings: Settings) -> None:
    portal, auth = settings.portal, settings.auth
    checks = (
        (
            portal.base_url.startswith(("https://", "http://")),
            "portal.base_url must be an http(s) URL",
        ),
        (portal.request_pause_seconds >= 0, "portal.request_pause_seconds must not be negative"),
        (portal.request_timeout_seconds > 0, "portal.request_timeout_seconds must be positive"),
        (portal.max_attempts >= 1, "portal.max_attempts must be at least 1"),
        (portal.retry_backoff_seconds >= 0, "portal.retry_backoff_seconds must not be negative"),
        (auth.login_timeout_seconds > 0, "auth.login_timeout_seconds must be positive"),
    )
    for passed, message in checks:
        if not passed:
            raise SettingsError(message)
