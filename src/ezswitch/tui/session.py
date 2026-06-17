"""State and provider operations for the ezswitch TUI."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from uuid import uuid4

from ezswitch.core.models import fetch_provider_models
import ezswitch.core.config as config
from ezswitch.core.plugins import AppPlugin, discover_apps
from ezswitch.core.provider import (
    Provider,
    load_provider_config,
    save_providers,
)


@dataclass(frozen=True)
class SessionChange:
    """Result of a session operation that the Textual app should display."""

    message: str | None = None
    focus: str | None = None


@dataclass
class ProviderSession:
    """Manage app/provider state independently from Textual widgets."""

    fetch_models: Callable[[Provider], tuple[str, ...]] = fetch_provider_models
    uuid_factory: Callable[[], object] = uuid4
    apps: dict[str, AppPlugin] = field(default_factory=dict)
    providers: dict[str, Provider] = field(default_factory=dict)
    selected_app_name: str | None = None
    selected_provider_id: str | None = None
    active_provider_id: str | None = None
    editing_provider_id: str | None = None

    def reload_apps(self) -> SessionChange:
        """Reload app plugins and select the first app if needed."""

        self.apps = discover_apps()
        config.initialize(self.apps)
        if self.selected_app_name not in self.apps:
            self.selected_app_name = next(iter(sorted(self.apps)), None)
        if self.selected_app_name is None:
            self.providers.clear()
            self.selected_provider_id = None
            self.active_provider_id = None
            return SessionChange("No apps found.")
        return self.select_app(self.selected_app_name)

    def select_app(self, name: str) -> SessionChange:
        """Select an app and load its providers."""

        if name not in self.apps:
            return SessionChange(f"App not found: {name}")
        self.selected_app_name = name
        provider_config = load_provider_config(name)
        self.providers = provider_config.providers
        self.active_provider_id = provider_config.active
        self.selected_provider_id = self.active_provider_id or next(
            iter(self.ordered_provider_ids()), None
        )
        return SessionChange()

    def select_provider(self, provider_id: str) -> SessionChange:
        """Select a provider by id."""

        if provider_id not in self.providers:
            return SessionChange(f"Provider not found: {provider_id}")
        self.selected_provider_id = provider_id
        return SessionChange()

    def select_model(self, model: str) -> SessionChange:
        """Select a model for the current provider."""

        provider = self.selected_provider()
        provider_id = self.selected_provider_id
        if provider is None or provider_id is None:
            return SessionChange()
        if model not in provider.model_list or model == provider.model:
            return SessionChange()
        self.providers[provider_id] = provider.model_copy(update={"model": model})
        self.persist_providers()
        return SessionChange(focus="models")

    def selected_app(self) -> AppPlugin | None:
        """Return the selected app plugin."""

        if self.selected_app_name is None:
            return None
        return self.apps.get(self.selected_app_name)

    def selected_provider(self) -> Provider | None:
        """Return the selected provider."""

        if self.selected_provider_id is None:
            return None
        return self.providers.get(self.selected_provider_id)

    def selected_app_installed(self) -> bool:
        """Return whether the selected app integration can be switched."""

        app = self.selected_app()
        return app is not None and app.is_install

    def ordered_provider_ids(self) -> list[str]:
        """Return provider ids sorted by display name."""

        return sorted(self.providers, key=lambda key: self.providers[key].name.lower())

    def persist_providers(self) -> None:
        """Write current provider state for the selected app."""

        if self.selected_app_name is None:
            return
        save_providers(
            self.selected_app_name,
            self.providers,
            active=self.active_provider_id,
        )

    def switch_provider(self) -> SessionChange:
        """Apply the selected provider to the selected app plugin."""

        app = self.selected_app()
        provider = self.selected_provider()
        provider_id = self.selected_provider_id
        if app is None:
            return SessionChange("Select an app first.")
        if not app.is_install:
            return SessionChange(
                f"Install {app.display_name or app.name} before switching."
            )
        if provider is None or provider_id is None:
            return SessionChange("Select a provider first.")
        app.switch(provider)
        self.active_provider_id = provider_id
        self.persist_providers()
        return SessionChange(f"Switched {app.name} -> {provider.name}")

    def save_provider(self, provider: Provider | None) -> SessionChange:
        """Persist a created or edited provider."""

        if provider is None or self.selected_app_name is None:
            return SessionChange()
        provider_id = self.editing_provider_id or str(self.uuid_factory())
        self.providers[provider_id] = provider
        self.persist_providers()
        self.selected_provider_id = provider_id
        action = "Updated" if self.editing_provider_id else "Created"
        self.editing_provider_id = None
        return SessionChange(
            f"{action} {self.selected_app_name}:{provider.name}",
            focus="providers",
        )

    def delete_provider(self, confirmed: bool | None) -> SessionChange:
        """Delete the selected provider if confirmed."""

        provider_id = self.selected_provider_id
        if not confirmed or self.selected_app_name is None or provider_id is None:
            return SessionChange()
        provider = self.providers.get(provider_id)
        if provider is None:
            return SessionChange()
        ordered_ids = self.ordered_provider_ids()
        index = ordered_ids.index(provider_id)
        ordered_ids.remove(provider_id)
        if ordered_ids:
            if index >= len(ordered_ids):
                index = len(ordered_ids) - 1
            self.selected_provider_id = ordered_ids[index]
        else:
            self.selected_provider_id = None
        del self.providers[provider_id]
        if self.active_provider_id == provider_id:
            self.active_provider_id = None
        self.persist_providers()
        return SessionChange(
            f"Deleted {self.selected_app_name}:{provider.name}",
            focus="providers",
        )

    def sync_models(self) -> SessionChange:
        """Sync the selected provider's model list from upstream."""

        provider = self.selected_provider()
        provider_id = self.selected_provider_id
        if provider is None or provider_id is None:
            return SessionChange("Select a provider first.")
        try:
            models = self.fetch_models(provider)
        except ValueError as exc:
            return SessionChange(str(exc))
        self.providers[provider_id] = provider.model_copy(update={"model_list": models})
        self.persist_providers()
        return SessionChange(
            f"Synced {len(models)} models for {provider.name}", "models"
        )

    def clear_models(self) -> SessionChange:
        """Clear the selected provider's synced model list."""

        provider = self.selected_provider()
        provider_id = self.selected_provider_id
        if provider is None or provider_id is None:
            return SessionChange("Select a provider first.")
        self.providers[provider_id] = provider.model_copy(update={"model_list": ()})
        self.persist_providers()
        return SessionChange(f"Cleared models for {provider.name}", "models")
