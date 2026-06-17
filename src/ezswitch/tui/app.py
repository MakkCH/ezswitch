"""Main Textual application for ezswitch."""

from __future__ import annotations

from typing import ClassVar
from textual import on
from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical
from textual.geometry import Offset
from textual.types import CSSPathType
from textual.binding import BindingType
from textual.widgets import Footer

from ezswitch.core.models import fetch_provider_models
from ezswitch.core.provider import Provider
from ezswitch.tui.components import AppSidebar, Inspector, ProviderList
from ezswitch.tui.screens import (
    DeleteConfirmScreen,
    ProviderFormResult,
    ProviderFormScreen,
)
from ezswitch.tui.session import ProviderSession, SessionChange


class EzSwitchApp(App[None]):
    """Full-screen Textual provider switcher."""

    CSS_PATH: ClassVar[CSSPathType | None] = "css/app.tcss"

    BINDINGS: ClassVar[list[BindingType]] = [
        ("q", "quit", "Quit"),
    ]

    def __init__(self) -> None:
        """Create the Textual app."""

        super().__init__()
        self.session = ProviderSession(fetch_models=fetch_provider_models)
        self.animated_toast_ids: set[str] = set()

    def compose(self) -> ComposeResult:
        """Compose the main layout."""

        with Vertical(id="layout"), Vertical(id="providers-pane"):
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
    async def route_inspector_action(self, event: Inspector.ActionRequested) -> None:
        """Route inspector button messages to app-level actions."""

        match event.action:
            case "switch":
                await self.apply_session_change(self.session.switch_provider())
            case "edit":
                self.open_edit_form()
            case "delete":
                self.open_delete_confirm()
            case "sync-models":
                self.run_worker(self.sync_models(), exclusive=True)
            case "clear-models":
                self.run_worker(self.clear_models(), exclusive=True)

    async def reload_apps(self) -> None:
        """Reload app plugins and select the first app if needed."""

        await self.apply_session_change(self.session.reload_apps())

    async def choose_app(self, name: str) -> None:
        """Select an app and load its providers."""

        await self.apply_session_change(self.session.select_app(name))

    async def choose_provider(self, provider_id: str) -> None:
        """Select a provider and update details."""

        await self.apply_session_change(self.session.select_provider(provider_id))

    async def choose_model(self, model: str) -> None:
        """Select a model for the current provider."""

        await self.apply_session_change(self.session.select_model(model))

    async def apply_session_change(self, change: SessionChange) -> None:
        """Render the current session state and display any operation message."""

        await self.sync_session(change.focus)
        if change.message is not None:
            self.set_status(change.message)

    async def sync_session(self, focus: str | None = None) -> None:
        """Push session state into child widgets."""

        sidebar = self.query_one(AppSidebar)
        sidebar.apps = self.session.apps
        sidebar.selected_name = self.session.selected_app_name
        await sidebar.render_apps()

        provider_list = self.query_one(ProviderList)
        provider_list.providers = self.session.providers
        provider_list.active_provider_id = self.session.active_provider_id
        provider_list.selected_provider_id = self.session.selected_provider_id
        await provider_list.render_providers()

        inspector = self.query_one(Inspector)
        inspector.provider = self.session.selected_provider()
        inspector.app_installed = self.session.selected_app_installed()
        await inspector.render_provider()

        if focus == "providers":
            provider_list.focus_list()
        if focus == "models":
            inspector.focus_models()

    async def handle_provider_form(self, result: ProviderFormResult | None) -> None:
        """Apply the provider form result."""

        if result is None:
            self.session.editing_provider_id = None
            return
        if result.delete:
            self.session.editing_provider_id = None
            self.open_delete_confirm()
            return
        await self.apply_session_change(self.session.save_provider(result.provider))

    async def delete_selected_provider(self, confirmed: bool | None) -> None:
        """Delete the selected provider if confirmed."""

        await self.apply_session_change(self.session.delete_provider(confirmed))

    async def sync_models(self) -> None:
        """Sync the selected provider's model list from upstream."""

        await self.apply_session_change(self.session.sync_models())

    async def clear_models(self) -> None:
        """Clear the selected provider's synced model list."""

        await self.apply_session_change(self.session.clear_models())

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

    def open_create_form(self) -> None:
        """Open the create provider form."""

        app = self.session.selected_app()
        if app is None:
            self.set_status("Select an app first.")
            return
        self.session.editing_provider_id = None
        self.open_provider_form(f"Create {app.name} provider")

    def open_edit_form(self) -> None:
        """Open the edit provider form."""

        app = self.session.selected_app()
        provider = self.session.selected_provider()
        if app is None or provider is None:
            self.set_status("Select a provider first.")
            return
        self.session.editing_provider_id = self.session.selected_provider_id
        self.open_provider_form(f"Edit {app.name}:{provider.name}", provider)

    def open_provider_form(self, title: str, provider: Provider | None = None) -> None:
        self.push_screen(ProviderFormScreen(title, provider), self.handle_provider_form)

    def open_delete_confirm(self) -> None:
        """Open delete confirmation."""

        app = self.session.selected_app()
        provider = self.session.selected_provider()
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
