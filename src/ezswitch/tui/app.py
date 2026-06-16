"""Main Textual application for ezswitch."""

from __future__ import annotations

from typing import ClassVar
from uuid import uuid4

from textual import on
from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical
from textual.geometry import Offset
from textual.types import CSSPathType
from textual.widgets import Footer, Header

from ezswitch.core.models import fetch_provider_models
from ezswitch.core.plugins import AppPlugin, discover_apps, load_switch
from ezswitch.core.provider import (
    Provider,
    load_provider_config,
    load_providers,
    save_providers,
)
from ezswitch.tui.components import AppSidebar, Inspector, ProviderList
from ezswitch.tui.store import (
    next_provider_after_delete,
    resolve_provider_selection,
    sorted_provider_items,
)
from ezswitch.tui.screens import (
    DeleteConfirmScreen,
    ProviderFormResult,
    ProviderFormScreen,
)


class EzSwitchApp(App[None]):
    """Full-screen Textual provider switcher."""

    CSS_PATH: ClassVar[CSSPathType | None] = "css/app.tcss"

    BINDINGS = [
        ("q", "quit", "Quit"),
        ("s", "switch", "Switch"),
        ("c", "create", "Create"),
        ("e", "edit", "Edit"),
    ]

    def __init__(self) -> None:
        """Create the Textual app."""

        super().__init__()
        self.apps: dict[str, AppPlugin] = {}
        self.providers: dict[str, Provider] = {}
        self.selected_app_name: str | None = None
        self.selected_provider_id: str | None = None
        self.active_provider_id: str | None = None
        self.editing_provider_id: str | None = None
        self.animated_toast_ids: set[str] = set()

    def compose(self) -> ComposeResult:
        """Compose the main layout."""

        yield Header(show_clock=False)
        with Vertical(id="layout"):
            with Vertical(id="providers-pane"):
                yield AppSidebar(id="app-tabs-pane")
                with Horizontal(id="workspace"):
                    yield ProviderList(id="provider-component")
                    yield Inspector(id="inspector-pane")
        yield Footer()

    async def on_mount(self) -> None:
        """Load apps and providers when the UI opens."""

        await self.reload_apps()
        self.query_one(AppSidebar).focus_tabs()

    @on(AppSidebar.AppSelected)
    async def select_app(self, event: AppSidebar.AppSelected) -> None:
        """Handle an app selection emitted by the sidebar component."""

        await self.choose_app(event.name)

    @on(ProviderList.ProviderSelected)
    async def select_provider(self, event: ProviderList.ProviderSelected) -> None:
        """Handle a provider selection emitted by the provider-list component."""

        await self.choose_provider(event.provider_id)

    @on(ProviderList.ActionRequested)
    def route_provider_action(self, event: ProviderList.ActionRequested) -> None:
        """Route provider-pane button messages to app-level actions."""

        actions = {
            "create": self.action_create,
        }
        if event.action in actions:
            actions[event.action]()

    @on(Inspector.ModelSelected)
    async def select_model(self, event: Inspector.ModelSelected) -> None:
        """Handle a model selection emitted by the inspector component."""

        await self.choose_model(event.model)

    @on(Inspector.ActionRequested)
    def route_inspector_action(self, event: Inspector.ActionRequested) -> None:
        """Route inspector button messages to app-level actions."""

        actions = {
            "switch": self.action_switch,
            "edit": self.action_edit,
            "delete": self.action_delete,
            "sync-models": self.action_sync_models,
            "clear-models": self.action_clear_models,
        }
        if event.action in actions:
            actions[event.action]()

    async def reload_apps(self) -> None:
        """Reload app plugins and select the first app if needed."""

        self.apps = discover_apps()
        await self.render_apps()
        if self.selected_app_name not in self.apps:
            self.selected_app_name = next(iter(sorted(self.apps)), None)
        if self.selected_app_name is not None:
            await self.choose_app(self.selected_app_name)
        else:
            self.providers = {}
            self.selected_provider_id = None
            self.active_provider_id = None
            await self.render_providers()
            await self.render_models()
            self.update_details()
            self.set_status("No apps found.")

    async def choose_app(self, name: str) -> None:
        """Select an app and load its providers."""

        if name not in self.apps:
            self.set_status(f"App not found: {name}")
            return
        self.selected_app_name = name
        provider_config = load_provider_config(name)
        self.providers = provider_config.providers
        self.active_provider_id = provider_config.active
        await self.render_apps()
        await self.refresh_selection_view(
            self.active_provider_id
            or next(
                (
                    provider_id
                    for provider_id, _ in sorted_provider_items(self.providers)
                ),
                None,
            )
        )

    async def choose_provider(self, provider_id: str) -> None:
        """Select a provider and update details."""

        if provider_id not in self.providers:
            self.set_status(f"Provider not found: {provider_id}")
            return
        await self.refresh_selection_view(provider_id)

    async def choose_model(self, model: str) -> None:
        """Select a model for the current provider."""

        provider = self.selected_provider()
        provider_id = self.selected_provider_id
        if (
            provider is None
            or provider_id is None
            or model not in provider.model_list
            or model == provider.model
        ):
            return
        self.providers[provider_id] = provider.model_copy(update={"model": model})
        self.persist_providers()
        await self.refresh_selection_view(provider_id, focus="models")

    async def render_apps(self) -> None:
        """Render the app list."""

        await self.query_one(AppSidebar).set_apps(
            self.apps,
            {name: len(load_providers(name)) for name in self.apps},
            self.selected_app_name,
        )

    async def render_providers(self) -> None:
        """Render providers for the selected app."""

        await self.query_one(ProviderList).set_providers(
            self.providers,
            self.active_provider_id,
            self.selected_provider_id,
        )

    async def render_models(self) -> None:
        """Render models for the selected provider."""

        await self.query_one(Inspector).set_provider(self.selected_provider())

    async def refresh_selection_view(
        self,
        selected_provider_id: str | None,
        *,
        focus: str | None = None,
    ) -> None:
        """Render providers/models, restore selection, and optionally focus a pane."""

        self.selected_provider_id = resolve_provider_selection(
            self.providers,
            selected_provider_id,
        )
        await self.render_providers()
        await self.render_models()
        if focus == "providers":
            self.query_one(ProviderList).focus_list()
        if focus == "models":
            self.query_one(Inspector).focus_models()

    def update_model_summary(self) -> None:
        """Render the model cache summary for the currently selected provider."""

        self.query_one(Inspector).update_model_summary()

    def update_details(self) -> None:
        """Render selected provider details."""

        self.query_one(Inspector).update_details()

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

    def persist_providers(self) -> None:
        """Write current provider state for the selected app."""

        if self.selected_app_name is None:
            return
        save_providers(
            self.selected_app_name,
            self.providers,
            active=self.active_provider_id,
        )

    def switch_selected_provider(self) -> bool:
        """Switch to the selected provider."""

        app = self.selected_app()
        provider = self.selected_provider()
        if app is None:
            self.set_status("Select an app first.")
            return False
        if provider is None:
            self.set_status("Select a provider first.")
            return False
        load_switch(app)(provider)
        if self.selected_app_name is not None and self.selected_provider_id is not None:
            self.active_provider_id = self.selected_provider_id
            self.persist_providers()
            self.run_worker(
                self.refresh_selection_view(self.selected_provider_id), exclusive=True
            )
        self.set_status(f"Switched {app.name} -> {provider.name}")
        return True

    async def save_provider(self, provider: Provider | None) -> None:
        """Persist a created or edited provider."""

        if provider is None or self.selected_app_name is None:
            return
        provider_id = self.editing_provider_id or str(uuid4())
        self.providers[provider_id] = provider
        self.persist_providers()
        self.selected_provider_id = provider_id
        action = "Updated" if self.editing_provider_id else "Created"
        self.editing_provider_id = None
        self.set_status(f"{action} {self.selected_app_name}:{provider.name}")
        await self.render_apps()
        await self.refresh_selection_view(provider_id, focus="providers")

    async def handle_provider_form(
        self, result: ProviderFormResult | None
    ) -> None:
        """Apply the provider form result."""

        if result is None:
            self.editing_provider_id = None
            return
        if result.delete:
            self.editing_provider_id = None
            self.action_delete()
            return
        await self.save_provider(result.provider)

    async def delete_selected_provider(self, confirmed: bool | None) -> None:
        """Delete the selected provider if confirmed."""

        if (
            not confirmed
            or self.selected_app_name is None
            or self.selected_provider_id is None
        ):
            return
        provider_id = self.selected_provider_id
        providers_before_delete = dict(self.providers)
        provider = self.providers.pop(provider_id, None)
        if self.active_provider_id == provider_id:
            self.active_provider_id = None
        self.persist_providers()
        next_provider_id = next_provider_after_delete(
            providers_before_delete,
            provider_id,
        )
        provider_name = provider.name if provider is not None else provider_id
        self.set_status(f"Deleted {self.selected_app_name}:{provider_name}")
        await self.render_apps()
        await self.refresh_selection_view(next_provider_id, focus="providers")

    async def sync_selected_provider_models(self) -> None:
        """Sync the selected provider's model list from upstream."""

        provider = self.selected_provider()
        provider_id = self.selected_provider_id
        if provider is None or provider_id is None:
            self.set_status("Select a provider first.")
            return
        try:
            models = fetch_provider_models(provider)
        except ValueError as exc:
            self.set_status(str(exc))
            return
        self.providers[provider_id] = provider.model_copy(update={"model_list": models})
        self.persist_providers()
        self.set_status(f"Synced {len(models)} models for {provider.name}")
        await self.refresh_selection_view(provider_id, focus="models")

    async def clear_selected_provider_models(self) -> None:
        """Clear the selected provider's synced model list."""

        provider = self.selected_provider()
        provider_id = self.selected_provider_id
        if provider is None or provider_id is None:
            self.set_status("Select a provider first.")
            return
        self.providers[provider_id] = provider.model_copy(update={"model_list": ()})
        self.persist_providers()
        self.set_status(f"Cleared models for {provider.name}")
        await self.refresh_selection_view(provider_id, focus="models")

    def set_status(self, message: str) -> None:
        """Show a toast notification."""

        self.notify(message, timeout=3)
        self.set_timer(0.05, self.animate_new_toasts)

    def animate_new_toasts(self) -> None:
        """Give newly mounted toasts a short entrance animation."""

        for toast in self.query("Toast"):
            toast_id = toast.parent.id if toast.parent is not None else None
            if toast_id is None or toast_id in self.animated_toast_ids:
                continue
            self.animated_toast_ids.add(toast_id)
            toast.offset = Offset(4, 0)
            toast.animate("offset", Offset(0, 0), duration=0.18, easing="out_cubic")

    def action_switch(self) -> None:
        """Switch to the selected provider."""

        self.switch_selected_provider()

    def action_create(self) -> None:
        """Open the create provider form."""

        app = self.selected_app()
        if app is None:
            self.set_status("Select an app first.")
            return
        self.editing_provider_id = None
        self.push_screen(
            ProviderFormScreen(f"Create {app.name} provider"),
            self.handle_provider_form,
        )

    def action_edit(self) -> None:
        """Open the edit provider form."""

        app = self.selected_app()
        provider = self.selected_provider()
        if app is None or provider is None:
            self.set_status("Select a provider first.")
            return
        self.editing_provider_id = self.selected_provider_id
        self.push_screen(
            ProviderFormScreen(f"Edit {app.name}:{provider.name}", provider),
            self.handle_provider_form,
        )

    def action_delete(self) -> None:
        """Open delete confirmation."""

        app = self.selected_app()
        provider = self.selected_provider()
        if app is None or provider is None:
            self.set_status("Select a provider first.")
            return
        self.push_screen(
            DeleteConfirmScreen(app.name, provider), self.delete_selected_provider
        )

    def action_sync_models(self) -> None:
        """Sync the selected provider's models from upstream."""

        self.run_worker(self.sync_selected_provider_models(), exclusive=True)

    def action_clear_models(self) -> None:
        """Clear the selected provider's synced model list."""

        self.run_worker(self.clear_selected_provider_models(), exclusive=True)


def main() -> int:
    """Run ezswitch as a Textual app."""

    EzSwitchApp().run()
    return 0
