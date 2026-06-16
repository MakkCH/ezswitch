"""Tests for config editors."""

from __future__ import annotations

import pytest

from ezswitch.core.editors import json_editor, toml_editor, yaml_editor


def test_json_editor_update_skips_none(tmp_path) -> None:
    """Updating with None leaves the existing value untouched."""

    path = tmp_path / "auth.json"
    editor = json_editor(path)

    editor.set("auth_mode", "apikey")
    editor.update("auth_mode", None)

    assert editor.get("auth_mode") == "apikey"


def test_json_editor_uses_stdlib_json_round_trip(tmp_path) -> None:
    """JSON editor writes standard indented JSON."""

    path = tmp_path / "auth.json"
    path.write_text('{"auth_mode": "old", "nested": {"x": 1}}\n', encoding="utf-8")

    json_editor(path).set("auth_mode", "apikey")

    assert (
        path.read_text(encoding="utf-8")
        == '{\n  "auth_mode": "apikey",\n  "nested": {\n    "x": 1\n  }\n}\n'
    )


def test_yaml_editor_preserves_comments(tmp_path) -> None:
    """YAML editor round-trips comments while updating values."""

    path = tmp_path / "config.yaml"
    path.write_text("# hello\nprovider: old\n", encoding="utf-8")

    yaml_editor(path).set("provider", "new")

    assert path.read_text(encoding="utf-8").startswith("# hello\n")
    assert yaml_editor(path).get("provider") == "new"


def test_yaml_editor_preserves_quotes_comments_and_flow_style(tmp_path) -> None:
    """YAML editor keeps comments, quotes, and flow-style siblings."""

    path = tmp_path / "config.yaml"
    path.write_text(
        "# top comment\n"
        'provider: "old" # inline comment\n'
        "nested: {keep: 'yes', count: 1}\n"
        "list: [a, b, c]\n",
        encoding="utf-8",
    )

    yaml_editor(path).set("provider", "new")
    text = path.read_text(encoding="utf-8")

    assert "# top comment" in text
    assert "# inline comment" in text
    assert 'provider: "new"' in text
    assert "nested: {keep: 'yes', count: 1}" in text
    assert "list: [a, b, c]" in text


def test_yaml_editor_rejects_non_mapping_root(tmp_path) -> None:
    """YAML editor fails clearly when the document root is not a mapping."""

    path = tmp_path / "config.yaml"
    path.write_text("- a\n- b\n", encoding="utf-8")

    with pytest.raises(ValueError, match="YAML config must be a mapping"):
        yaml_editor(path).set("provider", "new")


def test_toml_editor_sets_nested_values(tmp_path) -> None:
    """TOML editor creates intermediate tables for dotted selectors."""

    path = tmp_path / "config.toml"
    editor = toml_editor(path)

    editor.set("model_providers.custom.base_url", "https://example.com")

    assert editor.get("model_providers.custom.base_url") == "https://example.com"


def test_toml_editor_preserves_comments_inline_tables_and_spacing(tmp_path) -> None:
    """TOML editor keeps comments and existing inline table style."""

    path = tmp_path / "config.toml"
    path.write_text(
        "# top comment\n"
        'model = "old" # inline comment\n'
        'inline = { keep = "yes", count = 1 }\n'
        "\n"
        "[model_providers.custom]\n"
        'base_url = "https://old.example" # url comment\n',
        encoding="utf-8",
    )

    editor = toml_editor(path)
    editor.set("model", "new")
    editor.set("model_providers.custom.base_url", "https://new.example")
    text = path.read_text(encoding="utf-8")

    assert "# top comment" in text
    assert 'model = "new" # inline comment' in text
    assert 'inline = { keep = "yes", count = 1 }' in text
    assert 'base_url = "https://new.example" # url comment' in text


def test_toml_editor_creates_missing_parents_as_tables(tmp_path) -> None:
    """TOML editor creates real TOML tables for missing nested parents."""

    path = tmp_path / "config.toml"

    toml_editor(path).set("a.b.c", "value")

    assert "[a.b]" in path.read_text(encoding="utf-8")
    assert toml_editor(path).get("a.b.c") == "value"
