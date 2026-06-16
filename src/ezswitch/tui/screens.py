"""Reusable Textual screens."""

from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar, Optional

from pydantic import ValidationError
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.types import CSSPathType
from textual.widgets import Button, Input, Label, Static, TextArea

from ezswitch.core.provider import Provider
from ezswitch.tui.formatting import clean_text, provider_details

FIELD_LABELS = {
    "name": "Name",
    "base_url": "Base URL",
    "api_key": "API key",
    "model": "Model",
    "note": "Note",
}


@dataclass(frozen=True)
class ProviderFormResult:
    """Result returned by the provider form modal."""

    provider: Optional[Provider] = None
    delete: bool = False


class ProviderFormScreen(ModalScreen[Optional[ProviderFormResult]]):
    """Modal form for creating and editing providers."""

    CSS_PATH: ClassVar[CSSPathType | None] = "css/provider_form.tcss"

    BINDINGS = [("escape", "cancel", "Cancel")]

    def __init__(self, title: str, existing: Optional[Provider] = None) -> None:
        """Create a provider form screen."""

        super().__init__()
        self.form_title = title
        self.existing = existing

    def compose(self) -> ComposeResult:
        """Compose the form."""

        existing = self.existing
        with VerticalScroll(id="provider-form"):
            yield Static(self.form_title, classes="title")
            yield Label("Name", classes="field-label")
            yield Input(
                existing.name if existing else "",
                placeholder="Provider name",
                id="name",
            )
            yield Label("Base URL", classes="field-label")
            yield Input(
                existing.base_url if existing else "",
                placeholder="https://example.com/v1",
                id="base_url",
            )
            yield Label("API key", classes="field-label")
            yield Input(
                "",
                placeholder=api_key_placeholder(existing),
                password=True,
                id="api_key",
            )
            yield Label("Model", classes="field-label")
            yield Input(
                existing.model if existing and existing.model else "",
                placeholder="Optional",
                id="model",
            )
            yield Label("Note", classes="field-label")
            yield TextArea(
                existing.note if existing and existing.note else "", id="note"
            )
            yield Static("", id="status")
            with Horizontal(id="buttons"):
                yield Button("Save", variant="success", id="save", flat=True)
                if existing is not None:
                    yield Button("Delete", variant="error", id="delete", flat=True)
                yield Button("Cancel", variant="default", id="cancel", flat=True)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        """Handle form buttons."""

        if event.button.id == "cancel":
            self.dismiss(None)
            return
        if event.button.id == "delete":
            self.dismiss(ProviderFormResult(delete=True))
            return
        if event.button.id != "save":
            return
        try:
            self.dismiss(ProviderFormResult(provider=self.provider()))
        except (ValueError, ValidationError) as exc:
            self.query_one("#status", Static).update(error_message(exc))

    def provider(self) -> Provider:
        """Build a validated provider from current form values."""

        name = clean_text(self.query_one("#name", Input).value)
        if name is None:
            raise ValueError("Name is required")
        api_key = clean_text(self.query_one("#api_key", Input).value)
        if api_key is None and self.existing is not None:
            api_key = self.existing.api_key

        # Start from the existing provider so edit mode keeps synced models and
        # advanced config fields such as ``models_url`` / ``api_key_header``.
        data = self.existing.model_dump(exclude_none=True) if self.existing else {}
        data.update(
            {
                "name": name,
                "base_url": clean_text(self.query_one("#base_url", Input).value),
                "api_key": api_key,
                "model": clean_text(self.query_one("#model", Input).value),
                "note": clean_text(self.query_one("#note", TextArea).text),
            }
        )
        return Provider.model_validate(data)

    def action_cancel(self) -> None:
        """Cancel the form."""

        self.dismiss(None)


class DeleteConfirmScreen(ModalScreen[bool]):
    """Modal confirmation screen for provider deletion."""

    CSS_PATH: ClassVar[CSSPathType | None] = "css/delete_confirm.tcss"

    BINDINGS = [("escape", "cancel", "Cancel"), ("q", "cancel", "Cancel")]

    def __init__(self, app_name: str, provider: Provider) -> None:
        """Create a delete confirmation screen."""

        super().__init__()
        self.app_name = app_name
        self.provider = provider

    def compose(self) -> ComposeResult:
        """Compose the confirmation screen."""

        with Vertical(id="delete-confirm"):
            yield Static(
                f"Delete {self.app_name}:{self.provider.name}?", classes="title"
            )
            yield Static(provider_details(self.provider), id="details")
            with Horizontal(id="delete-buttons"):
                yield Button("Delete", variant="error", id="delete", flat=True)
                yield Button("Cancel", variant="default", id="cancel", flat=True)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        """Handle confirmation buttons."""

        self.dismiss(event.button.id == "delete")

    def action_cancel(self) -> None:
        """Cancel deletion."""

        self.dismiss(False)


def api_key_placeholder(existing: Optional[Provider]) -> str:
    """Return the API key placeholder for create or edit mode."""

    if existing is None:
        return "Required"
    return "Leave blank to keep current key"


def error_message(exc: ValueError | ValidationError) -> str:
    """Return a concise validation error message."""

    if isinstance(exc, ValidationError):
        error = exc.errors()[0]
        field = FIELD_LABELS.get(str(error["loc"][0]), str(error["loc"][0]))
        return f"{field}: {error['msg']}"
    return str(exc)
