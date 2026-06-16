"""Provider models and loading."""

from __future__ import annotations

import json
from collections.abc import Iterable
from uuid import UUID
from typing import Annotated, Any, Optional

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

import ezswitch.core.config as config

RequiredText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
StrippedText = Annotated[str, StringConstraints(strip_whitespace=True)]
ModelName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
ProviderId = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class Provider(BaseModel):
    """A provider configuration passed to an app plugin."""

    model_config = ConfigDict(extra="allow", frozen=True)

    name: RequiredText
    model: Optional[StrippedText] = None
    model_list: tuple[ModelName, ...] = Field(default_factory=tuple)
    base_url: RequiredText
    models_url: Optional[StrippedText] = None
    api_key_header: Optional[StrippedText] = None
    api_key: RequiredText
    note: Optional[StrippedText] = None

    @field_validator("model_list", mode="before")
    @classmethod
    def normalize_model_list(cls, value: object) -> tuple[str, ...]:
        """Normalize model lists by stripping blanks and deduplicating in order."""

        if value is None:
            return ()
        if not isinstance(value, Iterable) or isinstance(value, str):
            return value  # type: ignore[return-value]
        models: list[str] = []
        seen: set[str] = set()
        for item in value:
            if not isinstance(item, str):
                continue
            model = item.strip()
            if not model or model in seen:
                continue
            seen.add(model)
            models.append(model)
        return tuple(models)

    @field_validator("model", "models_url", "api_key_header", "note", mode="after")
    @classmethod
    def blank_optional_text(cls, value: Optional[str]) -> Optional[str]:
        """Normalize blank optional strings to ``None``."""

        return value or None

    def get(self, key: str, default: Any = None) -> Any:
        """Return a provider field by name."""

        return self.model_dump(exclude_none=False).get(key, default)


class ProviderConfig(BaseModel):
    """Provider config loaded from ``{app}.providers.json``."""

    name: RequiredText
    active: Optional[ProviderId] = None
    providers: dict[ProviderId, Provider] = Field(default_factory=dict)

    @field_validator("active", mode="after")
    @classmethod
    def blank_active(cls, value: Optional[str]) -> Optional[str]:
        """Normalize blank active values to ``None``."""

        return value or None

    @model_validator(mode="after")
    def validate_provider_ids(self) -> "ProviderConfig":
        """Ensure provider ids and the active pointer are valid."""

        for provider_id in self.providers:
            try:
                UUID(provider_id)
            except ValueError as exc:
                raise ValueError(f"invalid provider id: {provider_id}") from exc
        if self.active is not None and self.active not in self.providers:
            raise ValueError(f"active provider not found: {self.active}")
        return self


def load_provider_config(app_name: str) -> ProviderConfig:
    """Load the full provider config for an app."""

    path = config.config_home / f"{app_name}.providers.json"
    if not path.exists():
        return ProviderConfig(name=app_name)
    data = json.loads(path.read_text(encoding="utf-8"))
    return ProviderConfig.model_validate(data)


def load_providers(app_name: str) -> dict[str, Provider]:
    """Load providers for an app and index them by id."""

    return load_provider_config(app_name).providers


def save_providers(
    app_name: str,
    providers: dict[str, Provider],
    active: str | None = None,
) -> None:
    """Write providers for an app as a provider config object."""

    path = config.config_home / f"{app_name}.providers.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    active = active if active in providers else None
    provider_data = {
        provider_id: provider.model_dump(exclude_none=True)
        for provider_id, provider in sorted(
            providers.items(), key=lambda item: item[1].name.lower()
        )
    }
    data = {
        "name": app_name,
        "active": active,
        "providers": provider_data,
    }
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
