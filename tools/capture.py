"""Save what the portal returns, unparsed, for study.

    uv run python tools/capture.py                 the portal page
    uv run python tools/capture.py <row> <pod>     one pod's JSON

Uses the saved login and the settings file the program would use, makes one
request, and writes the
raw body to recon/captures/, which git ignores. A developer's tool for
investigating the portal; the program itself never uses it. See
docs/howto/dev-investigate-portal.md.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from rack_power_csv.cli import default_settings_file
from rack_power_csv.model import PodKey
from rack_power_csv.portal import protocol
from rack_power_csv.portal.session import BrowserSession
from rack_power_csv.settings import load_settings

REPO = Path(__file__).resolve().parents[1]
CAPTURES = REPO / "recon" / "captures"


def main(arguments: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("pair", nargs="*", metavar="ROW POD", help="omit for the portal page")
    parser.add_argument("--settings", type=Path, default=default_settings_file())
    args = parser.parse_args(arguments)
    if len(args.pair) not in (0, 2):
        parser.error("give both a row and a pod, or neither")

    settings = load_settings(args.settings)
    base_url = settings.portal.base_url
    if args.pair:
        pod = PodKey(*args.pair)
        url, name = protocol.pod_json_url(base_url, pod), f"pod_{pod.row}_{pod.pod}.json"
    else:
        url, name = protocol.page_url(base_url), "page.html"

    with BrowserSession(settings.auth) as session:
        response = session.request_get(settings.portal.request_timeout_seconds)(url)

    CAPTURES.mkdir(parents=True, exist_ok=True)
    target = CAPTURES / name
    target.write_text(response.text, encoding="utf-8")
    print(f"status {response.status}, {response.content_type or 'no content type'}")
    print(f"final address {protocol.redacted(response.url)}")
    if not protocol.is_portal_page(response.url, base_url):
        print("That is not the portal page: the login has probably expired.")
    print(f"{len(response.text)} characters written to {target.relative_to(REPO)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
