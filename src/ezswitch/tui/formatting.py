"""Display helpers for Textual widgets."""

from __future__ import annotations

from ezswitch.core.plugins import AppPlugin
from ezswitch.core.provider import Provider


def provider_row(provider: Provider, *, active: bool = False) -> str:
    """Return styled provider picker text.

    The provider row carries three pieces of information that users scan
    together when deciding where to switch: the provider name, whether it is
    currently active, and the configured model. Keeping them on one line makes
    the selected row denser and avoids wasting vertical space in the list.
    """

    segments = [f"[bold $foreground]{escape_markup(provider.name)}[/]"]
    if active:
        segments.append("[bold $text-success on $success-muted] ACTIVE [/]")
    if provider.model:
        # Keep the configured model visually badge-like so it reads as a compact
        # status token alongside the ACTIVE pill instead of dissolving into the
        # row body text.
        segments.append(
            f"[bold $text-warning on $warning-muted] {escape_markup(provider.model)} [/]"
        )
    title = " ".join(segments)
    if provider.note:
        return f"{title}\n[dim $text-muted]{escape_markup(provider.note[:68])}[/]"
    return title


def app_row(app: AppPlugin, provider_count: int) -> str:
    """Return styled app list text."""

    count_label = "provider" if provider_count == 1 else "providers"
    title = (
        f"[bold $accent]{escape_markup(app.name)}[/]\n"
        f"[$text-secondary]{provider_count} {count_label}[/]"
    )
    if app.description:
        return f"{title}\n[dim $text-muted]{escape_markup(app.description)}[/]"
    return title


def provider_details(provider: Provider | None) -> str:
    """Return styled provider details."""

    if provider is None:
        return (
            "[dim $text-muted]Select a provider to inspect its endpoint, key, "
            "model, and note.[/]"
        )
    rows: tuple[tuple[str, str], ...] = (
        ("Name", provider.name),
        ("Base URL", provider.base_url),
        ("API key", mask_secret(provider.api_key)),
        ("Model", provider.model or "Not set"),
        ("Note", provider.note or "No note"),
    )
    return "\n".join(
        f"[bold $text-secondary]{label}[/] [bold $foreground]{escape_markup(value)}[/]"
        for label, value in rows
    )


def model_row(model: str, *, current: bool = False) -> str:
    """Return a single-line model row."""

    marker = "[bold $success]*[/]" if current else "[dim $text-muted]-[/]"
    value = (
        f"[bold $success]{escape_markup(model)}[/]"
        if current
        else f"[$text-primary]{escape_markup(model)}[/]"
    )
    return f"{marker} {value}"


def model_summary(provider: Provider | None) -> str:
    """Return a compact summary of the selected provider's model cache."""

    if provider is None:
        return "[dim $text-muted]Choose a provider to sync or select models.[/]"
    cached_count = len(provider.model_list)
    selected_model = provider.model or "Not set"
    model_label = "model" if cached_count == 1 else "models"
    return (
        f"[bold $text-secondary]Current[/] [$primary]{escape_markup(selected_model)}[/]\n"
        f"[bold $text-secondary]Cached [/][$warning]{cached_count}[/] {model_label}"
    )


def clean_text(value: str | None) -> str | None:
    """Strip a text value, returning ``None`` for blanks."""

    if value is None:
        return None
    value = value.strip()
    return value or None


def mask_secret(secret: str) -> str:
    """Return a compact masked representation without fake equal-length padding."""

    if len(secret) <= 4:
        return "*" * len(secret)
    if len(secret) <= 8:
        return f"{secret[:2]}...{secret[-2:]}"
    return f"{secret[:4]}...{secret[-4:]}"


def escape_markup(value: str) -> str:
    """Escape Rich-style markup consumed by Textual widgets."""

    return value.replace("[", r"\[")
