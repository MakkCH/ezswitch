"""Tests for app plugin discovery."""

from __future__ import annotations

from pathlib import Path

import ezswitch.core.config as config
from ezswitch.core.plugins import AppPlugin, discover_apps, load_module


def test_user_plugin_overrides_builtin(monkeypatch, tmp_path) -> None:
    """User app names overwrite builtin app names."""

    config_home = tmp_path / "config"
    user_apps = config_home / "apps"
    user_apps.mkdir(parents=True)
    (user_apps / "codex.py").write_text(
        "from ezswitch.core.plugins import AppPlugin\n\n"
        "class UserCodex(AppPlugin):\n"
        "    display_name = 'User Codex'\n"
        "    description = 'override'\n\n"
        "    def switch(self, provider):\n"
        "        pass\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(config, "config_home", config_home)
    monkeypatch.setattr(config, "user_apps_dir", user_apps)

    apps = discover_apps()
    assert set(apps) >= {"codex"}
    assert apps["codex"].display_name == "User Codex"
    assert apps["codex"].description == "override"


def test_plugin_loader_does_not_inject_editor_globals(tmp_path) -> None:
    """Plugins must import the API they use explicitly."""

    plugin = tmp_path / "plugin.py"
    plugin.write_text(
        "injected = {\n"
        "    'Provider': 'Provider' in globals(),\n"
        "    'json_editor': 'json_editor' in globals(),\n"
        "    'toml_editor': 'toml_editor' in globals(),\n"
        "    'yaml_editor': 'yaml_editor' in globals(),\n"
        "}\n",
        encoding="utf-8",
    )

    module = load_module(plugin, "_ezswitch_test_no_injection")

    assert module.injected == {
        "Provider": False,
        "json_editor": False,
        "toml_editor": False,
        "yaml_editor": False,
    }


def test_plugin_install_status_checks_required_cli_and_paths(
    monkeypatch, tmp_path
) -> None:
    """Plugins can declare local install requirements for switch availability."""

    required_path = tmp_path / "installed"
    required_path.mkdir()

    class DemoPlugin(AppPlugin):
        requires_cli = ("demo-cli",)
        requires_path = (str(required_path),)

        def switch(self, provider):
            pass

    monkeypatch.setattr("ezswitch.core.plugins.shutil.which", lambda command: command)

    assert DemoPlugin("demo", Path("demo.py")).is_install is True

    required_path.rmdir()

    assert DemoPlugin("demo", Path("demo.py")).is_install is False
