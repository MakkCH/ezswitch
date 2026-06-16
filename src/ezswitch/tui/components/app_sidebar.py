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
    """Render installed app plugins as tabs and emit selected app names."""

    apps: reactive[dict[str, AppPlugin]] = reactive({})
    selected_name: reactive[str | None] = reactive(None)

    class AppSelected(Message):
        """Message posted when a tab selects an app plugin."""

        def __init__(self, name: str) -> None:
            self.name = name
            super().__init__()

    def compose(self) -> ComposeResult:
        yield Tabs(id="app-tabs")

    async def render_apps(self) -> None:
        tabs = self.query_one("#app-tabs", Tabs)
        ordered_names = sorted(self.apps)
        current_ids = {tab.id for tab in tabs.query("Tab")}
        for tab_id in current_ids - set(ordered_names):
            await tabs.remove_tab(tab_id)
        for name in ordered_names:
            if name not in current_ids:
                await tabs.add_tab(Tab(self.apps[name].display_name, id=name))
        tabs.active = self.selected_name if self.selected_name in ordered_names else ""

    def focus_tabs(self) -> None:
        self.query_one("#app-tabs", Tabs).focus()

    @on(Tabs.TabActivated, "#app-tabs")
    def select_app(self, event: Tabs.TabActivated) -> None:
        if event.tab.id is None:
            return
        event.stop()
        self.post_message(self.AppSelected(event.tab.id))
