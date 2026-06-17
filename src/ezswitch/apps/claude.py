"""Builtin Claude Code app plugin."""

from __future__ import annotations

from pathlib import Path

from ezswitch import Provider
from ezswitch.core.editors import JsonEditor
from ezswitch.core.plugins import AppPlugin

SETTINGS_PATH = Path("~/.claude/settings.json").expanduser()


class Claude(AppPlugin):
    """Switch Claude Code's settings.json provider fields."""

    display_name = "Claude Code"
    description = "Claude Code settings.json configuration"
    requires_cli = ("claude",)
    requires_path = ("~/.claude",)

    def switch(self, provider: Provider) -> None:
        settings = JsonEditor(SETTINGS_PATH)
        settings.update("model", provider.model)
        settings.update("env.ANTHROPIC_BASE_URL", provider.base_url)
        settings.update("env.ANTHROPIC_AUTH_TOKEN", provider.api_key)
