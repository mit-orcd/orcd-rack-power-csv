"""Read the rows and pods the portal page advertises.

The page lists them as radio inputs in its server HTML. This module is the only
place that knows how to find them.
"""

from __future__ import annotations

from dataclasses import dataclass
from html.parser import HTMLParser

from rack_power_csv.portal.errors import MalformedResponse
from rack_power_csv.portal.protocol import POD_PARAM, ROW_PARAM


@dataclass(frozen=True, slots=True)
class Advertised:
    """The row and pod values the page offers, verbatim and in page order."""

    rows: tuple[str, ...]
    pods: tuple[str, ...]


class _RadioValues(HTMLParser):
    def __init__(self, names: tuple[str, ...]) -> None:
        super().__init__(convert_charrefs=True)
        self.values: dict[str, list[str | None]] = {name: [] for name in names}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if tag == "input" and attributes.get("type") == "radio":
            name = attributes.get("name")
            if name in self.values:
                self.values[name].append(attributes.get("value"))


def parse_advertised(html: str) -> Advertised:
    """The advertised rows and pods, or ``MalformedResponse`` if they cannot be read."""
    reader = _RadioValues((ROW_PARAM, POD_PARAM))
    reader.feed(html)
    reader.close()
    return Advertised(
        rows=_checked(reader.values[ROW_PARAM], "row"),
        pods=_checked(reader.values[POD_PARAM], "pod"),
    )


def _checked(values: list[str | None], what: str) -> tuple[str, ...]:
    problem = None
    if not values:
        problem = "was not found"
    elif any(not value for value in values):
        problem = "has an entry with no value"
    elif len(set(values)) != len(values):
        problem = "lists a value more than once"
    if problem:
        raise MalformedResponse(
            f"the {what} selector {problem} in the portal page; the page layout may have changed"
        )
    return tuple(value for value in values if value)
