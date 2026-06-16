"""Main Textual application for ezswitch."""

from __future__ import annotations

from typing import ClassVar
from uuid import uuid4

from textual import on
from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical
from textual.geometry import Offset
from textual.reactive import reactive
from textual.types import CSSPathType
from textual.widgets import Footer, Header

from ezswitch.core.models import fetch_provider_models
from ezswitch.core.plugins import AppPlugin, discover_apps
from ezswitch.core.provider import (
    Provider,
    load_provider_config,
    save_providers,
)
from ezswitch.tui.components import AppSidebar, Inspector, ProviderList
from ezswitch.tui.screens import (
    DeleteConfirmScreen,
    ProviderFormResult,
    ProviderFormScreen,
)


class EzSwitchApp(App[None]):
    """Full-screen Textual provider switcher."""

    CSS_PATH: ClassVar[CSSPathType | None] = "css/app.tcss"
    apps: reactive[dict[str, AppPlugin]] = reactive({})
    providers: reactive[dict[str, Provider]] = reactive({})
    selected_app_name: reactive[str | None] = reactive(None)
    selected_provider_id: reactive[str | None] = reactive(None)
    active_provider_id: reactive[str | None] = reactive(None)

    BINDINGS = [
        ("q", "quit", "Quit"),
        ("s", "switch", "Switch"),
        ("c", "create", "Create"),
        ("e", "edit", "Edit"),
    ]

    def __init__(self) -> None:
        """Create the Textual app."""

        super().__init__()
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

    @on(ProviderList.CreateRequested)
    def create_provider(self) -> None:
        """Open the create form from the provider-list component."""

        self.open_create_form()

    @on(Inspector.ModelSelected)
    async def select_model(self, event: Inspector.ModelSelected) -> None:
        """Handle a model selection emitted by the inspector component."""

        await self.choose_model(event.model)

    @on(Inspector.ActionRequested)
    def route_inspector_action(self, event: Inspector.ActionRequested) -> None:
        """Route inspector button messages to app-level actions."""

        match event.action:
            case "switch":
                self.switch_selected_provider()
            case "edit":
                self.open_edit_form()
            case "delete":
                self.open_delete_confirm()
            case "sync-models":
                self.run_worker(self.sync_selected_provider_models(), exclusive=True)
            case "clear-models":
                self.run_worker(self.clear_selected_provider_models(), exclusive=True)

    async def reload_apps(self) -> None:
        """Reload app plugins and select the first app if needed."""

        self.apps = discover_apps()
        if self.selected_app_name not in self.apps:
            self.selected_app_name = next(iter(sorted(self.apps)), None)
        if self.selected_app_name is not None:
            await self.choose_app(self.selected_app_name)
        else:
            self.providers = {}
            self.selected_provider_id = None
            self.active_provider_id = None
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
        await self.refresh_selection_view(
            self.active_provider_id
            or next(iter(self.ordered_provider_ids()), None)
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
        self.providers = {
            **self.providers,
            provider_id: provider.model_copy(update={"model": model}),
        }
        self.persist_providers()
        await self.refresh_selection_view(provider_id, focus="models")

    async def watch_apps(self) -> None:
        await self.sync_apps()

    async def watch_selected_app_name(self) -> None:
        await self.sync_apps()

    async def sync_apps(self) -> None:
        sidebar = self.query_one(AppSidebar)
        sidebar.apps = self.apps
        sidebar.selected_name = self.selected_app_name
        await sidebar.render_apps()

    async def watch_providers(self) -> None:
        await self.sync_selection()

    async def watch_active_provider_id(self) -> None:
        await self.sync_selection()

    async def watch_selected_provider_id(self) -> None:
        await self.sync_selection()

    async def sync_selection(self) -> None:
        """Push current app state into dependent widgets."""

        provider_list = self.query_one(ProviderList)
        provider_list.providers = self.providers
        provider_list.active_provider_id = self.active_provider_id
        provider_list.selected_provider_id = self.selected_provider_id
        await provider_list.render_providers()

        inspector = self.query_one(Inspector)
        inspector.provider = self.selected_provider()
        await inspector.render_provider()

    async def refresh_selection_view(
        self,
        selected_provider_id: str | None,
        *,
        focus: str | None = None,
    ) -> None:
        """Render providers/models, restore selection, and optionally focus a pane."""

        self.selected_provider_id = (
            selected_provider_id
            if selected_provider_id in self.providers
            else next(iter(self.ordered_provider_ids()), None)
        )
        if focus == "providers":
            self.query_one(ProviderList).focus_list()
        if focus == "models":
            self.query_one(Inspector).focus_models()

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

    def ordered_provider_ids(self) -> list[str]:
        return sorted(self.providers, key=lambda key: self.providers[key].name.lower())

    def selected_provider_pair(self) -> tuple[str, Provider] | None:
        if self.selected_provider_id is None:
            return None
        provider = self.providers.get(self.selected_provider_id)
        return None if provider is None else (self.selected_provider_id, provider)

    async def replace_selected_provider(
        self, update: dict[str, object], *, focus: str | None = None
    ) -> Provider | None:
        pair = self.selected_provider_pair()
        if pair is None:
            self.set_status("Select a provider first.")
            return None
        provider_id, provider = pair
        self.providers = {
            **self.providers,
            provider_id: provider.model_copy(update=update),
        }
        self.persist_providers()
        await self.refresh_selection_view(provider_id, focus=focus)
        return provider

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
        pair = self.selected_provider_pair()
        if app is None:
            self.set_status("Select an app first.")
            return False
        if pair is None:
            self.set_status("Select a provider first.")
            return False
        provider_id, provider = pair
        app.switch(provider)
        if self.selected_app_name is not None:
            self.active_provider_id = provider_id
            self.persist_providers()
            self.run_worker(self.refresh_selection_view(provider_id), exclusive=True)
        self.set_status(f"Switched {app.name} -> {provider.name}")
        return True

    async def save_provider(self, provider: Provider | None) -> None:
        """Persist a created or edited provider."""

        if provider is None or self.selected_app_name is None:
            return
        provider_id = self.editing_provider_id or str(uuid4())
        self.providers = {**self.providers, provider_id: provider}
        self.persist_providers()
        self.selected_provider_id = provider_id
        action = "Updated" if self.editing_provider_id else "Created"
        self.editing_provider_id = None
        self.set_status(f"{action} {self.selected_app_name}:{provider.name}")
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
            self.open_delete_confirm()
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
        provider = self.providers.get(provider_id)
        self.providers = {
            saved_id: saved_provider
            for saved_id, saved_provider in self.providers.items()
            if saved_id != provider_id
        }
        if self.active_provider_id == provider_id:
            self.active_provider_id = None
        self.persist_providers()
        ordered_ids = sorted(
            providers_before_delete,
            key=lambda key: providers_before_delete[key].name.lower(),
        )
        remaining_ids = [saved_id for saved_id in ordered_ids if saved_id != provider_id]
        next_provider_id = (
            remaining_ids[min(ordered_ids.index(provider_id), len(remaining_ids) - 1)]
            if remaining_ids and provider_id in ordered_ids
            else next(iter(remaining_ids), None)
        )
        provider_name = provider.name if provider is not None else provider_id
        self.set_status(f"Deleted {self.selected_app_name}:{provider_name}")
        await self.refresh_selection_view(next_provider_id, focus="providers")

    async def sync_selected_provider_models(self) -> None:
        """Sync the selected provider's model list from upstream."""

        pair = self.selected_provider_pair()
        if pair is None:
            self.set_status("Select a provider first.")
            return
        provider_id, provider = pair
        try:
            models = fetch_provider_models(provider)
        except ValueError as exc:
            self.set_status(str(exc))
            return
        await self.replace_selected_provider({"model_list": models}, focus="models")
        self.set_status(f"Synced {len(models)} models for {provider.name}")

    async def clear_selected_provider_models(self) -> None:
        """Clear the selected provider's synced model list."""

        provider = await self.replace_selected_provider(
            {"model_list": ()},
            focus="models",
        )
        if provider is not None:
            self.set_status(f"Cleared models for {provider.name}")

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

        self.open_create_form()

    def action_edit(self) -> None:
        """Open the edit provider form."""

        self.open_edit_form()

    def open_create_form(self) -> None:
        """Open the create provider form."""

        app = self.selected_app()
        if app is None:
            self.set_status("Select an app first.")
            return
        self.editing_provider_id = None
        self.open_provider_form(f"Create {app.name} provider")

    def open_edit_form(self) -> None:
        """Open the edit provider form."""

        app = self.selected_app()
        provider = self.selected_provider()
        if app is None or provider is None:
            self.set_status("Select a provider first.")
            return
        self.editing_provider_id = self.selected_provider_id
        self.open_provider_form(f"Edit {app.name}:{provider.name}", provider)

    def open_provider_form(self, title: str, provider: Provider | None = None) -> None:
        self.push_screen(ProviderFormScreen(title, provider), self.handle_provider_form)

    def open_delete_confirm(self) -> None:
        """Open delete confirmation."""

        app = self.selected_app()
        provider = self.selected_provider()
        if app is None or provider is None:
            self.set_status("Select a provider first.")
            return
        self.push_screen(
            DeleteConfirmScreen(app.name, provider), self.delete_selected_provider
        )


def main() -> int:
    """Run ezswitch as a Textual app."""

    EzSwitchApp().run()
    return 0
