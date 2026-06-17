"""Builtin Codex app plugin."""

from __future__ import annotations

from ezswitch import Provider
from ezswitch.core.editors import JsonEditor, TomlEditor
from ezswitch.core.plugins import AppPlugin


class Codex(AppPlugin):
    """Switch Codex CLI config and auth files."""

    display_name = "Codex"
    description = "OpenAI Codex CLI configuration"
    requires_cli = ("codex",)
    requires_path = ("~/.codex",)

    def switch(self, provider: Provider) -> None:
        config = TomlEditor("~/.codex/config.toml")
        config.update("model", provider.model)
        config.update("model_providers.custom.name", provider.name)
        config.update("model_providers.custom.base_url", provider.base_url)
        config.update("model_providers.custom.wire_api", "responses")
        config.update(
            "model_providers.custom.experimental_bearer_token", provider.api_key
        )
        config.update("model_providers.custom.requires_openai_auth", True)

        auth = JsonEditor("~/.codex/auth.json")
        auth.update("auth_mode", "apikey")
