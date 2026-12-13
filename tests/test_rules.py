"""The configuration rules in AGENTS.md, enforced.

These tests read the source tree. They fail when a probed value, a column name
or a file format leaks out of its one home.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

from conftest import REPO, SOURCE

from rack_power_csv import schema
from rack_power_csv.settings import load_settings

RACK_NAME_SHAPE = re.compile(r"R\d+-P[A-Za-z]+-C\d+")


def source_files() -> list[Path]:
    files = sorted(SOURCE.rglob("*.py"))
    assert files, "no source files found"
    return files


def string_literals(path: Path) -> set[str]:
    tree = ast.parse(path.read_text())
    return {
        node.value
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant) and isinstance(node.value, str)
    }


def imported_modules(path: Path) -> set[str]:
    modules: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            modules.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            modules.add(node.module.split(".")[0])
    return modules


def files_importing(module: str) -> set[str]:
    return {
        str(path.relative_to(SOURCE)) for path in source_files() if module in imported_modules(path)
    }


def files_containing_literal(literals: set[str]) -> set[str]:
    return {
        str(path.relative_to(SOURCE)) for path in source_files() if string_literals(path) & literals
    }


def test_no_rack_name_in_source_or_settings():
    checked = [*source_files(), REPO / "config" / "settings.toml"]
    offenders = [str(path) for path in checked if RACK_NAME_SHAPE.search(path.read_text())]

    assert offenders == []


def test_shipped_settings_file_is_valid_and_holds_only_declared_keys():
    load_settings(REPO / "config" / "settings.toml")


def test_column_names_are_written_only_in_the_schema():
    distinctive = {name for name in (*schema.RACK_COLUMNS, *schema.SUMMARY_COLUMNS) if "_" in name}

    assert files_containing_literal(distinctive) == {"schema.py"}


def test_only_the_settings_module_reads_toml():
    assert files_importing("tomllib") == {"settings.py"}


def test_only_the_session_module_imports_playwright():
    assert files_importing("playwright") == {"portal/session.py"}


def test_topology_file_fields_are_written_only_in_the_topology_module():
    assert files_containing_literal({"schema_version", "generated_at_utc"}) == {"topology.py"}
