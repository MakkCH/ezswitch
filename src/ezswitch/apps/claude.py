"""Builtin Claude Code app plugin."""

from __future__ import annotations

from pathlib import Path

from ezswitch import Provider
from ezswitch.core.editors import json_editor

__name__ = "Claude Code"
__description__ = "Claude Code settings.json configuration"
SETTINGS_PATH = Path("~/.claude/settings.json").expanduser()


def switch(provider: Provider) -> None:
    """Switch Claude Code to the selected provider."""

    settings = json_editor(SETTINGS_PATH)
    settings.update("model", provider.model)
    settings.update("env.ANTHROPIC_BASE_URL", provider.base_url)
    settings.update("env.ANTHROPIC_AUTH_TOKEN", provider.api_key)
