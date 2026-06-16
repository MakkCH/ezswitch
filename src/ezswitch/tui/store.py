"""Pure selection and title logic for the Textual UI."""

from __future__ import annotations

from ezswitch.core.provider import Provider


def sorted_provider_items(providers: dict[str, Provider]) -> list[tuple[str, Provider]]:
    """Return provider id/provider pairs in stable display order."""

    return sorted(providers.items(), key=lambda item: item[1].name.lower())


def resolve_provider_selection(
    providers: dict[str, Provider],
    requested_provider_id: str | None,
) -> str | None:
    """Return the requested provider id when valid, otherwise the first row id."""

    if requested_provider_id in providers:
        return requested_provider_id
    return next((provider_id for provider_id, _ in sorted_provider_items(providers)), None)


def next_provider_after_delete(
    providers_before_delete: dict[str, Provider],
    deleted_provider_id: str,
) -> str | None:
    """Pick the row that should receive focus after a provider is removed."""

    ordered_ids = [
        provider_id for provider_id, _ in sorted_provider_items(providers_before_delete)
    ]
    remaining_ids = [
        provider_id
        for provider_id in ordered_ids
        if provider_id != deleted_provider_id and provider_id in providers_before_delete
    ]
    if not remaining_ids:
        return None
    deleted_index = (
        ordered_ids.index(deleted_provider_id)
        if deleted_provider_id in ordered_ids
        else 0
    )
    return remaining_ids[min(deleted_index, len(remaining_ids) - 1)]
