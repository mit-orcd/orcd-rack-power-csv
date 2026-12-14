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
from rack_power_csv.portal import protocol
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
    """Every module ``path`` imports, as full dotted names."""
    modules: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            modules.add(node.module)
    return modules


def files_importing(module: str) -> set[str]:
    """Source files that import ``module`` or anything inside it."""
    return {
        str(path.relative_to(SOURCE))
        for path in source_files()
        if any(name == module or name.startswith(module + ".") for name in imported_modules(path))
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


def test_shipped_settings_file_names_no_real_portal():
    base_url = load_settings(REPO / "config" / "settings.toml").portal.base_url

    assert base_url == "https://PORTAL_PATH", "the real address belongs in settings.local.toml"


def test_local_settings_file_is_ignored_by_git():
    assert "config/settings.local.toml" in (REPO / ".gitignore").read_text().splitlines()


def test_shipped_state_directory_is_ignored_by_git():
    state_dir = load_settings(REPO / "config" / "settings.toml").auth.state_dir
    ignored = (REPO / ".gitignore").read_text().splitlines()

    assert state_dir.relative_to(REPO).as_posix() + "/" in ignored


def test_shipped_topology_file_is_ignored_by_git():
    topology_file = load_settings(REPO / "config" / "settings.toml").paths.topology_file
    ignored = (REPO / ".gitignore").read_text().splitlines()

    assert topology_file.relative_to(REPO).as_posix() in ignored


def test_column_names_are_written_only_in_the_schema():
    distinctive = {name for name in (*schema.RACK_COLUMNS, *schema.SUMMARY_COLUMNS) if "_" in name}

    assert files_containing_literal(distinctive) == {"schema.py"}


def test_only_the_settings_module_reads_toml():
    assert files_importing("tomllib") == {"settings.py"}


def test_only_the_session_module_imports_playwright():
    assert files_importing("playwright") == {"portal/session.py"}


def test_topology_file_fields_are_written_only_in_the_topology_module():
    assert files_containing_literal({"schema_version", "generated_at_utc"}) == {"topology.py"}


def test_only_the_command_line_opens_the_browser_session():
    assert files_importing("rack_power_csv.portal.session") == {"cli.py"}


def test_url_parameter_names_are_written_only_in_the_protocol_module():
    names = {protocol.ROW_PARAM, protocol.POD_PARAM}

    assert files_containing_literal(names) == {"portal/protocol.py"}


def test_session_cookie_names_are_written_only_in_the_protocol_module():
    assert files_containing_literal(set(protocol.SESSION_COOKIES)) == {"portal/protocol.py"}


def test_response_field_names_are_written_only_in_the_parser():
    assert files_containing_literal({"cabinet", "bus_side_idx", "active_power"}) == {
        "portal/parser.py"
    }
