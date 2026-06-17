"""Tests for provider parsing."""

from __future__ import annotations

import json

import ezswitch.core.config as config
import pytest
from pydantic import ValidationError

from ezswitch.core.provider import (
    Provider,
    load_provider_config,
    load_providers,
    save_providers,
)

FAST_ID = "11111111-1111-4111-8111-111111111111"
SLOW_ID = "22222222-2222-4222-8222-222222222222"


def test_provider_model_is_optional() -> None:
    """Provider accepts optional fields and preserves extras."""

    provider = Provider.model_validate(
        {
            "name": "openrouter",
            "base_url": "https://example.com",
            "api_key": "key",
            "note": "cheap",
            "region": "global",
        }
    )

    assert provider.name == "openrouter"
    assert provider.model is None
    assert provider.model_list == ()
    assert provider.note == "cheap"
    assert provider.get("region") == "global"


def test_initialize_creates_config_home_and_provider_files(
    monkeypatch, tmp_path
) -> None:
    """Config initialization creates directories and empty app provider files."""

    config_home = tmp_path / "config"
    monkeypatch.setattr(config, "config_home", config_home)
    monkeypatch.setattr(config, "user_apps_dir", config_home / "apps")

    config.initialize(("codex", "claude"))

    assert config_home.is_dir()
    assert (config_home / "apps").is_dir()
    assert json.loads((config_home / "codex.providers.json").read_text()) == {
        "name": "codex",
        "active": None,
        "providers": {},
    }
    assert json.loads((config_home / "claude.providers.json").read_text()) == {
        "name": "claude",
        "active": None,
        "providers": {},
    }

    (config_home / "codex.providers.json").write_text("kept\n", encoding="utf-8")
    config.initialize(("codex",))

    assert (config_home / "codex.providers.json").read_text(
        encoding="utf-8"
    ) == "kept\n"


def test_provider_normalizes_model_list() -> None:
    """Provider model lists are stripped, deduplicated, and blank-safe."""

    provider = Provider.model_validate(
        {
            "name": "openrouter",
            "base_url": "https://example.com",
            "api_key": "key",
            "model_list": [" gpt-4.1 ", "", "gpt-4.1", " o3 "],
        }
    )

    assert provider.model_list == ("gpt-4.1", "o3")


def test_provider_requires_base_url() -> None:
    """Provider requires name, base_url, and api_key."""

    with pytest.raises(ValidationError):
        Provider.model_validate({})


def test_provider_strips_required_fields_and_provider_names(
    monkeypatch, tmp_path
) -> None:
    """Provider names, base URLs, and API keys are stripped at validation time."""

    config_home = tmp_path / "config"
    config_home.mkdir()
    (config_home / "codex.providers.json").write_text(
        json.dumps(
            {
                "name": "codex",
                "active": f" {FAST_ID} ",
                "providers": {
                    FAST_ID: {
                        "name": " fast ",
                        "base_url": "  https://fast.example  ",
                        "api_key": "  key  ",
                        "model": "  gpt  ",
                        "model_list": ["  gpt  ", " gpt-mini "],
                        "note": "  cheap  ",
                    }
                },
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(config, "config_home", config_home)

    provider = load_providers("codex")[FAST_ID]

    assert provider.name == "fast"
    assert provider.base_url == "https://fast.example"
    assert provider.api_key == "key"
    assert provider.model == "gpt"
    assert provider.model_list == ("gpt", "gpt-mini")
    assert provider.note == "cheap"
    assert load_provider_config("codex").active == FAST_ID


def test_load_providers_returns_mapping(monkeypatch, tmp_path) -> None:
    """Provider config objects are loaded as O(1) mappings."""

    config_home = tmp_path / "config"
    config_home.mkdir()
    (config_home / "codex.providers.json").write_text(
        json.dumps(
            {
                "name": "codex",
                "active": FAST_ID,
                "providers": {
                    FAST_ID: {
                        "name": "fast",
                        "base_url": "https://fast.example",
                        "api_key": "key",
                        "model": "gpt",
                        "model_list": ["gpt", "gpt-mini"],
                    }
                },
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(config, "config_home", config_home)

    providers = load_providers("codex")

    assert providers[FAST_ID].name == "fast"
    assert providers[FAST_ID].model == "gpt"
    assert providers[FAST_ID].model_list == ("gpt", "gpt-mini")
    assert providers[FAST_ID].base_url == "https://fast.example"


def test_save_providers_writes_config_object(monkeypatch, tmp_path) -> None:
    """Provider mappings are persisted as a provider config object."""

    config_home = tmp_path / "config"
    monkeypatch.setattr(config, "config_home", config_home)

    save_providers(
        "codex",
        {
            FAST_ID: Provider(
                name="fast",
                base_url="https://fast.example",
                api_key="key",
                model="gpt",
                model_list=("gpt", "gpt-mini"),
                note="primary",
            )
        },
        active=FAST_ID,
    )

    assert json.loads((config_home / "codex.providers.json").read_text()) == {
        "name": "codex",
        "active": FAST_ID,
        "providers": {
            FAST_ID: {
                "name": "fast",
                "base_url": "https://fast.example",
                "api_key": "key",
                "model": "gpt",
                "model_list": ["gpt", "gpt-mini"],
                "note": "primary",
            }
        },
    }


def test_load_providers_rejects_invalid_provider_ids(monkeypatch, tmp_path) -> None:
    """Provider ids must be UUID strings."""

    config_home = tmp_path / "config"
    config_home.mkdir()
    (config_home / "codex.providers.json").write_text(
        json.dumps(
            {
                "name": "codex",
                "active": None,
                "providers": {
                    "fast": {
                        "name": "fast",
                        "base_url": "https://a.example",
                        "api_key": "a",
                    },
                },
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(config, "config_home", config_home)

    with pytest.raises(ValidationError, match="invalid provider id"):
        load_providers("codex")


def test_load_provider_config_rejects_missing_active_provider(
    monkeypatch, tmp_path
) -> None:
    """The active provider id must exist in the provider mapping."""

    config_home = tmp_path / "config"
    config_home.mkdir()
    (config_home / "codex.providers.json").write_text(
        json.dumps(
            {
                "name": "codex",
                "active": SLOW_ID,
                "providers": {
                    FAST_ID: {
                        "name": "fast",
                        "base_url": "https://a.example",
                        "api_key": "a",
                    },
                },
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(config, "config_home", config_home)

    with pytest.raises(ValidationError, match="active provider not found"):
        load_provider_config("codex")
