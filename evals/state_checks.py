"""Check that a saved login holds only what the portal needs.

    uv run python evals/state_checks.py [<state directory>]

Prints OK, or the problems found, and exits non-zero if there are any. With no
argument it checks the state directory named in the settings file in use. It
names cookies and sites and never prints a cookie's value.

Like run_checks.py, this is deliberately independent of the code it judges: it
states for itself what a saved login may hold (one file, which cookie, which
fields) and reads the directory as plain files. It uses the program only to
find the settings. If the program and this check ever disagree, one of them
has regressed. The contract is described in docs/reference.md.
"""

from __future__ import annotations

import json
import stat
import sys
from pathlib import Path
from urllib.parse import urlsplit

from rack_power_csv.cli import default_settings_file
from rack_power_csv.settings import load_settings

COOKIE_FILE = "cookies.json"
NEEDED_COOKIES = {"sessionid"}
COOKIE_FIELDS = {"name", "value", "domain", "path", "expires", "httpOnly", "secure", "sameSite"}
OTHER_USERS = stat.S_IRWXG | stat.S_IRWXO


def check_state(state_dir: Path, portal_host: str) -> list[str]:
    """Every way in which ``state_dir`` holds more than a login to ``portal_host`` needs."""
    if not state_dir.exists():
        return []
    problems = []
    if _mode(state_dir) & OTHER_USERS:
        problems.append("the state directory is open to other users")
    for entry in sorted(state_dir.iterdir()):
        if entry.name == COOKIE_FILE and entry.is_file():
            problems += _check_cookie_file(entry, portal_host)
        elif entry.is_dir():
            count = sum(1 for item in entry.rglob("*") if item.is_file())
            problems.append(f"{entry.name}/ is not part of a saved login ({count} files)")
        else:
            problems.append(f"{entry.name} is not part of a saved login")
    return problems


def _check_cookie_file(path: Path, portal_host: str) -> list[str]:
    problems = []
    if _mode(path) & OTHER_USERS:
        problems.append(f"{COOKIE_FILE} can be read by other users")
    try:
        cookies = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return [*problems, f"{COOKIE_FILE} is not valid JSON"]
    if not isinstance(cookies, list):
        return [*problems, f"{COOKIE_FILE} should hold a list of cookies"]

    seen = set()
    for cookie in cookies:
        if not isinstance(cookie, dict):
            problems.append(f"{COOKIE_FILE} holds an entry that is not a cookie")
            continue
        name, domain = cookie.get("name"), cookie.get("domain")
        label = f"cookie {name!r} for {domain!r}"
        if not isinstance(domain, str) or domain.lstrip(".").lower() != portal_host:
            problems.append(f"{label} belongs to another site")
        elif name not in NEEDED_COOKIES:
            problems.append(f"{label} is not needed to reach the portal")
        elif name in seen:
            problems.append(f"{label} is saved more than once")
        seen.add(name)
        extra = sorted(set(cookie) - COOKIE_FIELDS)
        if extra:
            problems.append(f"{label} carries fields a browser does not need: {', '.join(extra)}")
    return problems


def _mode(path: Path) -> int:
    return stat.S_IMODE(path.stat().st_mode)


def main(arguments: list[str]) -> int:
    if len(arguments) > 1:
        print(__doc__.strip().splitlines()[2].strip(), file=sys.stderr)
        return 2
    settings = load_settings(default_settings_file())
    state_dir = Path(arguments[0]) if arguments else settings.auth.state_dir
    problems = check_state(state_dir, urlsplit(settings.portal.base_url).hostname or "")
    print(f"{state_dir}: {'OK' if not problems else f'{len(problems)} problem(s)'}")
    for problem in problems:
        print(f"  - {problem}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
