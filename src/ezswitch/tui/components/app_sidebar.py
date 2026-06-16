"""App navigation component for the ezswitch TUI."""

from __future__ import annotations

from textual import on
from textual.app import ComposeResult
from textual.message import Message
from textual.reactive import reactive
from textual.widget import Widget
from textual.widgets import Tab, Tabs

from ezswitch.core.plugins import AppPlugin


class AppSidebar(Widget):
    """Render installed app plugins as top-level tabs."""

    apps: reactive[dict[str, AppPlugin]] = reactive({})
    provider_counts: reactive[dict[str, int]] = reactive({})
    selected_name: reactive[str | None] = reactive(None)

    class AppSelected(Message):
        """Message posted when the user selects an app row."""

        def __init__(self, name: str) -> None:
            self.name = name
            super().__init__()

    def compose(self) -> ComposeResult:
        """Compose the app tabs."""

        yield Tabs(id="app-tabs")

    async def set_apps(
        self,
        apps: dict[str, AppPlugin],
        provider_counts: dict[str, int],
        selected_name: str | None,
    ) -> None:
        """Replace sidebar state and redraw the list in one predictable pass."""

        self.apps = dict(apps)
        self.provider_counts = dict(provider_counts)
        self.selected_name = selected_name
        await self.render_apps()

    async def render_apps(self) -> None:
        """Render tabs for the available app plugins."""

        tabs = self.query_one("#app-tabs", Tabs)
        ordered_names = sorted(self.apps)
        current_ids = {tab.id for tab in tabs.query("Tab")}
        desired_ids = set(ordered_names)
        for tab_id in current_ids - desired_ids:
            await tabs.remove_tab(tab_id)
        for name in ordered_names:
            if name not in current_ids:
                await tabs.add_tab(Tab(self.apps[name].display_name, id=name))
        tabs.active = self.selected_name if self.selected_name in ordered_names else ""

    def focus_tabs(self) -> None:
        """Focus the app tabs so arrow-key navigation is available immediately."""

        self.query_one("#app-tabs", Tabs).focus()

    @on(Tabs.TabActivated, "#app-tabs")
    def select_app(self, event: Tabs.TabActivated) -> None:
        """Translate tab activation into an app-selection message."""

        if event.tab.id is None:
            return
        event.stop()
        self.post_message(self.AppSelected(event.tab.id))
