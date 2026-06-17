"""Selected-provider inspector component for the ezswitch TUI."""

from __future__ import annotations

from textual import on
from textual.app import ComposeResult
from textual.containers import Horizontal
from textual.message import Message
from textual.reactive import reactive
from textual.widget import Widget
from textual.widgets import Button, ListItem, ListView, Static

from ezswitch.core.provider import Provider
from ezswitch.tui.formatting import model_row, model_summary, provider_details


class Inspector(Widget):
    """Render provider details, actions, and model cache controls."""

    provider: reactive[Provider | None] = reactive(None)
    app_installed: reactive[bool] = reactive(True)

    class ActionRequested(Message):
        """Message posted when an inspector action button is pressed."""

        def __init__(self, action: str) -> None:
            self.action = action
            super().__init__()

    class ModelSelected(Message):
        """Message posted when the user selects a model row."""

        def __init__(self, model: str) -> None:
            self.model = model
            super().__init__()

    def compose(self) -> ComposeResult:
        yield Static("Selected provider", classes="section-title")
        yield Static("", id="provider-summary")
        yield Static(provider_details(None), id="details")
        with Horizontal(id="actions"):
            yield Button("Switch", variant="success", id="switch", flat=True)
            yield Button("Edit", variant="primary", id="edit", flat=True)
            yield Button("Delete", variant="error", id="delete", flat=True)
        yield Static("Models", classes="section-title", id="models-title")
        yield Static("", id="model-summary")
        yield ListView(id="models-list")
        with Horizontal(id="model-actions"):
            yield Button("Sync", variant="primary", id="sync-models", flat=True)
            yield Button("Clear", id="clear-models", flat=True)

    async def render_provider(self) -> None:
        self.update_provider_summary()
        self.update_details()
        self.update_actions()
        self.update_model_summary()
        await self.render_models()

    async def render_models(self) -> None:
        models_list = self.query_one("#models-list", ListView)
        models_title = self.query_one("#models-title", Static)
        await models_list.clear()
        provider = self.provider
        if provider is None:
            models_title.update("Models")
            models_list.index = None
            return
        models_title.update(f"Models / {provider.name}")
        await models_list.extend(
            ListItem(
                Static(model_row(model, current=model == provider.model)),
                name=model,
            )
            for model in provider.model_list
        )
        models_list.index = (
            provider.model_list.index(provider.model)
            if provider.model in provider.model_list
            else None
        )

    def update_details(self) -> None:
        self.query_one("#details", Static).update(provider_details(self.provider))

    def update_model_summary(self) -> None:
        self.query_one("#model-summary", Static).update(model_summary(self.provider))

    def update_provider_summary(self) -> None:
        provider = self.provider
        summary = self.query_one("#provider-summary", Static)
        if provider is None:
            summary.update(
                "[dim $text-muted]Choose a provider to inspect auth and model metadata.[/]"
            )
            return
        summary.update(
            f"[bold $primary]{provider.name}[/]  "
            f"[bold $text-secondary]Base[/] [bold $foreground]{provider.base_url}[/]"
        )

    def update_actions(self) -> None:
        self.query_one("#switch", Button).disabled = (
            self.provider is None or not self.app_installed
        )

    def focus_models(self) -> None:
        self.query_one("#models-list", ListView).focus()

    @on(Button.Pressed)
    def press_action(self, event: Button.Pressed) -> None:
        if event.button.id is None:
            return
        event.stop()
        self.post_message(self.ActionRequested(event.button.id))

    @on(ListView.Selected, "#models-list")
    def select_model(self, event: ListView.Selected) -> None:
        if event.item.name is None:
            return
        event.stop()
        self.post_message(self.ModelSelected(event.item.name))
