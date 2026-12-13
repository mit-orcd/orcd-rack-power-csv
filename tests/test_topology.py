from __future__ import annotations

import json

import pytest
from builders import make_topology

from rack_power_csv.model import PodKey
from rack_power_csv.topology import (
    TopologyError,
    TopologyNotFound,
    checksum,
    describe_changes,
    load_topology,
    save_topology,
)

ROWS, PODS = ["91", "92"], ["X", "Y"]
RACKS = {PodKey("91", "X"): ["rack-1", "rack-2"], PodKey("92", "X"): ["rack-9"]}


@pytest.fixture
def topology():
    return make_topology(ROWS, PODS, RACKS)


@pytest.fixture
def path(tmp_path):
    return tmp_path / "config" / "topology.json"


def edited(path, change) -> None:
    document = json.loads(path.read_text())
    change(document)
    path.write_text(json.dumps(document))


def test_every_advertised_pair_is_listed_including_empty_ones(topology):
    assert [(p.key.row, p.key.pod, len(p.racks)) for p in topology.pods] == [
        ("91", "X", 2),
        ("91", "Y", 0),
        ("92", "X", 1),
        ("92", "Y", 0),
    ]
    assert [p.key for p in topology.populated] == [PodKey("91", "X"), PodKey("92", "X")]
    assert topology.rack_count == 3


def test_save_then_load_gives_the_same_topology(topology, path):
    save_topology(topology, path)

    assert load_topology(path) == topology


def test_file_is_stable_and_diff_friendly(topology, path):
    save_topology(topology, path)
    first = path.read_bytes()
    save_topology(load_topology(path), path)
    text = path.read_text()

    assert path.read_bytes() == first
    assert text.endswith("}\n")
    assert json.dumps(json.loads(text), indent=2, sort_keys=True) + "\n" == text
    assert '      "racks": [\n        "rack-1",\n        "rack-2"\n      ]' in text
    assert not list(path.parent.glob(".*")), "no temporary file is left behind"


def test_missing_file_is_its_own_error(path):
    with pytest.raises(TopologyNotFound):
        load_topology(path)


def test_checksum_follows_the_content(topology, path):
    save_topology(topology, path)
    before = checksum(path)
    save_topology(make_topology(ROWS, PODS, {}), path)

    assert len(before) == 64
    assert checksum(path) != before


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda d: d.update(schema_version=2), "schema version 2 is not supported"),
        (lambda d: d.pop("advertised"), "not a valid topology file"),
        (lambda d: d.update(generated_at_utc="yesterday"), "not a valid topology file"),
        (lambda d: d.update(base_url=7), "not a valid topology file"),
        (lambda d: d["pods"][0].update(racks="rack-1"), "not a valid topology file"),
        (lambda d: d["pods"].pop(), "do not match the advertised rows and pods"),
        (lambda d: d["pods"][0].update(row="99"), "do not match the advertised rows and pods"),
        (lambda d: d["pods"][0].update(racks=["rack-1", "rack-1"]), "repeated or empty rack"),
    ],
)
def test_invalid_files_are_rejected(topology, path, change, message):
    save_topology(topology, path)
    edited(path, change)

    with pytest.raises(TopologyError, match=message):
        load_topology(path)


def test_text_that_is_not_json_is_rejected(path):
    path.parent.mkdir()
    path.write_text("{")

    with pytest.raises(TopologyError, match="not valid JSON"):
        load_topology(path)


class TestChanges:
    def test_first_topology(self, topology):
        assert describe_changes(None, topology) == (
            "new topology: 4 row and pod pairs, 2 with racks, 3 racks",
        )

    def test_identical_content_is_no_change_whenever_it_was_generated(self, topology):
        later = make_topology(ROWS, PODS, RACKS, generated_at=topology.generated_at.replace(day=2))

        assert describe_changes(topology, later) == ()

    def test_racks_added_and_removed(self, topology):
        racks = {PodKey("91", "X"): ["rack-2", "rack-3"], PodKey("92", "X"): ["rack-9"]}

        assert describe_changes(topology, make_topology(ROWS, PODS, racks)) == (
            "row 91 pod X: rack added: rack-3",
            "row 91 pod X: rack removed: rack-1",
        )

    def test_first_rack_in_a_previously_empty_pair(self, topology):
        racks = {**RACKS, PodKey("92", "Y"): ["rack-7"]}

        assert describe_changes(topology, make_topology(ROWS, PODS, racks)) == (
            "row 92 pod Y: rack added: rack-7",
        )

    def test_rows_and_pods_added_and_removed(self, topology):
        racks = {**RACKS, PodKey("93", "X"): ["rack-5"]}
        new = make_topology(["91", "92", "93"], ["X"], racks)

        assert describe_changes(topology, new) == (
            "row added: 93",
            "pod removed: Y",
            "row 93 pod X: new, with 1 racks",
        )

    def test_portal_address_change(self, topology):
        moved = make_topology(ROWS, PODS, RACKS, base_url="https://other.example.test/pod/")

        assert describe_changes(topology, moved) == (
            f"portal address changed from {topology.base_url} to {moved.base_url}",
        )
