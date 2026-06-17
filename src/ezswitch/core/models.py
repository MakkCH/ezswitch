"""Helpers for loading provider model lists from upstream APIs."""

from __future__ import annotations

import json
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit, urlunsplit
from urllib.request import Request, urlopen

from ezswitch.core.provider import Provider


def fetch_provider_models(provider: Provider) -> tuple[str, ...]:
    """Fetch sorted model ids from the provider's OpenAI-compatible endpoint."""

    for request in build_model_requests(provider):
        try:
            with urlopen(request, timeout=10) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except (HTTPError, URLError, TimeoutError, json.JSONDecodeError):
            continue
        if isinstance(payload, dict) and isinstance(payload.get("data"), list):
            return tuple(
                sorted(
                    dict.fromkeys(
                        model_id.strip()
                        for item in payload["data"]
                        if isinstance(item, dict)
                        and isinstance((model_id := item.get("id")), str)
                        and model_id.strip()
                    )
                )
            )
    raise ValueError("Failed to sync models")


def build_model_requests(provider: Provider) -> tuple[Request, ...]:
    """Build the one or two model-list requests for a provider."""

    urls = [provider.models_url] if provider.models_url else []
    parsed = urlsplit(provider.base_url.strip())
    urls.append(urlunsplit((parsed.scheme, parsed.netloc, "/v1/models", "", "")))
    base_path = parsed.path.rstrip("/")
    if (
        not provider.models_url
        and base_path
        and not base_path.endswith("/v1")
        and not base_path.endswith("/v1/models")
    ):
        urls.append(
            urlunsplit((parsed.scheme, parsed.netloc, f"{base_path}/v1/models", "", ""))
        )
    return tuple(
        Request(
            url,
            headers={
                "Accept": "application/json",
                "User-Agent": "ezswitch/0.1",
                "Authorization": f"Bearer {provider.api_key}",
            },
        )
        for url in dict.fromkeys(urls)
        if url
    )
