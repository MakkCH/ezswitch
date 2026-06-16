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

    class CreateRequested(Message):
        """Message posted when the create button is pressed."""

        pass

    def compose(self) -> ComposeResult:
        yield Static("", id="providers-summary")
        yield ListView(id="providers-list")
        yield Button("Create", variant="primary", id="create-provider", flat=True)

    async def render_providers(self) -> None:
        self.update_summary()
        provider_list = self.query_one("#providers-list", ListView)
        await provider_list.clear()
        ordered_items = sorted(
            self.providers.items(), key=lambda item: item[1].name.lower()
        )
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
        selected = self.providers.get(self.selected_provider_id or "")
        active = self.providers.get(self.active_provider_id or "")
        selected_text = (
            escape_markup(selected.name) if selected is not None else "None selected"
        )
        active_text = escape_markup(active.name) if active is not None else "none"
        provider_label = "provider" if len(self.providers) == 1 else "providers"
        self.query_one("#providers-summary", Static).update(
            f"[bold $text-secondary]Selected[/] [$primary]{selected_text}[/]  "
            f"[bold $text-secondary]Active[/] [$success]{active_text}[/]\n"
            f"[bold $primary]{len(self.providers)}[/] {provider_label} loaded"
        )

    def focus_list(self) -> None:
        self.query_one("#providers-list", ListView).focus()

    @on(ListView.Selected, "#providers-list")
    def select_provider(self, event: ListView.Selected) -> None:
        if event.item.name is None:
            return
        event.stop()
        self.post_message(self.ProviderSelected(event.item.name))

    @on(Button.Pressed, "#create-provider")
    def request_create(self) -> None:
        self.post_message(self.CreateRequested())
