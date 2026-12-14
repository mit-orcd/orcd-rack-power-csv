"""The documents are part of the product, so they are tested too.

These tests enforce the markdown rules in agent-rules/RULES_FOR_MDR_MARKDOWN.md,
check that links and cited tests exist, and keep real rack names out of the
guides. The two imported rule files in agent-rules/ are exempt.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from conftest import REPO
from test_rules import RACK_NAME_SHAPE

SKIPPED_DIRECTORIES = {
    ".venv",
    ".git",
    "agent-rules",
    "recon",
    "data",
    "state",
    ".pytest_cache",
    ".ruff_cache",
}
FENCE = "~~~"
ALLOWED_FENCE_HINTS = {"", "mermaid"}
LINK = re.compile(r"\]\(([^)\s#]+)(?:#[^)]*)?\)")
CITED_TEST = re.compile(r"`(test_\w+\.py)::([\w:]+)`")
AGENTS_LINE_LIMIT = 120

# Documents that describe the program in general terms must use invented values.
# Plans, the recon record and the history report what was actually observed.
MUST_USE_INVENTED_VALUES = ("README.md", "AGENTS.md", "docs/howto", "docs/reference.md")
MUST_USE_INVENTED_VALUES += ("docs/design.md", "docs/testing.md", "docs/roadmap.md", "evals")


def documents() -> list[Path]:
    found = [
        path
        for path in sorted(REPO.rglob("*.md"))
        if not SKIPPED_DIRECTORIES & set(path.relative_to(REPO).parts)
    ]
    assert found, "no documents found"
    return found


def name(path: Path) -> str:
    return str(path.relative_to(REPO))


def numbered_lines(path: Path) -> list[tuple[int, str]]:
    return list(enumerate(path.read_text().splitlines(), start=1))


def offences(check) -> list[str]:
    """Every ``file:line`` in every document for which ``check`` returns true."""
    return [
        f"{name(path)}:{number}"
        for path in documents()
        for number, line in numbered_lines(path)
        if check(line)
    ]


def test_fences_are_tildes_not_backticks():
    assert offences(lambda line: line.lstrip().startswith("`" * 3)) == []


def test_fences_carry_no_language_hint_except_mermaid():
    def hinted(line: str) -> bool:
        return line.startswith(FENCE) and line[len(FENCE) :].strip() not in ALLOWED_FENCE_HINTS

    assert offences(hinted) == []


def test_no_horizontal_rules():
    assert offences(lambda line: line.strip() in {"---", "***", "___"}) == []


@pytest.mark.parametrize("path", documents(), ids=name)
def test_fenced_blocks_are_well_formed(path):
    """No line starting with # inside a fence, fences closed, and prose between two fences."""
    inside = False
    just_closed = False
    for number, line in numbered_lines(path):
        where = f"{name(path)}:{number}"
        if line.startswith(FENCE):
            assert inside or not just_closed, f"{where}: two fences with no prose between them"
            inside = not inside
            just_closed = not inside
        elif inside:
            assert not line.startswith("#"), f"{where}: a line starting with # inside a fence"
        elif line.strip():
            just_closed = False
    assert not inside, f"{name(path)}: a fence is never closed"


@pytest.mark.parametrize("path", documents(), ids=name)
def test_relative_links_point_at_something(path):
    broken = [
        target
        for target in LINK.findall(path.read_text())
        if "://" not in target and not target.startswith("mailto:")
        if not (path.parent / target).exists()
    ]

    assert broken == []


def test_every_plan_is_listed_in_the_index():
    plans = REPO / "docs" / "plans"
    index = (plans / "README.md").read_text()
    unlisted = [p.name for p in sorted(plans.glob("2*.md")) if f"]({p.name})" not in index]

    assert unlisted == []


def test_tests_cited_in_documents_exist():
    missing = []
    for path in documents():
        for file_name, test_path in CITED_TEST.findall(path.read_text()):
            source = REPO / "tests" / file_name
            names = test_path.split("::")
            text = source.read_text() if source.exists() else ""
            if not all(re.search(rf"\b(def|class) {part}\b", text) for part in names):
                missing.append(f"{name(path)}: {file_name}::{test_path}")

    assert missing == []


def test_general_documents_use_invented_rack_names():
    general = [path for path in documents() if name(path).startswith(MUST_USE_INVENTED_VALUES)]
    offenders = [name(path) for path in general if RACK_NAME_SHAPE.search(path.read_text())]

    assert general
    assert offenders == []


def test_agents_file_stays_short():
    lines = len((REPO / "AGENTS.md").read_text().splitlines())

    assert lines <= AGENTS_LINE_LIMIT, f"AGENTS.md has {lines} lines; move detail into docs/"
