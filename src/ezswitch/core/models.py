"""Helpers for loading provider model lists from upstream APIs."""

from __future__ import annotations

import json
from collections.abc import Iterable
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit, urlunsplit
from urllib.request import Request, urlopen

from ezswitch.core.provider import Provider


def fetch_provider_models(provider: Provider) -> tuple[str, ...]:
    """Fetch and normalize model ids from the provider's models endpoint."""

    url = model_list_url(provider)
    request = Request(
        url,
        headers=model_request_headers(provider, url),
    )
    try:
        with urlopen(request, timeout=10) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise ValueError(f"failed to sync models from {url}") from exc

    return normalize_model_payload(payload)


def model_list_url(provider: Provider) -> str:
    """Return the explicit models endpoint used for model sync."""

    explicit_url = clean_string(provider.get("models_url"))
    if explicit_url is not None:
        return explicit_url
    parsed = urlsplit(provider.base_url.strip())
    segments = [segment for segment in parsed.path.split("/") if segment]
    if "v1" in segments:
        version_index = segments.index("v1")
        path = "/" + "/".join([*segments[: version_index + 1], "models"])
    else:
        path = "/v1/models"
    return urlunsplit((parsed.scheme, parsed.netloc, path, "", ""))


def model_request_headers(provider: Provider, _url: str) -> dict[str, str]:
    """Build headers for model endpoints, which use Bearer auth here."""

    return {
        "Accept": "application/json",
        "User-Agent": "ezswitch/0.1",
        "Authorization": f"Bearer {provider.api_key}",
    }


def normalize_model_payload(payload: object) -> tuple[str, ...]:
    """Extract an ordered, de-duplicated model id list from common API payloads."""

    items: object
    if isinstance(payload, dict):
        items = payload.get("data", payload.get("models", payload))
    else:
        items = payload

    if not isinstance(items, Iterable) or isinstance(items, (str, bytes, dict)):
        raise ValueError("model payload must contain a list of models")

    models: list[str] = []
    seen: set[str] = set()
    for item in items:
        model = extract_model_name(item)
        if model is None or model in seen:
            continue
        seen.add(model)
        models.append(model)
    return tuple(models)


def extract_model_name(item: object) -> str | None:
    """Extract a model name from a list item."""

    if isinstance(item, str):
        model = item.strip()
        return model or None
    if not isinstance(item, dict):
        return None
    for key in ("id", "name", "model"):
        value = item.get(key)
        if isinstance(value, str):
            model = value.strip()
            if model:
                return model
    return None


def clean_string(value: object) -> str | None:
    """Return a stripped string or ``None`` for non-string/blank values."""

    if not isinstance(value, str):
        return None
    value = value.strip()
    return value or None
