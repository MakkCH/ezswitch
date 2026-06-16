"""Tests for the Claude Code app plugin."""

from __future__ import annotations

import json

from ezswitch.apps import claude
from ezswitch.core.provider import Provider


def test_claude_switch_updates_settings_json(monkeypatch, tmp_path) -> None:
    """Claude switch updates standard JSON settings and preserves unrelated keys."""

    settings = tmp_path / "settings.json"
    settings.write_text(
        json.dumps(
            {
                "env": {
                    "ANTHROPIC_BASE_URL": "https://old.example",
                    "ANTHROPIC_AUTH_TOKEN": "old-key",
                    "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
                },
                "model": "old-model",
                "tui": "default",
                "verbose": True,
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(claude, "SETTINGS_PATH", settings)

    claude.Claude("claude", settings).switch(
        Provider(
            name="routeai",
            base_url="https://api.routeai.cc",
            api_key="new-key",
            model="claude-opus-4-6",
        )
    )

    data = json.loads(settings.read_text(encoding="utf-8"))

    assert data["env"] == {
        "ANTHROPIC_BASE_URL": "https://api.routeai.cc",
        "ANTHROPIC_AUTH_TOKEN": "new-key",
        "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
    }
    assert data["model"] == "claude-opus-4-6"
    assert data["tui"] == "default"
    assert data["verbose"] is True


def test_claude_switch_keeps_existing_model_when_provider_model_is_empty(
    monkeypatch, tmp_path
) -> None:
    """Provider model is optional and should not clear Claude's current model."""

    settings = tmp_path / "settings.json"
    settings.write_text(
        json.dumps(
            {
                "env": {},
                "model": "current-model",
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(claude, "SETTINGS_PATH", settings)

    claude.Claude("claude", settings).switch(
        Provider(
            name="routeai",
            base_url="https://api.routeai.cc",
            api_key="new-key",
        )
    )

    data = json.loads(settings.read_text(encoding="utf-8"))

    assert data["env"]["ANTHROPIC_BASE_URL"] == "https://api.routeai.cc"
    assert data["env"]["ANTHROPIC_AUTH_TOKEN"] == "new-key"
    assert data["model"] == "current-model"
