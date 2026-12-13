"""Topology: which rows, pods and racks exist on the portal.

The topology file is written only by the probe command and is never edited by
hand. This is the only module that reads or writes it, and the only place its
field names appear.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from rack_power_csv.files import atomic_write_text
from rack_power_csv.model import PodKey
from rack_power_csv.portal.selectors import Advertised
from rack_power_csv.timestamps import iso_utc, parse_iso_utc

SCHEMA_VERSION = 1


class TopologyError(Exception):
    """The topology file is invalid."""


class TopologyNotFound(TopologyError):
    """There is no topology file yet."""


@dataclass(frozen=True, slots=True)
class PodTopology:
    key: PodKey
    racks: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Topology:
    """What one probe found. ``pods`` has an entry for every advertised pair."""

    generated_at: datetime
    generator: str
    base_url: str
    advertised: Advertised
    pods: tuple[PodTopology, ...]

    def __post_init__(self) -> None:
        keys = [pod.key for pod in self.pods]
        expected = [
            PodKey(row, pod) for row in self.advertised.rows for pod in self.advertised.pods
        ]
        if sorted(keys, key=_pair) != sorted(expected, key=_pair):
            raise TopologyError("the pods listed do not match the advertised rows and pods")
        for pod in self.pods:
            if len(set(pod.racks)) != len(pod.racks) or not all(pod.racks):
                raise TopologyError(f"{pod.key} has a repeated or empty rack name")

    @property
    def populated(self) -> tuple[PodTopology, ...]:
        """The pods that have at least one rack."""
        return tuple(pod for pod in self.pods if pod.racks)

    @property
    def rack_count(self) -> int:
        return sum(len(pod.racks) for pod in self.pods)


def load_topology(path: Path) -> Topology:
    try:
        document = json.loads(path.read_text())
    except FileNotFoundError:
        raise TopologyNotFound(f"no topology file at {path}") from None
    except json.JSONDecodeError as exc:
        raise TopologyError(f"{path} is not valid JSON: {exc}") from exc
    try:
        return _from_document(document)
    except (KeyError, TypeError, ValueError) as exc:
        raise TopologyError(f"{path} is not a valid topology file: {exc!r}") from exc
    except TopologyError as exc:
        raise TopologyError(f"{path}: {exc}") from exc


def save_topology(topology: Topology, path: Path) -> None:
    """Write the file atomically, in a stable form that diffs cleanly."""
    atomic_write_text(path, json.dumps(_to_document(topology), indent=2, sort_keys=True) + "\n")


def checksum(path: Path) -> str:
    """A fingerprint of the topology file, for run records."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def describe_changes(old: Topology | None, new: Topology) -> tuple[str, ...]:
    """What differs between two topologies, one line per change. Empty if nothing does."""
    if old is None:
        return (
            f"new topology: {len(new.pods)} row and pod pairs, "
            f"{len(new.populated)} with racks, {new.rack_count} racks",
        )
    changes: list[str] = []
    if old.base_url != new.base_url:
        changes.append(f"portal address changed from {old.base_url} to {new.base_url}")
    changes += _set_changes("row", old.advertised.rows, new.advertised.rows)
    changes += _set_changes("pod", old.advertised.pods, new.advertised.pods)
    before = {pod.key: pod.racks for pod in old.pods}
    for pod in new.pods:
        if pod.key in before:
            changes += _set_changes(f"{pod.key}: rack", before[pod.key], pod.racks)
        elif pod.racks:
            changes.append(f"{pod.key}: new, with {len(pod.racks)} racks")
    return tuple(changes)


def _set_changes(what: str, old: tuple[str, ...], new: tuple[str, ...]) -> list[str]:
    added = [f"{what} added: {value}" for value in new if value not in old]
    removed = [f"{what} removed: {value}" for value in old if value not in new]
    return added + removed


def _pair(key: PodKey) -> tuple[str, str]:
    return (key.row, key.pod)


def _to_document(topology: Topology) -> dict:
    return {
        "schema_version": SCHEMA_VERSION,
        "generated_at_utc": iso_utc(topology.generated_at),
        "generator": topology.generator,
        "base_url": topology.base_url,
        "advertised": {
            "rows": list(topology.advertised.rows),
            "pods": list(topology.advertised.pods),
        },
        "pods": [
            {"row": pod.key.row, "pod": pod.key.pod, "racks": list(pod.racks)}
            for pod in topology.pods
        ],
    }


def _from_document(document: dict) -> Topology:
    version = document["schema_version"]
    if version != SCHEMA_VERSION:
        raise TopologyError(
            f"schema version {version!r} is not supported (expected {SCHEMA_VERSION}); "
            "run probe to regenerate it"
        )
    return Topology(
        generated_at=parse_iso_utc(document["generated_at_utc"]),
        generator=_text(document["generator"]),
        base_url=_text(document["base_url"]),
        advertised=Advertised(
            rows=_texts(document["advertised"]["rows"]),
            pods=_texts(document["advertised"]["pods"]),
        ),
        pods=tuple(
            PodTopology(PodKey(_text(pod["row"]), _text(pod["pod"])), _texts(pod["racks"]))
            for pod in document["pods"]
        ),
    )


def _text(value: object) -> str:
    if not isinstance(value, str) or not value:
        raise TypeError(f"expected non-empty text, got {value!r}")
    return value


def _texts(values: object) -> tuple[str, ...]:
    if not isinstance(values, list):
        raise TypeError(f"expected a list, got {values!r}")
    return tuple(_text(value) for value in values)
