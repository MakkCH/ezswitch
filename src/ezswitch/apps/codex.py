"""Builtin Codex app plugin."""

from __future__ import annotations

from ezswitch import Provider
from ezswitch.core.editors import json_editor, toml_editor

__name__ = "Codex"
__description__ = "OpenAI Codex CLI configuration"


def switch(provider: Provider) -> None:
    """Switch Codex to the selected provider."""

    config = toml_editor("~/.codex/config.toml")
    config.update("model", provider.model)
    config.update("model_providers.custom.name", provider.name)
    config.update("model_providers.custom.base_url", provider.base_url)
    config.update("model_providers.custom.wire_api", "responses")
    config.update("model_providers.custom.experimental_bearer_token", provider.api_key)
    config.update("model_providers.custom.requires_openai_auth", True)

    auth = json_editor("~/.codex/auth.json")
    auth.update("auth_mode", "apikey")
