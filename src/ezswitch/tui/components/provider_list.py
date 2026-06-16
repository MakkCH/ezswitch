"""Provider list component for the ezswitch TUI."""

from __future__ import annotations

from textual import on
from textual.app import ComposeResult
from textual.message import Message
from textual.reactive import reactive
from textual.widget import Widget
from textual.widgets import Button, ListItem, ListView, Static

from ezswitch.core.provider import Provider
from ezswitch.tui.formatting import escape_markup, provider_row
from ezswitch.tui.store import sorted_provider_items


class ProviderList(Widget):
    """Render providers for the selected app and emit provider selections."""

    providers: reactive[dict[str, Provider]] = reactive({})
    active_provider_id: reactive[str | None] = reactive(None)
    selected_provider_id: reactive[str | None] = reactive(None)

    class ProviderSelected(Message):
        """Message posted when the user selects a provider row."""

        def __init__(self, provider_id: str) -> None:
            self.provider_id = provider_id
            super().__init__()

    class ActionRequested(Message):
        """Message posted when the provider pane requests an app-level action."""

        def __init__(self, action: str) -> None:
            self.action = action
            super().__init__()

    def compose(self) -> ComposeResult:
        """Compose the provider summary and interactive row list."""

        yield Static("", id="providers-summary")
        yield ListView(id="providers-list")
        yield Button("Create", variant="primary", id="create-provider", flat=True)

    async def set_providers(
        self,
        providers: dict[str, Provider],
        active_provider_id: str | None,
        selected_provider_id: str | None,
    ) -> None:
        """Replace provider state and redraw the row list."""

        self.providers = dict(providers)
        self.active_provider_id = active_provider_id
        self.selected_provider_id = selected_provider_id
        await self.render_providers()

    async def render_providers(self) -> None:
        """Render provider rows and restore the selected row."""

        self.update_summary()
        provider_list = self.query_one("#providers-list", ListView)
        await provider_list.clear()
        ordered_items = sorted_provider_items(self.providers)
        await provider_list.extend(
            ListItem(
                Static(
                    provider_row(
                        provider,
                        active=provider_id == self.active_provider_id,
                    )
                ),
                name=provider_id,
            )
            for provider_id, provider in ordered_items
        )
        ordered_ids = [provider_id for provider_id, _ in ordered_items]
        provider_list.index = (
            ordered_ids.index(self.selected_provider_id)
            if self.selected_provider_id in ordered_ids
            else None
        )

    def update_summary(self) -> None:
        """Show compact provider context above the list."""

        summary = self.query_one("#providers-summary", Static)
        selected = self.providers.get(self.selected_provider_id or "")
        active = self.providers.get(self.active_provider_id or "")
        selected_text = (
            escape_markup(selected.name) if selected is not None else "None selected"
        )
        active_text = escape_markup(active.name) if active is not None else "none"
        provider_label = "provider" if len(self.providers) == 1 else "providers"
        summary.update(
            f"[bold $text-secondary]Selected[/] [$primary]{selected_text}[/]  "
            f"[bold $text-secondary]Active[/] [$success]{active_text}[/]\n"
            f"[bold $primary]{len(self.providers)}[/] {provider_label} loaded"
        )

    def focus_list(self) -> None:
        """Focus the concrete provider ListView."""

        self.query_one("#providers-list", ListView).focus()

    @on(ListView.Selected, "#providers-list")
    def select_provider(self, event: ListView.Selected) -> None:
        """Translate ListView's generic selected event into a provider message."""

        if event.item.name is None:
            return
        event.stop()
        self.post_message(self.ProviderSelected(event.item.name))

    @on(Button.Pressed, "#create-provider")
    def request_create(self) -> None:
        """Route the local create button back to the app."""

        self.post_message(self.ActionRequested("create"))
