from __future__ import annotations

from pathlib import Path

import pytest

from rack_power_csv.settings import SettingsError, describe, load_settings


def test_valid_file_loads(write_settings, settings_tables):
    settings = load_settings(write_settings(settings_tables))

    assert settings.portal.base_url == settings_tables["portal"]["base_url"]
    assert settings.portal.max_attempts == 3
    assert settings.portal.request_timeout_seconds == 10.0
    assert isinstance(settings.portal.request_timeout_seconds, float)


def test_relative_paths_resolve_against_the_settings_directory(write_settings, settings_tables):
    path = write_settings(settings_tables)
    settings = load_settings(path)

    assert settings.paths.topology_file == path.parent / "topology.json"
    assert settings.paths.output_root == path.parent.parent / "data"
    assert settings.auth.state_dir == path.parent / "state"


def test_home_and_absolute_paths_are_kept(write_settings, settings_tables, tmp_path):
    settings_tables["auth"]["state_dir"] = "~/somewhere"
    settings_tables["paths"]["output_root"] = str(tmp_path / "elsewhere")
    settings = load_settings(write_settings(settings_tables))

    assert settings.auth.state_dir == Path.home() / "somewhere"
    assert settings.paths.output_root == tmp_path / "elsewhere"


def test_missing_file_is_reported(tmp_path):
    with pytest.raises(SettingsError, match="not found"):
        load_settings(tmp_path / "absent.toml")


def test_invalid_toml_is_reported(tmp_path):
    path = tmp_path / "settings.toml"
    path.write_text("[portal\n")
    with pytest.raises(SettingsError, match="not valid TOML"):
        load_settings(path)


@pytest.mark.parametrize(
    ("table", "key"),
    [("portal", "max_attempts"), ("auth", "state_dir"), ("paths", "output_root")],
)
def test_missing_key_is_named(write_settings, settings_tables, table, key):
    del settings_tables[table][key]
    with pytest.raises(SettingsError, match=rf"missing setting: {table}\.{key}"):
        load_settings(write_settings(settings_tables))


def test_missing_table_is_named(write_settings, settings_tables):
    del settings_tables["auth"]
    with pytest.raises(SettingsError, match="missing setting: auth"):
        load_settings(write_settings(settings_tables))


def test_unknown_key_is_named(write_settings, settings_tables):
    settings_tables["portal"]["rows"] = "anything"
    with pytest.raises(SettingsError, match=r"unknown setting: portal\.rows"):
        load_settings(write_settings(settings_tables))


def test_unknown_table_is_named(write_settings, settings_tables):
    settings_tables["topology"] = {"anything": 1}
    with pytest.raises(SettingsError, match="unknown setting: topology"):
        load_settings(write_settings(settings_tables))


@pytest.mark.parametrize(
    ("table", "key", "value"),
    [
        ("portal", "max_attempts", "three"),
        ("portal", "max_attempts", 2.5),
        ("portal", "max_attempts", True),
        ("portal", "request_pause_seconds", "slow"),
        ("portal", "base_url", 7),
        ("paths", "output_root", 7),
    ],
)
def test_wrong_type_is_named(write_settings, settings_tables, table, key, value):
    settings_tables[table][key] = value
    with pytest.raises(SettingsError, match=rf"{table}\.{key}: expected"):
        load_settings(write_settings(settings_tables))


@pytest.mark.parametrize(
    ("table", "key", "value"),
    [
        ("portal", "base_url", "ftp://portal.example.test/"),
        ("portal", "request_pause_seconds", -1),
        ("portal", "request_timeout_seconds", 0),
        ("portal", "max_attempts", 0),
        ("portal", "retry_backoff_seconds", -1),
        ("auth", "login_timeout_seconds", 0),
    ],
)
def test_out_of_range_value_is_named(write_settings, settings_tables, table, key, value):
    settings_tables[table][key] = value
    with pytest.raises(SettingsError, match=rf"{table}\.{key}"):
        load_settings(write_settings(settings_tables))


def test_describe_is_json_ready(settings):
    described = describe(settings)

    assert described["portal"]["max_attempts"] == 3
    assert described["paths"]["output_root"] == str(settings.paths.output_root)
