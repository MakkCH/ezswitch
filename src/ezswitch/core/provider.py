"""Provider models and loading."""

from __future__ import annotations

import json
from collections.abc import Iterable
from typing import Annotated, Any
from uuid import UUID

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

import ezswitch.core.config as config

RequiredText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
StrippedText = Annotated[str, StringConstraints(strip_whitespace=True)]
ModelName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


def none_if_blank(value: object) -> object:
    return None if isinstance(value, str) and not value.strip() else value


def compact_models(value: object) -> object:
    if value is None:
        return ()
    if not isinstance(value, Iterable) or isinstance(value, str):
        return value
    return tuple(
        dict.fromkeys(
            item.strip()
            for item in value
            if isinstance(item, str) and item.strip()
        )
    )


def valid_uuid(value: str) -> str:
    try:
        UUID(value)
    except ValueError as exc:
        raise ValueError(f"invalid provider id: {value}") from exc
    return value


OptionalText = Annotated[StrippedText | None, BeforeValidator(none_if_blank)]
ModelList = Annotated[tuple[ModelName, ...], BeforeValidator(compact_models)]
ProviderId = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1),
    AfterValidator(valid_uuid),
]
OptionalProviderId = Annotated[ProviderId | None, BeforeValidator(none_if_blank)]


class Provider(BaseModel):
    """A provider configuration passed to an app plugin."""

    model_config = ConfigDict(extra="allow", frozen=True)

    name: RequiredText
    model: OptionalText = None
    model_list: ModelList = Field(default_factory=tuple)
    base_url: RequiredText
    models_url: OptionalText = None
    api_key_header: OptionalText = None
    api_key: RequiredText
    note: OptionalText = None

    def get(self, key: str, default: Any = None) -> Any:
        return self.model_dump(exclude_none=False).get(key, default)


class ProviderConfig(BaseModel):
    """Provider config loaded from ``{app}.providers.json``."""

    name: RequiredText
    active: OptionalProviderId = None
    providers: dict[ProviderId, Provider] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_provider_ids(self) -> "ProviderConfig":
        """Ensure provider ids and the active pointer are valid."""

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
