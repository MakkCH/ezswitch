"""Reusable Textual screens."""

from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar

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

    provider: Provider | None = None
    delete: bool = False


class ProviderFormScreen(ModalScreen[ProviderFormResult | None]):
    """Modal form for creating and editing providers."""

    CSS_PATH: ClassVar[CSSPathType | None] = "css/provider_form.tcss"

    BINDINGS: ClassVar[list[tuple[str, str, str]]] = [("escape", "cancel", "Cancel")]

    def __init__(self, title: str, existing: Provider | None = None) -> None:
        """Create a provider form screen."""

        super().__init__()
        self.form_title = title
        self.existing = existing

    def compose(self) -> ComposeResult:
        """Compose the form."""

        with VerticalScroll(id="provider-form"):
            yield Static(self.form_title, classes="title")
            yield from self.input_field("Name", "name", "Provider name")
            yield from self.input_field(
                "Base URL", "base_url", "https://example.com/v1"
            )
            yield from self.input_field(
                "API key",
                "api_key",
                api_key_placeholder(self.existing),
                password=True,
                value="",
            )
            yield from self.input_field("Model", "model", "Optional")
            yield Label("Note", classes="field-label")
            yield TextArea(self.value("note"), id="note")
            yield Static("", id="status")
            with Horizontal(id="buttons"):
                yield Button("Save", variant="success", id="save", flat=True)
                if self.existing is not None:
                    yield Button("Delete", variant="error", id="delete", flat=True)
                yield Button("Cancel", variant="default", id="cancel", flat=True)

    def value(self, field: str) -> str:
        return str(getattr(self.existing, field) or "") if self.existing else ""

    def input_field(
        self,
        label: str,
        field: str,
        placeholder: str,
        *,
        password: bool = False,
        value: str | None = None,
    ) -> ComposeResult:
        yield Label(label, classes="field-label")
        yield Input(
            self.value(field) if value is None else value,
            placeholder=placeholder,
            password=password,
            id=field,
        )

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

    BINDINGS: ClassVar[list[tuple[str, str, str]]] = [
        ("escape", "cancel", "Cancel"),
        ("q", "cancel", "Cancel"),
    ]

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


def api_key_placeholder(existing: Provider | None) -> str:
    """Return the API key placeholder for create or edit mode."""

    return "Required" if existing is None else "Leave blank to keep current key"


def error_message(exc: ValueError | ValidationError) -> str:
    """Return a concise validation error message."""

    if isinstance(exc, ValidationError):
        error = exc.errors()[0]
        field = FIELD_LABELS.get(str(error["loc"][0]), str(error["loc"][0]))
        return f"{field}: {error['msg']}"
    return str(exc)
