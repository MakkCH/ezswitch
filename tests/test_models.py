"""Tests for upstream model list helpers."""

from __future__ import annotations

import json

import pytest

from ezswitch.core.models import (
    fetch_provider_models,
    model_list_url,
    model_request_headers,
    normalize_model_payload,
)
from ezswitch.core.provider import Provider


def test_normalize_model_payload_extracts_openai_style_ids() -> None:
    """OpenAI-style payloads are reduced to an ordered model id list."""

    payload = {
        "object": "list",
        "data": [
            {"id": "gpt-4.1"},
            {"id": "o3"},
            {"id": "gpt-4.1"},
            {"name": "fallback-name"},
        ],
    }

    assert normalize_model_payload(payload) == ("gpt-4.1", "o3", "fallback-name")


def test_normalize_model_payload_accepts_simple_string_lists() -> None:
    """String-only payloads are stripped and deduplicated."""

    assert normalize_model_payload([" gpt-4.1 ", "", "o3", "gpt-4.1"]) == (
        "gpt-4.1",
        "o3",
    )


def test_normalize_model_payload_rejects_non_list_shapes() -> None:
    """Unexpected payload roots fail clearly."""

    with pytest.raises(ValueError, match="model payload must contain a list"):
        normalize_model_payload({"data": {"id": "gpt-4.1"}})


def test_fetch_provider_models_sets_user_agent(monkeypatch) -> None:
    """Model sync sends an explicit user agent for providers that block urllib defaults."""

    provider = Provider(
        name="demo",
        base_url="https://example.com/v1",
        api_key="secret",
    )

    class FakeResponse:
        def __enter__(self) -> "FakeResponse":
            return self

        def __exit__(self, exc_type, exc, tb) -> None:
            return None

        def read(self) -> bytes:
            return json.dumps({"data": [{"id": "gpt-4.1"}]}).encode("utf-8")

    def fake_urlopen(request, timeout):
        assert request.full_url == "https://example.com/v1/models"
        assert request.get_header("Authorization") == "Bearer secret"
        assert request.get_header("Accept") == "application/json"
        assert request.get_header("User-agent") == "ezswitch/0.1"
        assert timeout == 10
        return FakeResponse()

    monkeypatch.setattr("ezswitch.core.models.urlopen", fake_urlopen)

    assert fetch_provider_models(provider) == ("gpt-4.1",)


def test_model_list_url_accepts_explicit_models_endpoint() -> None:
    """Providers can store the exact upstream models URL instead of path guessing."""

    provider = Provider(
        name="deepseek",
        base_url="https://api.deepseek.com",
        models_url="https://api.deepseek.com/v1/models",
        api_key="secret",
    )

    assert model_list_url(provider) == "https://api.deepseek.com/v1/models"


def test_model_list_url_does_not_double_append_models() -> None:
    """A base URL that already points at /models is used directly."""

    provider = Provider(
        name="demo",
        base_url="https://example.com/v1/models",
        api_key="secret",
    )

    assert model_list_url(provider) == "https://example.com/v1/models"


def test_model_list_url_uses_root_v1_models_for_non_versioned_paths() -> None:
    """Non-versioned API base URLs normalize to the canonical /v1/models endpoint."""

    provider = Provider(
        name="deepseek",
        base_url="https://api.deepseek.com/anthropic",
        api_key="secret",
    )

    assert model_list_url(provider) == "https://api.deepseek.com/v1/models"


def test_model_request_headers_use_bearer_for_models() -> None:
    """Model discovery uses the OpenAI-compatible Bearer auth shape."""

    provider = Provider(
        name="deepseek",
        base_url="https://api.deepseek.com/anthropic",
        api_key="secret",
    )

    headers = model_request_headers(provider, "https://api.deepseek.com/v1/models")

    assert headers["Authorization"] == "Bearer secret"
    assert headers["Accept"] == "application/json"
    assert headers["User-Agent"] == "ezswitch/0.1"


def test_model_request_headers_ignore_custom_header_overrides() -> None:
    """Model sync keeps auth predictable even when app switching uses other headers."""

    provider = Provider(
        name="custom",
        base_url="https://example.com/v1",
        api_key_header="x-api-key",
        api_key="secret",
    )

    headers = model_request_headers(provider, "https://example.com/v1/models")

    assert headers["Authorization"] == "Bearer secret"
    assert "x-api-key" not in headers
