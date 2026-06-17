"""Tests for upstream model list helpers."""

from __future__ import annotations

import json

import pytest

from ezswitch.core.models import build_model_requests, fetch_provider_models
from ezswitch.core.provider import Provider


class FakeResponse:
    def __init__(self, payload: object) -> None:
        self.payload = payload

    def __enter__(self) -> FakeResponse:
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        return None

    def read(self) -> bytes:
        return json.dumps(self.payload).encode("utf-8")


def test_build_model_requests_uses_root_and_base_path_fallback() -> None:
    """OpenRouter-style base URLs try both likely model endpoints."""

    provider = Provider(
        name="openrouter",
        base_url="https://openrouter.ai/api/",
        api_key="secret",
    )

    requests = build_model_requests(provider)

    assert [request.full_url for request in requests] == [
        "https://openrouter.ai/v1/models",
        "https://openrouter.ai/api/v1/models",
    ]
    assert requests[0].get_header("Authorization") == "Bearer secret"


def test_fetch_provider_models_reads_data_ids(monkeypatch) -> None:
    """Model sync reads data -> id payloads and de-duplicates ids."""

    provider = Provider(
        name="deepseek",
        base_url="https://api.deepseek.com/anthropic",
        api_key="secret",
    )
    requested_urls = []

    def fake_urlopen(request, timeout):
        requested_urls.append(request.full_url)
        assert timeout == 10
        return FakeResponse(
            {
                "object": "list",
                "data": [
                    {"id": "deepseek-v4-pro"},
                    {"id": "deepseek-v4-flash"},
                    {"id": "deepseek-v4-flash"},
                ],
            }
        )

    monkeypatch.setattr("ezswitch.core.models.urlopen", fake_urlopen)

    assert fetch_provider_models(provider) == ("deepseek-v4-flash", "deepseek-v4-pro")
    assert requested_urls == ["https://api.deepseek.com/v1/models"]


def test_fetch_provider_models_tries_second_request(monkeypatch) -> None:
    """Model sync falls back to the base-path URL when the root URL fails."""

    provider = Provider(
        name="openrouter",
        base_url="https://openrouter.ai/api/",
        api_key="secret",
    )
    requested_urls = []

    def fake_urlopen(request, **kwargs):
        requested_urls.append(request.full_url)
        if request.full_url == "https://openrouter.ai/v1/models":
            raise TimeoutError
        assert kwargs["timeout"] == 10
        return FakeResponse({"data": [{"id": "openai/gpt-4.1"}]})

    monkeypatch.setattr("ezswitch.core.models.urlopen", fake_urlopen)

    assert fetch_provider_models(provider) == ("openai/gpt-4.1",)
    assert requested_urls == [
        "https://openrouter.ai/v1/models",
        "https://openrouter.ai/api/v1/models",
    ]


def test_fetch_provider_models_uses_simple_failure_message(monkeypatch) -> None:
    """Model sync reports one simple failure after all attempts fail."""

    provider = Provider(
        name="openrouter",
        base_url="https://openrouter.ai/api/",
        api_key="secret",
    )

    def fake_urlopen(_request, **kwargs):
        assert kwargs["timeout"] == 10
        raise TimeoutError

    monkeypatch.setattr("ezswitch.core.models.urlopen", fake_urlopen)

    with pytest.raises(ValueError, match="^Failed to sync models$"):
        fetch_provider_models(provider)
